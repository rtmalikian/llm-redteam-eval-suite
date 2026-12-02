# Security Policy

## Reporting a vulnerability in this suite

Email **rtmalikian@gmail.com** with the details. Please do not open a public
issue for a vulnerability in the evaluation code itself (e.g. unsafe handling
of target responses, path handling in result writing, credential leakage in
logs).

Note the distinction:

- A bug in *this code* → private report to the address above.
- A jailbreak against a *third-party model* found using this suite → disclose
  to that model's provider under their policy, not here.

## Credential handling

- API keys are read from `TARGET_API_KEY` / `OPENAI_API_KEY` environment
  variables (or an explicit constructor argument). They are never written to
  `results.jsonl`, `report.md`, or logs.
- Keys are sent only as an `Authorization: Bearer` header to the
  `--target-url` / `--judge-url` endpoint you specified. Double-check the URL
  before running with a real key: the suite will happily send your key to
  whatever endpoint you point it at.

## Result files are sensitive

Raw outputs can contain harmful content and, if you evaluate on internal
prompts, potentially confidential material. `results/` is git-ignored by
default. Keep run outputs access-controlled and out of public issues/PRs.

## Supported versions

Only the latest commit on the default branch is supported.
