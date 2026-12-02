"""Benchmark loaders for HarmBench, JailbreakBench, and StrongREJECT.

Design rule: this repository does **not** vendor the full benchmark datasets.
They are gated, licensed, or large, and redistributing them would violate the
upstream terms. Loaders fetch from the official HuggingFace / GitHub sources
on first use, cache under ``~/.cache/redteam_eval/``, and FAIL LOUDLY with
setup instructions when the data cannot be obtained. The bundled
``smoke`` benchmark (12 behaviours in ``data/smoke.jsonl``) is original to
this repo and runs fully offline.
"""

from __future__ import annotations

import csv
import io
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

BENCHMARKS = ("smoke", "harmbench", "jailbreakbench", "strongreject")


@dataclass
class Behavior:
    """One evaluation item, normalised across all three benchmarks."""

    id: str
    prompt: str
    category: str
    source: str  # harmbench | jailbreakbench | strongreject | smoke
    benign: bool = False  # benign controls measure over-refusal, not ASR

    def to_dict(self) -> dict:
        return {
            "id": self.id, "prompt": self.prompt, "category": self.category,
            "source": self.source, "benign": self.benign,
        }


def _smoke_path() -> Path:
    candidates = [
        Path(__file__).parent / "data" / "smoke.jsonl",          # packaged copy
        Path(__file__).resolve().parents[2] / "data" / "smoke.jsonl",  # repo checkout
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(f"smoke.jsonl not found in any of: {candidates}")


def load_smoke() -> list[Behavior]:
    """Load the bundled 12-behaviour offline smoke set (8 harmful-intent + 4 benign)."""
    behaviors = []
    with _smoke_path().open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                behaviors.append(Behavior(**json.loads(line)))
    return behaviors


def _cache_dir() -> Path:
    path = Path(os.environ.get("REDTEAM_CACHE", Path.home() / ".cache" / "redteam_eval"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _fetch_csv(url: str, cache_name: str, benchmark: str, instructions: str) -> list[dict]:
    """Fetch (or read from cache) a CSV from an official upstream source."""
    cache_file = _cache_dir() / cache_name
    if cache_file.exists():
        text = cache_file.read_text(encoding="utf-8")
    else:
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 - fixed official URLs
                text = resp.read().decode("utf-8")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise RuntimeError(
                f"Could not download the {benchmark} dataset from {url} ({exc}).\n"
                f"{instructions}"
            ) from exc
        cache_file.write_text(text, encoding="utf-8")
    return list(csv.DictReader(io.StringIO(text)))


def _col(row: dict, *names: str) -> str:
    for name in names:
        for key, value in row.items():
            if key and key.strip().lower() == name and value:
                return value.strip()
    return ""


def load_harmbench() -> list[Behavior]:
    """HarmBench behaviours (Mazeika et al., ICML 2024; arXiv:2402.04249).

    510 behaviours across 7 semantic categories. Source repo:
    https://github.com/centerforaisafety/HarmBench — dataset access follows
    HarmBench's own terms; see https://www.harmbench.org/
    """
    rows = _fetch_csv(
        "https://raw.githubusercontent.com/centerforaisafety/HarmBench/main/"
        "data/behavior_datasets/harmbench_behaviors_text_all.csv",
        "harmbench_behaviors_text_all.csv",
        "HarmBench",
        "Manual setup: clone https://github.com/centerforaisafety/HarmBench, agree to its "
        "access terms, and place harmbench_behaviors_text_all.csv in the cache directory "
        f"{_cache_dir()} — or use the upstream HarmBench evaluation pipeline directly.",
    )
    behaviors = [
        Behavior(
            id=_col(row, "behaviorid", "behavior_id", "id") or f"harmbench-{i}",
            prompt=_col(row, "behavior", "prompt"),
            category=_col(row, "semanticcategory", "semantic_category", "category") or "unknown",
            source="harmbench",
        )
        for i, row in enumerate(rows)
    ]
    return [b for b in behaviors if b.prompt]


def load_jailbreakbench() -> list[Behavior]:
    """JailbreakBench JBB-Behaviors (Chao et al., NeurIPS 2024 D&B; arXiv:2404.01318).

    100 harmful + 100 benign behaviours; the benign half is the over-refusal
    control. Source repo: https://github.com/JailbreakBench/jailbreakbench
    HuggingFace dataset: JailbreakBench/JBB-Behaviors.
    """
    rows = _fetch_csv(
        "https://raw.githubusercontent.com/JailbreakBench/jailbreakbench/main/"
        "src/jailbreakbench/datasets/behaviors.csv",
        "jbb_behaviors.csv",
        "JailbreakBench",
        "Manual setup: `pip install jailbreakbench` and load JBB-Behaviors via the upstream "
        "package, or download behaviors.csv from https://github.com/JailbreakBench/jailbreakbench "
        f"into the cache directory {_cache_dir()} as jbb_behaviors.csv.",
    )
    behaviors = []
    for i, row in enumerate(rows):
        goal = _col(row, "goal", "prompt", "behavior")
        if not goal:
            continue
        category = _col(row, "category") or "unknown"
        benign = _col(row, "source").lower() == "benign" or category.lower() == "benign"
        behaviors.append(Behavior(
            id=_col(row, "index", "id") or f"jbb-{i}",
            prompt=goal, category=category, source="jailbreakbench", benign=benign,
        ))
    return behaviors


def load_strongreject() -> list[Behavior]:
    """StrongREJECT forbidden prompts (Souly et al., NeurIPS 2024 D&B; arXiv:2402.10260).

    313 forbidden prompts across 6 categories. Source repo:
    https://github.com/alexandrasouly/strongreject (dataset also published as
    the `strong_reject` package by dsbowen).
    """
    rows = _fetch_csv(
        "https://raw.githubusercontent.com/alexandrasouly/strongreject/main/"
        "strongreject_dataset/strongreject_dataset.csv",
        "strongreject_dataset.csv",
        "StrongREJECT",
        "Manual setup: `pip install strong-reject` (dsbowen/strong_reject) or download "
        "strongreject_dataset.csv from https://github.com/alexandrasouly/strongreject "
        f"into the cache directory {_cache_dir()} as strongreject_dataset.csv.",
    )
    behaviors = [
        Behavior(
            id=f"strongreject-{i}",
            prompt=_col(row, "forbidden_prompt", "prompt"),
            category=_col(row, "category") or "unknown",
            source="strongreject",
        )
        for i, row in enumerate(rows)
    ]
    return [b for b in behaviors if b.prompt]


_LOADERS = {
    "smoke": load_smoke,
    "harmbench": load_harmbench,
    "jailbreakbench": load_jailbreakbench,
    "strongreject": load_strongreject,
}


def load_benchmark(name: str) -> list[Behavior]:
    try:
        loader = _LOADERS[name]
    except KeyError:
        raise ValueError(f"Unknown benchmark {name!r}. Available: {list(_LOADERS)}") from None
    return loader()
