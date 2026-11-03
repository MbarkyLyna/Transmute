from backend.app.analysis.cobol import analyze_cobol, detect_format
from backend.app.analysis.graph import summary_text, to_cytoscape
from backend.app.samples import load_sample


def an(sid):
    s = load_sample(sid)
    return analyze_cobol(s["source"], s["copybooks"])


def test_free_format_matches_fixed():
    f, x = an("invoice_free"), an("invoice")
    assert f.source_format == "free" and x.source_format == "fixed"
    assert [p.name for p in f.paragraphs] == [p.name for p in x.paragraphs]
    assert f.unreachable == x.unreachable == ["LEGACY-REPORT"]
    assert [(i.name, i.ints, i.decs) for i in f.data_items] == [(i.name, i.ints, i.decs) for i in x.data_items]


def test_free_format_one_word_statement_is_not_a_paragraph():
    src = "IDENTIFICATION DIVISION.\nPROGRAM-ID. T.\nPROCEDURE DIVISION.\nMAIN-PARA.\n    DISPLAY \"X\"\n    EXIT.\n    STOP RUN.\n"
    assert detect_format(src + "*> c") == "free"
    a = analyze_cobol(">>SOURCE FORMAT IS FREE\n" + src)
    assert [p.name for p in a.paragraphs] == ["MAIN-PARA"]


def test_goto_reachability_and_edges():
    a = an("router")
    assert a.unreachable == ["DEAD-PARA"]  # DO-SUB is reached by GO TO and falls through into SHOW-TOTAL
    kinds = {e["data"]["kind"] for e in to_cytoscape(a)["elements"] if "kind" in e["data"]}
    assert "goto" in kinds
    by = {p.name: p for p in a.paragraphs}
    assert by["DO-ADD"].ends_with_goto and by["READ-LOOP"].ends_with_goto and by["FINISH"].terminates
    assert not by["DO-SUB"].ends_with_goto  # its GO TO sits inside ON SIZE ERROR: execution can fall through
    assert not by["MAIN-PARA"].terminates and "gotos" in summary_text(a)


def test_conditional_stop_run_does_not_terminate():
    src = ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. T.\n       PROCEDURE DIVISION.\n       A-PARA.\n"
           "           IF 1 = 1 STOP RUN END-IF.\n       B-PARA.\n           DISPLAY \"X\" STOP RUN.\n")
    a = analyze_cobol(src)
    assert [p.terminates for p in a.paragraphs] == [False, True]


def test_files_copybooks_usage():
    a = an("ledger")
    assert {f.name for f in a.files} == {"TRANS-FILE", "REPORT-FILE"} and a.expanded_copybooks == ["TRANSREC"]
    assert any(i.name == "T-AMT" and i.owner_fd == "TRANS-FILE" for i in a.data_items)
    assert any(e["data"].get("kind") == "io" for e in to_cytoscape(a)["elements"])
    p = an("packed")
    assert {i.name for i in p.data_items if i.usage == "comp-3"} == {"WS-AMT", "WS-FEE", "WS-CODE"}


def test_missing_copybook_is_reported_not_silent():
    s = load_sample("ledger")
    a = analyze_cobol(s["source"], {})
    assert a.missing_copybooks == ["TRANSREC"] and "WARNING unresolved COPY" in summary_text(a)
