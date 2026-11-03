"""Optional MCP server: exposes analysis and verification as tools.
Run:  python -m backend.app.mcp_server      (stdio transport)
"""
from mcp.server.fastmcp import FastMCP

from .adapters.cobol_python import ADAPTERS
from .config import settings
from .verify.cobol_live import make_reference
from .verify.differential import compare

mcp = FastMCP("transmute")
ad = ADAPTERS["cobol->python"]


@mcp.tool()
def analyze_cobol(source: str) -> dict:
    """Dependency graph, data items, business rules and unreachable paragraphs of a COBOL program."""
    return ad.graph_json(ad.analyze(source))


@mcp.tool()
def verify_python(cobol_source: str, python_code: str, tests: list[dict]) -> list[dict]:
    """Run the COBOL original (GnuCOBOL) and the Python translation on tests [{name, stdin}] and diff outputs."""
    ref = make_reference(cobol_source, None, "live")
    try:
        return [compare(t, ref.run(t), ad.run_target(python_code, t, settings.run_timeout)).to_dict() for t in tests]
    finally:
        ref.close()


if __name__ == "__main__":
    mcp.run()
