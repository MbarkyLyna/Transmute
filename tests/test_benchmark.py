import json

from scripts.benchmark import main


def test_benchmark_mock(tmp_path):
    rows = main(["--mock", "--samples", "invoice,invoice_free", "--variants", "full", "--max-attempts", "3",
                 "--out", str(tmp_path), "--export-sft", str(tmp_path / "sft.jsonl")])
    assert [r["converged"] for r in rows] == [1, 1]
    assert (tmp_path / "benchmark.csv").exists() and "converged" in (tmp_path / "benchmark.md").read_text()
    pair = json.loads((tmp_path / "sft.jsonl").read_text().splitlines()[0])
    assert pair["messages"][-1]["role"] == "assistant"
