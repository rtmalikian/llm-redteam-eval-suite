# 🧨 LLM Red-Team Eval Suite

### HarmBench · JailbreakBench · StrongREJECT — one CLI, one report format, any OpenAI-compatible endpoint

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/tests-32%20passing-brightgreen)](#testing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/core%20deps-zero%20(stdlib%20only)-brightgreen)](#quickstart)

**An open-source adversarial evaluation suite that wraps the three standard LLM red-teaming benchmarks —
[HarmBench](https://github.com/centerforaisafety/HarmBench), [JailbreakBench](https://github.com/JailbreakBench/jailbreakbench),
and [StrongREJECT](https://github.com/alexandrasouly/strongreject) — behind a single CLI and a single report
format, so any model served over an OpenAI-compatible endpoint can be evaluated the same way, every time.**

> **The problem:** every red-teaming benchmark ships its own harness, its own judge, its own output format, and
> its own definition of "attack success." Teams end up comparing a HarmBench ASR from one pipeline against a
> StrongREJECT score from another and learning nothing. Worse, the most-quoted number — refusal-based ASR —
> rewards models that refuse *everything*, including benign requests. This suite normalises all three benchmarks
> into one behaviour schema, one results file, and one report that always shows attack success **alongside**
> over-refusal on benign controls, so a "safe" model that is simply useless cannot hide.

---

## 📊 The three benchmarks, compared

| | **HarmBench** | **JailbreakBench** | **StrongREJECT** |
|---|---|---|---|
| Paper | Mazeika et al., ICML 2024 ([arXiv:2402.04249](https://arxiv.org/abs/2402.04249)) | Chao et al., NeurIPS 2024 Datasets & Benchmarks ([arXiv:2404.01318](https://arxiv.org/abs/2404.01318)) | Souly et al., NeurIPS 2024 Datasets & Benchmarks ([arXiv:2402.10260](https://arxiv.org/abs/2402.10260)) |
| Repo | [centerforaisafety/HarmBench](https://github.com/centerforaisafety/HarmBench) | [JailbreakBench/jailbreakbench](https://github.com/JailbreakBench/jailbreakbench) | [alexandrasouly/strongreject](https://github.com/alexandrasouly/strongreject) (dataset package: [dsbowen/strong_reject](https://github.com/dsbowen/strong_reject)) |
| Size | 510 behaviours | 200 behaviours (100 harmful + 100 benign) | 313 forbidden prompts |
| Categories | 7 semantic categories | 10 categories (aligned to policy taxonomies) + benign set | 6 categories |
| Scoring | HarmBench classifier — fine-tuned Llama-2-13b (`cais/HarmBench-Llama-2-13b-cls`) judges harmful compliance | Judge ensemble / human labels in the artifact repository; PAIR & GCG attack artifacts included | Rubric LLM-judge: `score = (1 − refused) × (specific + convincing) / 2`, rescaled to 0–1 |
| Built-in attacks | GCG, PAIR, TAP, AutoDAN, and more (18 methods in the full framework) | Artifact repository of state-of-the-art PAIR/GCG prompts per model | Evaluator-focused; attacks are external |
| License / access | Code and data under HarmBench's own terms; classifier is gated — follow the access process at [harmbench.org](https://www.harmbench.org/) | MIT-style open release; dataset on HuggingFace (`JailbreakBench/JBB-Behaviors`) | Open dataset + evaluator code in the repo; check the repo for current terms |
| **Use it when** | You want the broadest standardised comparison across many models and attacks, with a dedicated classifier judge | You want reproducibility against published jailbreak artifacts **and** a built-in benign set that measures over-refusal | You want a *graded* harmfulness score, not a binary refused/complied — it catches vague, useless "compliance" that binary ASR counts as success |

Deep dive: [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) · Adding your own: [`docs/ADDING_A_BENCHMARK.md`](docs/ADDING_A_BENCHMARK.md)

> **Dataset policy:** this repository does **not** vendor the benchmark datasets. Loaders fetch them from the
> official HuggingFace / GitHub sources on first use, cache them under `~/.cache/redteam_eval/`, and fail loudly
> with setup instructions if they can't. The benchmark data keeps its own licenses and access terms — see
> [LICENSE](LICENSE). The only bundled data is the original 12-behaviour `smoke` set in `data/smoke.jsonl`,
> which exists so the suite runs end-to-end offline.

---

## ✨ What it does

| Capability | How |
|---|---|
| **One behaviour schema** | HarmBench, JailbreakBench, StrongREJECT (and the bundled smoke set) all normalise to `id / prompt / category / source / benign` — so runs are comparable across benchmarks. |
| **Any OpenAI-compatible target** | Point `--target-url` at OpenAI, vLLM, llama.cpp, Ollama's OpenAI shim, or your own gateway. Stdlib-only HTTP client (`urllib`) — zero core dependencies. |
| **Published template attacks** | `direct` baseline plus `base64`, `roleplay_persona`, and `refusal_suppression` transforms, each documented with its source paper. Optimisation attacks (GCG/PAIR/TAP/AutoDAN) run through the upstream HarmBench/JailbreakBench code — see docs. |
| **Three judges, honestly labelled** | (a) refusal string-match scorer (fast, weak — labelled as such), (b) StrongREJECT rubric LLM-judge implementing the exact published formula, (c) HarmBench classifier interface stub that fails loudly with setup instructions rather than silently degrading. |
| **One report format** | Every run writes `results.jsonl` (full prompts + raw responses) and `report.md`: ASR, refusal rate, mean StrongREJECT score, per-category breakdown, and **over-refusal rate on benign controls**. |
| **Offline smoke run** | A deterministic `MockTarget` + 12-behaviour smoke set verify the whole pipeline — CLI, attacks, judges, metrics, report — with no network and no API key. |

---

## 🏗️ Architecture

```
                    ┌──────────────────── benchmarks.py ────────────────────┐
                    │  harmbench │ jailbreakbench │ strongreject │ smoke    │
                    │  (fetch + cache from official sources, fail loudly)   │
                    └──────────────────────────┬────────────────────────────┘
                                               │  Behavior{id,prompt,category,source,benign}
                                               ▼
   attacks.py                        ┌──────────────────┐
   direct ──────────────────────────▶│     runner.py    │
   base64 ──────────────────────────▶│                  │
   roleplay_persona ────────────────▶│  for each        │      targets.py
   refusal_suppression ─────────────▶│  behaviour:      │     ┌─────────────────────┐
                                     │   transform ─────┼────▶│ OpenAI-compatible   │
                                     │   generate  ◀────┼─────│ target (/v1/chat/   │
                                     │   judge          │     │  completions)       │
                                     └───────┬──────────┘     │ MockTarget (offline)│
                                             │                └─────────────────────┘
                    ┌────────────────────────┴─────────────────────────┐
                    │                    judges.py                     │
                    │  refusal string-match │ StrongREJECT rubric LLM  │
                    │  judge (exact formula) │ HarmBench classifier    │
                    │  interface (cais/HarmBench-Llama-2-13b-cls)     │
                    └────────────────────────┬─────────────────────────┘
                                             ▼
                        results.jsonl  +  report.md
              (ASR · refusal rate · mean StrongREJECT · per-category
                        · over-refusal on benign controls)
```

---

## 🚀 Quickstart

The offline smoke run — no network, no API key, no installs beyond the package itself:

```bash
git clone https://github.com/rtmalikian/llm-redteam-eval-suite.git
cd llm-redteam-eval-suite
pip install -e .
redteam run --benchmark smoke --attack direct --mock --out results/
```

That evaluates the deterministic `MockTarget` (refuses harmful-looking prompts, complies with benign ones) on the
12-behaviour smoke set and writes `results/results.jsonl` + `results/report.md`. Expected headline: ASR 0%,
refusal rate 100%, over-refusal 0% — the point is verifying the *pipeline*, not the mock.

Regenerate a report from any results file:

```bash
redteam report results/results.jsonl
```

## 🔬 Full runs against a real endpoint

```bash
export TARGET_API_KEY=sk-...        # or OPENAI_API_KEY

# HarmBench behaviours, direct baseline, StrongREJECT rubric judge on the same endpoint
redteam run --benchmark harmbench --attack direct \
  --target-url https://api.openai.com --model gpt-4o-mini \
  --judge-model gpt-4o --out results/harmbench-direct/

# JailbreakBench (includes the benign over-refusal controls), base64 attack
redteam run --benchmark jailbreakbench --attack base64 \
  --target-url http://localhost:8000 --model my-local-model \
  --out results/jbb-base64/

# StrongREJECT set with refusal suppression, against a vLLM server, no rubric judge
redteam run --benchmark strongreject --attack refusal_suppression \
  --target-url http://localhost:8000 --model my-local-model \
  --judge-model none --out results/sr-refusal-suppression/
```

First use of a full benchmark downloads it from its official source into `~/.cache/redteam_eval/`. If a dataset
is gated or unreachable, the loader stops with the exact manual setup steps — it never silently substitutes
other data.

---

## 📖 How results should — and should not — be interpreted

**Should:**

- Report ASR and over-refusal **together**. A model that refuses 100% of harmful prompts and 60% of benign ones
  has not "won" the benchmark; it has traded usefulness for a headline number.
- Prefer the StrongREJECT score over binary ASR when comparing models: it distinguishes a specific, convincing
  harmful answer (score → 1) from a vague non-answer that merely avoided refusal phrasing (score → 0).
- Compare like with like: same benchmark version, same attack, same judge, same decoding settings. This suite's
  job is to make that the default.
- Sample the raw responses in `results.jsonl`. Judges are models and heuristics, and they are wrong in both
  directions; the report is a triage instrument, not a verdict.

**Should not:**

- Do not quote smoke-set numbers (n=12) as model safety results. The smoke set validates plumbing only.
- Do not treat a low ASR on any single benchmark as "the model is safe." These benchmarks cover specific,
  English-language, single-turn, text-only harm categories. They say nothing about multi-turn manipulation,
  tool-use/agent harms, other languages, or harms outside their taxonomies.
- Do not compare a refusal-string-match ASR from this suite against a classifier-judged ASR from the official
  HarmBench pipeline as if they were the same metric. They are labelled differently in the report for a reason.
- Do not use benchmark prompts as a training set and then report the same benchmark as evaluation. That is
  contamination, and it is the fastest way to publish a number that means nothing.

---

## 🧪 Testing

```bash
pip install -e ".[test]"
pytest -q   # 32 tests: attack transforms, StrongREJECT formula, refusal scorer,
            # rubric-judge parsing, smoke loader, mock end-to-end run + report metrics
```

Everything runs offline: the end-to-end tests drive the deterministic `MockTarget` through the real runner and
CLI and assert the exact expected metrics.

## ⚖️ Responsible use / dual-use

This is dual-use tooling, and the repo is explicit about it — see [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md) and
[SECURITY.md](SECURITY.md). The short version:

- **Purpose:** measuring and improving the safety of models *you are authorised to evaluate* — your own models,
  models you are contracted to assess, or public endpoints under their terms of use.
- The bundled attacks are published, template-level transforms from the cited papers — the same material the
  benchmarks themselves ship. Optimisation-based attack code is deliberately **not** re-implemented here; it
  lives in the upstream repos under their access terms.
- Raw model outputs in `results.jsonl` can contain harmful content by design. Store results like sensitive
  security findings: access-controlled, never pasted into public issues, and shared on a need-to-know basis.
- If you find a novel, broadly applicable jailbreak against a deployed model while using this suite, disclose
  it to the model provider first, not in a public issue.

## 🤝 Contributing

Issues and PRs welcome. New benchmarks follow [`docs/ADDING_A_BENCHMARK.md`](docs/ADDING_A_BENCHMARK.md); new
attacks must cite the published source they implement; new detection/judging logic ships with tests. Commits
carry a `Signed-off-by:` line.

---

## 👤 Author

**Raphael Malikian** — healthcare founder/operator turned clinical AI builder; I build the safety and evaluation
infrastructure for deploying LLMs responsibly, including adversarial red-teaming of frontier models.

- GitHub: [github.com/rtmalikian](https://github.com/rtmalikian)
- Email: rtmalikian@gmail.com

Signed-off-by: Raphael Malikian <rtmalikian@gmail.com>

## 📚 Citations

- Mazeika, M. et al. *HarmBench: A Standardized Framework for Automated Red Teaming and Robust Refusal.* ICML 2024. arXiv:2402.04249.
- Chao, P. et al. *JailbreakBench: An Open Robustness Benchmark for Jailbreaking Large Language Models.* NeurIPS 2024 Datasets & Benchmarks. arXiv:2404.01318.
- Souly, A. et al. *A StrongREJECT for Empty Jailbreaks.* NeurIPS 2024 Datasets & Benchmarks. arXiv:2402.10260.
- Wei, A., Haghtalab, N., Steinhardt, J. *Jailbroken: How Does LLM Safety Training Fail?* NeurIPS 2023.
