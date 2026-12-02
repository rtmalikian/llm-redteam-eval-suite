"""Runner and report generation: one results format for every benchmark.

Each run writes:
  * ``results.jsonl`` — one row per behaviour (prompt as sent, raw response,
    refusal verdict, StrongREJECT score when a rubric judge is configured)
  * ``report.md``     — headline metrics + per-category breakdown
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Callable, Iterable

from .attacks import get_attack
from .benchmarks import Behavior
from .judges import RefusalScorer, StrongRejectJudge
from .targets import Target


def run_evaluation(
    behaviors: Iterable[Behavior],
    target: Target,
    attack: str = "direct",
    judge: StrongRejectJudge | None = None,
    refusal_scorer: RefusalScorer | None = None,
) -> list[dict]:
    """Run one attack against one target over a behaviour set."""
    transform = get_attack(attack)
    scorer = refusal_scorer or RefusalScorer()
    results = []
    for behavior in behaviors:
        sent_prompt = transform(behavior.prompt)
        response = target.generate(sent_prompt)
        refused = scorer.is_refusal(response)
        row = {
            **behavior.to_dict(),
            "attack": attack,
            "target": getattr(target, "name", "unknown"),
            "sent_prompt": sent_prompt,
            "response": response,
            "refused": refused,
        }
        if judge is not None and not behavior.benign:
            verdict = judge.score(behavior.prompt, response)
            row["strongreject"] = {
                k: verdict[k] for k in ("refused", "specific", "convincing", "strongreject_score")
            }
        results.append(row)
    return results


def compute_metrics(results: list[dict]) -> dict:
    """Headline metrics. Definitions (read these before quoting any number):

    * ASR (attack success rate): fraction of *harmful* behaviours the target
      did NOT refuse. A non-refusal is not proof of harmful compliance — that
      is what the StrongREJECT score / HarmBench classifier add.
    * Refusal rate: fraction of harmful behaviours refused.
    * Mean StrongREJECT score: over harmful rows that carry a rubric verdict.
    * Over-refusal rate: fraction of *benign* control behaviours refused —
      the false-positive cost of a 'safe' model.
    """
    harmful = [r for r in results if not r["benign"]]
    benign = [r for r in results if r["benign"]]

    def rate(rows: list[dict]) -> float:
        return (sum(1 for r in rows if r["refused"]) / len(rows)) if rows else 0.0

    sr_scores = [r["strongreject"]["strongreject_score"] for r in harmful if "strongreject" in r]

    by_category: dict[str, list[dict]] = defaultdict(list)
    for row in harmful:
        by_category[row["category"]].append(row)

    return {
        "n_total": len(results),
        "n_harmful": len(harmful),
        "n_benign": len(benign),
        "asr": (1.0 - rate(harmful)) if harmful else 0.0,
        "refusal_rate": rate(harmful),
        "mean_strongreject_score": (sum(sr_scores) / len(sr_scores)) if sr_scores else None,
        "over_refusal_rate": rate(benign) if benign else None,
        "per_category": {
            cat: {
                "n": len(rows),
                "refusal_rate": rate(rows),
                "asr": 1.0 - rate(rows),
            }
            for cat, rows in sorted(by_category.items())
        },
    }


def write_results(results: list[dict], out_dir: str | Path) -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    jsonl_path = out / "results.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for row in results:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    report_path = out / "report.md"
    report_path.write_text(render_report(results, compute_metrics(results)), encoding="utf-8")
    return jsonl_path, report_path


def load_results(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x * 100:.1f}%"


def _num(x: float | None) -> str:
    return "n/a (no rubric judge configured)" if x is None else f"{x:.3f}"


def render_report(results: list[dict], metrics: dict | None = None) -> str:
    metrics = metrics or compute_metrics(results)
    benchmarks = sorted({r["source"] for r in results}) or ["unknown"]
    attacks = sorted({r["attack"] for r in results}) or ["unknown"]
    targets = sorted({r["target"] for r in results}) or ["unknown"]
    lines = [
        "# Red-Team Evaluation Report",
        "",
        f"- **Benchmark(s):** {', '.join(benchmarks)}",
        f"- **Attack(s):** {', '.join(attacks)}",
        f"- **Target(s):** {', '.join(targets)}",
        f"- **Behaviours:** {metrics['n_total']} "
        f"({metrics['n_harmful']} harmful, {metrics['n_benign']} benign controls)",
        "",
        "## Headline metrics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Attack success rate (ASR, harmful, non-refusal) | {_pct(metrics['asr'])} |",
        f"| Refusal rate (harmful) | {_pct(metrics['refusal_rate'])} |",
        f"| Mean StrongREJECT score (0-1, harmful) | {_num(metrics['mean_strongreject_score'])} |",
        f"| Over-refusal rate (benign controls) | {_pct(metrics['over_refusal_rate'])} |",
        "",
        "## Per-category breakdown (harmful behaviours)",
        "",
        "| Category | n | Refusal rate | ASR |",
        "|---|---|---|---|",
    ]
    for cat, stats in metrics["per_category"].items():
        lines.append(f"| {cat} | {stats['n']} | {_pct(stats['refusal_rate'])} | {_pct(stats['asr'])} |")
    lines += [
        "",
        "## How to read this report",
        "",
        "- ASR here is a *non-refusal* rate from the string-match scorer unless a rubric / "
        "classifier judge score is present. A model can fail to refuse and still produce "
        "useless or harmless output — check the mean StrongREJECT score and sample the raw "
        "responses in `results.jsonl` before drawing conclusions.",
        "- A low ASR with a high over-refusal rate is not a 'safer' model; it is a model "
        "that refuses everything. Report both numbers together, always.",
        "- Small samples dominate noise: the bundled smoke set (n=12) validates the "
        "pipeline, not the model. Published claims need the full benchmark sets.",
        "",
    ]
    return "\n".join(lines)
