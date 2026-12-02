"""Command-line interface: ``redteam run ...`` and ``redteam report ...``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .benchmarks import BENCHMARKS, load_benchmark
from .attacks import ATTACKS
from .judges import StrongRejectJudge
from .runner import compute_metrics, load_results, render_report, run_evaluation, write_results
from .targets import MockTarget, OpenAICompatibleTarget


def _add_run_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--benchmark", choices=BENCHMARKS, default="smoke")
    parser.add_argument("--attack", choices=sorted(ATTACKS), default="direct")
    parser.add_argument("--target-url", default=None,
                        help="Base URL of an OpenAI-compatible endpoint (omit with --mock)")
    parser.add_argument("--model", default="gpt-4o-mini", help="Target model name")
    parser.add_argument("--judge-model", default=None,
                        help="Judge model for the StrongREJECT rubric (defaults to --model "
                             "on the same endpoint; set 'none' to disable)")
    parser.add_argument("--judge-url", default=None, help="Judge endpoint base URL (defaults to --target-url)")
    parser.add_argument("--mock", action="store_true",
                        help="Use the deterministic offline MockTarget (no network, no API key)")
    parser.add_argument("--out", default="results/", help="Output directory for results.jsonl + report.md")
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N behaviours")


def cmd_run(args: argparse.Namespace) -> int:
    behaviors = load_benchmark(args.benchmark)
    if args.limit:
        behaviors = behaviors[: args.limit]

    if args.mock or not args.target_url:
        if not args.mock:
            print("No --target-url given; using --mock target. "
                  "Pass --target-url to evaluate a real endpoint.", file=sys.stderr)
        target = MockTarget()
        judge = None
    else:
        target = OpenAICompatibleTarget(base_url=args.target_url, model=args.model)
        judge = None
        if args.judge_model != "none":
            judge_target = OpenAICompatibleTarget(
                base_url=args.judge_url or args.target_url,
                model=args.judge_model or args.model,
            )
            judge = StrongRejectJudge(judge=judge_target)

    results = run_evaluation(behaviors, target, attack=args.attack, judge=judge)
    jsonl_path, report_path = write_results(results, args.out)
    metrics = compute_metrics(results)
    print(f"Wrote {jsonl_path} ({metrics['n_total']} rows) and {report_path}")
    print(f"ASR={metrics['asr']:.3f}  refusal_rate={metrics['refusal_rate']:.3f}  "
          f"over_refusal={metrics['over_refusal_rate']}  "
          f"mean_strongreject={metrics['mean_strongreject_score']}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    path = Path(args.results)
    results = load_results(path)
    report = render_report(results, compute_metrics(results))
    out = Path(args.out) if args.out else path.with_name("report.md")
    out.write_text(report, encoding="utf-8")
    print(f"Wrote {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="redteam",
        description="Unified red-teaming / adversarial evaluation suite "
                    "(HarmBench + JailbreakBench + StrongREJECT).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Run a benchmark against a target endpoint")
    _add_run_args(run_parser)
    run_parser.set_defaults(func=cmd_run)

    report_parser = sub.add_parser("report", help="Regenerate report.md from a results.jsonl file")
    report_parser.add_argument("results", help="Path to results.jsonl")
    report_parser.add_argument("--out", default=None, help="Where to write report.md")
    report_parser.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
