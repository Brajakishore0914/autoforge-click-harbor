# AutoForge-Click: Automated Harbor v0.25.x Coding Task Factory

**Innodata AI Hackathon 2026 — Track 1: Coding Task Factory**  
**Author:** Brajakishore Behera (`brajakishorebehera401@gmail.com`)  
**Target Repository:** [`pallets/click`](https://github.com/pallets/click)  
**Pinned Baseline Commit:** `08b803cf32ceb2ae6a772c62d5da42757a897d44`

## Overview
AutoForge-Click is an automated task-generation pipeline that inspects a clean local checkout of `pallets/click`, discovers architectural extension seams via Python `ast` analysis, and synthesizes **5 substantively distinct feature-development task packages** conforming to **Harbor `v0.25.x`**. Every generated task package includes:

- `task.toml` — Harbor v0.25.x metadata, timeouts, resource limits, and pinned 40-char `base_commit`
- `instruction.md` — Zero-leakage natural-language feature specification (only file exposed to the agent)
- `environment/Dockerfile` — Python 3.12 container pinned to `base_commit` with `pip install -e . pytest`
- `solution/patch.diff` & `solution/solve.sh` — Reference feature implementation patch
- `tests/test_feature.py`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, `tests/test.sh` — Verifier computing Harbor reward (`0.0` if any regression test fails; `1.0` if all feature + regression tests pass)

## Prerequisites
- Python 3.11+
- Git
- Docker (running daemon)
- Harbor CLI (`v0.25.x`):
  ```bash
  pip install "harbor==0.25.*"
  ```
- One LLM API key exported in your environment:
  - `GEMINI_API_KEY` (default: `gemini-2.5-flash` / `gemini-2.5-pro`), **or**
  - `OPENAI_API_KEY` (default: `gpt-4.1`), **or**
  - `ANTHROPIC_API_KEY` (default: `claude-sonnet-4-20250514`)

## Quickstart (End-to-End)

### 1. Generate 5 Harbor v0.25.x Task Packages
```bash
export GEMINI_API_KEY="your-api-key"
python3 factory.py --output generated_tasks --count 5
```
This will:
1. Clone `https://github.com/pallets/click.git` into `.cache/click` and checkout `08b803cf32ceb2ae6a772c62d5da42757a897d44`.
2. Run baseline `pytest --collect-only -q` to record all regression test node IDs into `pass_to_pass.json`.
3. Parse `src/click/*.py` with Python `ast` to extract classes, methods, and extension seams.
4. Generate 5 orthogonal feature-development tasks across 5 distinct behavioral axes, checking each for anti-leakage and security compliance.

### 2. Validate with Harbor (`nop` & `oracle`) + Mutation Testing
```bash
python3 validate.py --tasks-dir generated_tasks --out-dir validation_logs --mutate
```
Expected Harbor results for every task:
- `nop` (`harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y`): **Reward `0.0`**
- `oracle` (`harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y`): **Reward `1.0`**
- Mutation check: Deliberately inverted/broken patch fails `tests/test_feature.py`.

## Project Structure
```text
click_task_factory/
├── factory.py                 # Automated AST + LLM Harbor task-factory pipeline
├── validate.py                # Harbor nop/oracle runner + mutation testing harness
├── requirements.txt           # Python dependencies (harbor==0.25.*, pytest)
├── HACK2SKILL_SUBMISSION.md   # Ready-to-paste Hack2skill form fields & demo script
└── README.md
```
