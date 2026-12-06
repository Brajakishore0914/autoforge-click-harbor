# Hack2skill Submission Copy-Paste Sheet

## 1. Challenges Dropdown
Select: **Coding Task Factory**

---

## 2. Prototype Brief (904 / 1024 characters)
AutoForge-Click is an automated coding task factory built for Harbor v0.25.x that transforms the pinned `pallets/click` repository (commit `08b803cf32ceb2ae6a772c62d5da42757a897d44`) into containerized, zero-leakage feature-development benchmark tasks. Rather than hand-crafting tasks, the pipeline clones the repository at a verified clean baseline, collects all existing `pytest` regression node IDs, and performs Python AST seam discovery across `src/click/`. It then synthesizes 5 substantively distinct feature-development tasks across 5 orthogonal behavioral axes (context/state policy, parameter validation, CLI formatting, decorator ergonomics, and shell/env integration) while enforcing anti-leakage and security guards. Each output strictly conforms to Harbor v0.25.x (`task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, `tests/test.sh`, `fail_to_pass.json`, `pass_to_pass.json`) and passes `nop` (0.0) and `oracle` (1.0) Docker validation.

---

## 3. Technology Stack being used (362 / 1024 characters)
Python 3.12, Harbor v0.25.x CLI & Container Harness, Docker, Git, Python `ast` module (architectural seam discovery), `pytest` & `click.testing.CliRunner` (feature + regression verification), LLM Synthesis (Gemini 2.5 / OpenAI / Anthropic via REST API), SWE-bench-style `fail_to_pass.json` / `pass_to_pass.json` gating, and automated `nop`/`oracle` validation runner.

---

## 4. 2-Minute Demo Video Script
1. **0:00–0:25 (Problem & Setup):** Show `README.md` and `git status` of the clean `pallets/click` checkout at `08b803cf32ceb2ae6a772c62d5da42757a897d44`.
2. **0:25–1:00 (Run `factory.py`):** Run `python3 factory.py --output generated_tasks --count 5` and show AST seam discovery + 5 Harbor task folders being generated.
3. **1:00–1:25 (Inspect Package):** Briefly open one generated `task.toml`, `instruction.md`, `solution/patch.diff`, and `tests/fail_to_pass.json`.
4. **1:25–2:00 (Harbor Validation):** Run `python3 validate.py --tasks-dir generated_tasks --out-dir validation_logs --mutate` and highlight `nop = 0.0` and `oracle = 1.0` in the terminal output.
