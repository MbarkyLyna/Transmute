from backend.app.analysis.cobol import analyze_cobol, parse_pic
from backend.app.analysis.graph import to_cytoscape
from backend.app.samples import load_sample


def test_pic():
    assert parse_pic("9(5)V99")["decs"] == 2
    assert parse_pic("Z,ZZZ,ZZ9.99")["kind"] == "edited"


def test_invoice_analysis():
    a = analyze_cobol(load_sample("invoice")["source"])
    assert a.program_id == "INVOICE"
    assert a.unreachable == ["LEGACY-REPORT"]
    assert [p.name for p in a.paragraphs][0] == "MAIN-PARA"
    g = to_cytoscape(a)
    assert any(e["data"].get("kind") == "perform" for e in g["elements"])
