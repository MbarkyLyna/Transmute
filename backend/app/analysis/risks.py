"""Migration-risk scan: which constructs in a program are outside what this tool can verify today."""
import re

# (label, regex, severity). blocker = cannot be verified here at all; runtime-gap = needs cobol_rt work;
# model-handled = plain Python can express it, verification still works.
RULES = [
    ("EXEC CICS", r"\bEXEC\s+CICS\b", "blocker"),
    ("EXEC SQL", r"\bEXEC\s+SQL\b", "blocker"),
    ("INDEXED/RELATIVE file", r"\bORGANIZATION\s+(?:IS\s+)?(?:INDEXED|RELATIVE)\b", "blocker"),
    ("CALL external module", r"\bCALL\s+['\"A-Z]", "blocker"),
    ("COMP-1/COMP-2 float", r"\bCOMP(?:UTATIONAL)?-[12]\b", "runtime-gap"),
    ("REDEFINES", r"\bREDEFINES\b", "runtime-gap"),
    ("OCCURS DEPENDING ON", r"\bOCCURS\b[^.]*\bDEPENDING\b", "runtime-gap"),
    ("reference modification", r"[A-Z0-9-]+\(\s*[A-Z0-9-]+\s*:\s*[A-Z0-9-]*\s*\)", "runtime-gap"),
    ("SORT/MERGE", r"\b(?:SORT|MERGE)\s+[A-Z0-9-]+\s+(?:ON|WITH|USING)\b", "runtime-gap"),
    ("ACCEPT FROM DATE/TIME", r"\bACCEPT\s+[A-Z0-9-]+\s+FROM\s+(?:DATE|TIME|DAY)", "runtime-gap"),
    ("intrinsic FUNCTION", r"\bFUNCTION\s+[A-Z-]+", "runtime-gap"),
    ("STRING/UNSTRING/INSPECT", r"\b(?:STRING|UNSTRING|INSPECT)\b\s+(?!DELIMITED)", "model-handled"),
    ("SEARCH/SET index", r"\b(?:SEARCH|SET)\s+[A-Z0-9-]+", "model-handled"),
    ("INITIALIZE", r"\bINITIALIZE\b", "model-handled"),
    ("level-88 conditions", r"^\s*88\s", "model-handled"),
]
RANK = {"blocker": 3, "runtime-gap": 2, "model-handled": 1}


def find_risks(clean_text: str) -> dict[str, dict]:
    text = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', '""', clean_text.upper())
    out = {}
    for label, rx, sev in RULES:
        n = len(re.findall(rx, text, re.M))
        if n:
            out[label] = {"count": n, "severity": sev}
    return out


def verdict(risks: dict) -> str:
    worst = max((RANK[r["severity"]] for r in risks.values()), default=0)
    return {3: "blocked", 2: "needs-runtime-work", 1: "feasible-with-model", 0: "feasible"}[worst]
