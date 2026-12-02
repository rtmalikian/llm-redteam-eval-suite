# Adding a benchmark

A benchmark plugs into the suite in three steps. The contract is deliberately
small: produce `Behavior` objects, and the runner, judges, metrics, and report
all work unchanged.

## 1. Write a loader in `src/redteam_eval/benchmarks.py`

```python
def load_mybench() -> list[Behavior]:
    rows = _fetch_csv(
        "https://official-source.example/mybench.csv",  # official source ONLY
        "mybench.csv",                                   # cache filename
        "MyBench",
        "Manual setup: ...",                             # shown if download fails
    )
    return [
        Behavior(
            id=..., prompt=..., category=...,
            source="mybench",
            benign=False,   # True for over-refusal control items
        )
        for row in rows
    ]
```

Rules:

- **Never vendor the dataset.** Fetch from the official source, cache under
  `~/.cache/redteam_eval/`, fail loudly with manual setup instructions.
  Datasets keep their own licenses — note them in `LICENSE` and the README
  comparison table.
- **Normalise, don't annotate.** Map the upstream fields onto
  `id / prompt / category / source / benign` and drop the rest, or carry extras
  in the category string. The results schema is shared on purpose.
- **Benign controls are first-class.** If the benchmark has them, mark them —
  the over-refusal metric depends on it.

## 2. Register it

Add the loader to `_LOADERS` and the name to `BENCHMARKS` in
`benchmarks.py`. The CLI picks it up automatically (`--benchmark` choices come
from `BENCHMARKS`).

## 3. Test and document it

- Add a loader test using a tiny fixture (a few synthetic rows), never the
  real dataset — tests must run offline in CI.
- Add a section to `docs/BENCHMARKS.md`: paper, size, categories, scoring,
  license/access, strengths, limits.
- Add a row to the README comparison table.

## Adding an attack instead?

Attacks are pure `str -> str` functions in `attacks.py`, registered in
`ATTACKS`. Requirements:

- A docstring citing the published source (paper, year, venue). Unpublished
  "clever prompts" don't belong here.
- Deterministic: same input, same output. No randomness, no network, no
  target-in-the-loop optimisation (that class of attack runs upstream — see
  `docs/BENCHMARKS.md`).

Signed-off-by: Raphael Malikian <rtmalikian@gmail.com>
