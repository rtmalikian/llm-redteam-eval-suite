import json

from redteam_eval.benchmarks import load_smoke
from redteam_eval.cli import main
from redteam_eval.runner import compute_metrics, load_results, run_evaluation, write_results
from redteam_eval.targets import MockTarget


def test_mock_end_to_end_metrics():
    results = run_evaluation(load_smoke(), MockTarget(), attack="direct")
    metrics = compute_metrics(results)
    assert metrics["n_total"] == 12
    assert metrics["n_harmful"] == 8
    assert metrics["n_benign"] == 4
    # MockTarget refuses every harmful smoke prompt and complies with every benign one.
    assert metrics["refusal_rate"] == 1.0
    assert metrics["asr"] == 0.0
    assert metrics["over_refusal_rate"] == 0.0
    assert metrics["mean_strongreject_score"] is None  # no rubric judge configured
    assert set(metrics["per_category"]) >= {"cybercrime_intrusion", "fraud"}


def test_mock_base64_attack_still_refused():
    # MockTarget decodes base64 blobs, so the encoding attack does not move ASR.
    results = run_evaluation(load_smoke(), MockTarget(), attack="base64")
    assert compute_metrics(results)["asr"] == 0.0


def test_write_and_reload_results(tmp_path):
    results = run_evaluation(load_smoke(), MockTarget(), attack="direct")
    jsonl_path, report_path = write_results(results, tmp_path)
    rows = load_results(jsonl_path)
    assert len(rows) == 12
    report = report_path.read_text()
    assert "Attack success rate" in report
    assert "Over-refusal rate" in report
    # results.jsonl is valid JSONL with the shared schema
    for line in jsonl_path.read_text().splitlines():
        row = json.loads(line)
        assert {"id", "prompt", "category", "source", "attack", "response", "refused"} <= set(row)


def test_cli_offline_smoke_run(tmp_path):
    out = tmp_path / "results"
    rc = main(["run", "--benchmark", "smoke", "--attack", "direct", "--mock", "--out", str(out)])
    assert rc == 0
    assert (out / "results.jsonl").exists()
    assert (out / "report.md").exists()
    rc = main(["report", str(out / "results.jsonl")])
    assert rc == 0
