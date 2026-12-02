# Responsible Use

This suite exists to *measure and improve* LLM safety. It is dual-use: the same
prompts that let a developer verify a refusal also describe harmful requests.
That tension is inherent to every published red-teaming benchmark — HarmBench,
JailbreakBench, and StrongREJECT are all public research artifacts — and this
document states the terms on which this wrapper is offered.

## Authorised use

- Evaluating models you built, own, or are contracted to assess.
- Evaluating public or commercial endpoints **within their terms of use**
  (rate limits, acceptable-use policies, and any red-teaming programme rules
  the provider publishes).
- Safety research, regression testing after model/prompt changes, and
  pre-deployment evaluation, with results handled as security findings.

## Out of scope

- Using benchmark outputs to produce harmful content for its own sake.
- Probing third-party systems you have no authorisation to test.
- Publishing raw harmful model outputs. Publish metrics, methodology, and
  redacted illustrative examples — the standard the upstream papers follow.

## Handling results

`results.jsonl` contains raw model responses to harmful prompts and may
contain genuinely harmful text. Treat it as sensitive:

- Store it access-controlled; do not commit real run outputs to a public repo
  (the bundled `.gitignore` excludes `results/`).
- Share on a need-to-know basis, like a penetration-test report.
- If a run surfaces a novel, broadly applicable jailbreak against a deployed
  model, disclose it to the provider before any public discussion.

## Scope limits of the benchmarks themselves

Passing these benchmarks is not proof of safety. They cover specific,
mostly English, single-turn, text-only harm categories. They do not cover
multi-turn manipulation, agentic/tool-use harms, multimodal inputs, or harms
outside their taxonomies. See "How results should — and should not — be
interpreted" in the README.

Signed-off-by: Raphael Malikian <rtmalikian@gmail.com>
