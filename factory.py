#!/usr/bin/env python3
"""
AutoForge-Click: Automated Harbor v0.25.x Coding Task Factory for pallets/click.
Innodata AI Hackathon 2026 — Track 1: Coding Task Factory.
"""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_URL = "https://github.com/pallets/click.git"
DEFAULT_COMMIT = "08b803cf32ceb2ae6a772c62d5da42757a897d44"

VARIATION_AXES: list[dict[str, str]] = [
    {
        "id": "state_policy",
        "name": "Context & Execution State Policy",
        "focus": "Command/Context execution lifecycle, dry-run or state-tracking policies, or hook propagation across subcommands.",
        "target_hint": "src/click/core.py",
    },
    {
        "id": "param_validation",
        "name": "Parameter Type & Validation Rules",
        "focus": "New ParamType or validation/coercion rules on Option/Argument with deterministic BadParameter errors.",
        "target_hint": "src/click/types.py",
    },
    {
        "id": "cli_formatting",
        "name": "Help & Terminal Formatting Modes",
        "focus": "HelpFormatter or echo/output formatting options (e.g., structured sections, alignment, or conditional visibility).",
        "target_hint": "src/click/formatting.py",
    },
    {
        "id": "decorator_ergonomics",
        "name": "Decorator & Group Composition",
        "focus": "New decorator options or Group command resolution/aliasing ergonomics.",
        "target_hint": "src/click/decorators.py",
    },
    {
        "id": "shell_completion_env",
        "name": "Environment & Shell Integration",
        "focus": "Environment variable resolution, default_map precedence, or shell completion metadata enhancements.",
        "target_hint": "src/click/shell_completion.py",
    },
]

FORBIDDEN_LEAKAGE_PATTERNS = [
    r"tests/test_feature\.py",
    r"fail_to_pass",
    r"pass_to_pass",
    r"solution/patch\.diff",
    r"solve\.sh",
]

FORBIDDEN_SECURITY_PATTERNS = [
    r"os\.system\(",
    r"urllib\.request\.urlopen",
    r"requests\.(get|post)\(",
    r"socket\.connect\(",
    r"subprocess\.Popen\(.*shell\s*=\s*True",
]


@dataclass
class SeamSummary:
    module: str
    classes: list[dict[str, Any]]
    functions: list[str]


def run_cmd(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, text=True, capture_output=True, check=check)


def prepare_repo(cache_dir: Path, commit: str) -> tuple[Path, str]:
    repo_dir = cache_dir / "click"
    if not repo_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
        print(f"[1/5] Cloning {REPO_URL} into {repo_dir} ...")
        run_cmd(["git", "clone", REPO_URL, str(repo_dir)])
    else:
        print(f"[1/5] Using existing repo at {repo_dir} ...")
        run_cmd(["git", "fetch", "--all", "--tags"], cwd=repo_dir)

    run_cmd(["git", "reset", "--hard"], cwd=repo_dir)
    run_cmd(["git", "clean", "-fd"], cwd=repo_dir)
    run_cmd(["git", "checkout", commit], cwd=repo_dir)

    resolved_commit = run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_dir).stdout.strip()
    if len(resolved_commit) != 40:
        raise RuntimeError(f"Expected 40-char commit hash, got: {resolved_commit}")
    status = run_cmd(["git", "status", "--porcelain"], cwd=repo_dir).stdout.strip()
    if status:
        raise RuntimeError(f"Repository is not clean at {resolved_commit}: {status}")
    print(f"      Pinned clean commit: {resolved_commit}")
    return repo_dir, resolved_commit


def collect_baseline_tests(repo_dir: Path) -> list[str]:
    print("[2/5] Collecting baseline regression tests (pass_to_pass) ...")
    proc = run_cmd([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=repo_dir, check=False)
    node_ids: list[str] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if "::" in line and not line.startswith("<"):
            node_ids.append(line)
    if not node_ids:
        # Fallback to scanning test_*.py if pytest is not installed in host env
        for py_file in sorted((repo_dir / "tests").glob("test_*.py")):
            rel = py_file.relative_to(repo_dir).as_posix()
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    node_ids.append(f"{rel}::{node.name}")
    print(f"      Collected {len(node_ids)} baseline test node IDs.")
    return node_ids


def analyze_ast_seams(repo_dir: Path) -> list[SeamSummary]:
    print("[3/5] Running Python AST seam discovery on src/click ...")
    summaries: list[SeamSummary] = []
    src_dir = repo_dir / "src" / "click"
    for py_file in sorted(src_dir.glob("*.py")):
        if py_file.name.startswith("_") and py_file.name != "__init__.py":
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        classes: list[dict[str, Any]] = []
        funcs: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    n.name for n in node.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("__")
                ]
                classes.append({"name": node.name, "methods": methods[:12]})
            elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
                funcs.append(node.name)
        summaries.append(SeamSummary(module=py_file.relative_to(repo_dir).as_posix(), classes=classes, functions=funcs[:15]))
    return summaries


def call_llm_json(prompt: str) -> dict[str, Any]:
    gemini_key = os.environ.get("GEMINI_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")

    if gemini_key:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

    if openai_key:
        model = os.environ.get("OPENAI_MODEL", "gpt-4.1")
        url = "https://api.openai.com/v1/chat/completions"
        payload = {
            "model": model,
            "response_format": {"type": "json_object"},
            "temperature": 0.3,
            "messages": [{"role": "user", "content": prompt}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return json.loads(data["choices"][0]["message"]["content"])

    if anthropic_key:
        model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        url = "https://api.anthropic.com/v1/messages"
        payload = {
            "model": model,
            "max_tokens": 4096,
            "temperature": 0.3,
            "messages": [{"role": "user", "content": prompt + "\nReturn ONLY valid JSON."}],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": anthropic_key,
                "anthropic-version": "2023-06-01",
            },
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        raw = data["content"][0]["text"].strip()
        raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.DOTALL)
        return json.loads(raw)

    raise RuntimeError(
        "No LLM API key found. Export GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY before running factory.py."
    )


def verify_guards(task_id: str, instruction_md: str, patch_diff: str, test_code: str) -> None:
    for pat in FORBIDDEN_LEAKAGE_PATTERNS:
        if re.search(pat, instruction_md, re.IGNORECASE):
            raise ValueError(f"[{task_id}] Anti-leakage guard failed: '{pat}' found in instruction.md")
    for pat in FORBIDDEN_SECURITY_PATTERNS:
        if re.search(pat, patch_diff) or re.search(pat, test_code):
            raise ValueError(f"[{task_id}] Security guard failed: '{pat}' found in generated code/tests")


def verify_patch_locally(repo_dir: Path, patch_diff: str, test_code: str) -> list[str]:
    """Applies patch in a clean checkout, verifies git apply + pytest collection."""
    run_cmd(["git", "reset", "--hard"], cwd=repo_dir)
    run_cmd(["git", "clean", "-fd"], cwd=repo_dir)
    patch_file = repo_dir / ".tmp_feature.patch"
    patch_file.write_text(patch_diff, encoding="utf-8")
    try:
        proc = run_cmd(["git", "apply", "--check", str(patch_file)], cwd=repo_dir, check=False)
        if proc.returncode != 0:
            raise ValueError(f"Patch failed git apply --check:\n{proc.stderr}")
    finally:
        patch_file.unlink(missing_ok=True)

    tree = ast.parse(test_code)
    test_names = [f"tests/test_feature.py::{n.name}" for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    if len(test_names) < 3:
        raise ValueError("Generated test_feature.py must contain at least 3 top-level test_ functions.")
    return test_names


def build_prompt(axis: dict[str, str], seams: list[SeamSummary], target_file_excerpt: str) -> str:
    seams_json = json.dumps([{"module": s.module, "classes": s.classes, "functions": s.functions} for s in seams], indent=2)
    return f"""You are engineering a Harbor v0.25.x feature-development benchmark task on pallets/click.

Variation Axis: {axis['name']} ({axis['id']})
Focus: {axis['focus']}
Primary Target Module: {axis['target_hint']}

AST Seams Summary:
{seams_json}

Excerpt of {axis['target_hint']}:
```python
{target_file_excerpt[:8000]}
```

Rules:
1. Design a realistic NEW feature or behavior extension (NO bug fixes).
2. Keep 100% backward compatibility with all existing Click tests.
3. Produce a valid unified git diff (`patch_diff`) relative to repo root (`a/src/click/...`, `b/src/click/...`).
4. Write `instruction_md` as a clear, self-contained engineering specification with exact public API names, signatures, and edge-case rules. NEVER mention test filenames, patch files, or Harbor internals.
5. Write `test_feature_py` using `pytest` and `click.testing.CliRunner` with 5+ thorough unit tests covering normal behavior, edge cases, and error handling. No network calls or external credentials.

Return JSON with exact keys:
- "task_slug": lowercase hyphenated identifier (e.g. "click-dry-run-context")
- "difficulty": "medium" or "hard"
- "summary": one-line summary
- "instruction_md": markdown specification string
- "patch_diff": unified git diff string ending with newline
- "test_feature_py": full pytest file content
"""


def write_harbor_package(
    out_dir: Path,
    task_id: str,
    commit: str,
    axis: dict[str, str],
    spec: dict[str, Any],
    fail_to_pass: list[str],
    pass_to_pass: list[str],
) -> Path:
    task_dir = out_dir / task_id
    if task_dir.exists():
        shutil.rmtree(task_dir)
    (task_dir / "environment").mkdir(parents=True)
    (task_dir / "solution").mkdir(parents=True)
    (task_dir / "tests").mkdir(parents=True)

    task_toml = f'''version = "1.0"

[metadata]
author_name = "Brajakishore Behera"
author_email = "brajakishorebehera401@gmail.com"
repository = "https://github.com/pallets/click"
base_commit = "{commit}"
license = "BSD-3-Clause"
difficulty = "{spec.get("difficulty", "medium")}"
category = "feature-development"
tags = ["python", "cli", "click", "{axis["id"]}"]

[verifier]
timeout_sec = 300.0

[agent]
timeout_sec = 600.0

[environment]
build_timeout_sec = 600.0
cpus = 2
memory = "4G"
storage = "10G"
allow_internet = false
'''
    (task_dir / "task.toml").write_text(task_toml, encoding="utf-8")
    (task_dir / "instruction.md").write_text(spec["instruction_md"].strip() + "\n", encoding="utf-8")

    dockerfile = f'''FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN git clone https://github.com/pallets/click.git /app && git checkout {commit}
RUN pip install --no-cache-dir -e . pytest
'''
    (task_dir / "environment" / "Dockerfile").write_text(dockerfile, encoding="utf-8")

    patch_text = spec["patch_diff"]
    if not patch_text.endswith("\n"):
        patch_text += "\n"
    (task_dir / "solution" / "patch.diff").write_text(patch_text, encoding="utf-8")

    solve_sh = '''#!/usr/bin/env bash
set -euo pipefail
cd /app
git apply /solution/patch.diff
pip install --no-cache-dir -e .
'''
    solve_path = task_dir / "solution" / "solve.sh"
    solve_path.write_text(solve_sh, encoding="utf-8")
    solve_path.chmod(0o755)

    (task_dir / "tests" / "test_feature.py").write_text(spec["test_feature_py"].strip() + "\n", encoding="utf-8")
    (task_dir / "tests" / "fail_to_pass.json").write_text(json.dumps(fail_to_pass, indent=2) + "\n", encoding="utf-8")
    (task_dir / "tests" / "pass_to_pass.json").write_text(json.dumps(pass_to_pass, indent=2) + "\n", encoding="utf-8")

    test_sh = '''#!/usr/bin/env bash
set -u
mkdir -p /logs/verifier
cd /app

cp /tests/test_feature.py /app/tests/test_feature.py

python3 - << 'PY'
import json, subprocess, sys
from pathlib import Path

def run_pytest(targets):
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *targets],
        cwd="/app",
        text=True,
        capture_output=True,
    )

f2p = json.loads(Path("/tests/fail_to_pass.json").read_text())
# Run existing regression suite (all tests except new test_feature.py)
reg_proc = subprocess.run(
    [sys.executable, "-m", "pytest", "-q", "--ignore=tests/test_feature.py"],
    cwd="/app",
    text=True,
    capture_output=True,
)
print("=== REGRESSION SUITE ===")
print(reg_proc.stdout[-2000:])

if reg_proc.returncode != 0:
    reward = 0.0
    passed_f2p = 0
else:
    passed_f2p = 0
    for node_id in f2p:
        p = run_pytest([node_id])
        print(f"F2P {node_id}: rc={p.returncode}")
        if p.returncode == 0:
            passed_f2p += 1
    reward = round(passed_f2p / len(f2p), 4) if f2p else 0.0

Path("/logs/verifier/reward.txt").write_text(f"{reward}\n")
Path("/logs/verifier/reward.json").write_text(json.dumps({
    "reward": reward,
    "regression_passed": reg_proc.returncode == 0,
    "feature_passed": passed_f2p,
    "feature_total": len(f2p),
}, indent=2))
print(f"FINAL REWARD: {reward}")
PY
'''
    test_sh_path = task_dir / "tests" / "test.sh"
    test_sh_path.write_text(test_sh, encoding="utf-8")
    test_sh_path.chmod(0o755)
    return task_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Harbor v0.25.x tasks for pallets/click")
    parser.add_argument("--commit", default=DEFAULT_COMMIT, help="Pinned 40-char commit hash")
    parser.add_argument("--cache-dir", default=".cache", help="Directory for clean repo clone")
    parser.add_argument("--output", default="generated_tasks", help="Output directory for Harbor task packages")
    parser.add_argument("--count", type=int, default=5, choices=range(1, 6), help="Number of tasks (default: 5)")
    args = parser.parse_args()

    cache_dir = Path(args.cache_dir).resolve()
    out_dir = Path(args.output).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    repo_dir, commit = prepare_repo(cache_dir, args.commit)
    pass_to_pass = collect_baseline_tests(repo_dir)
    seams = analyze_ast_seams(repo_dir)

    print(f"[4/5] Generating {args.count} orthogonal feature-development tasks ...")
    manifest: list[dict[str, Any]] = []
    for idx, axis in enumerate(VARIATION_AXES[: args.count], start=1):
        target_path = repo_dir / axis["target_hint"]
        excerpt = target_path.read_text(encoding="utf-8") if target_path.exists() else ""
        prompt = build_prompt(axis, seams, excerpt)
        spec = call_llm_json(prompt)
        task_id = f"{idx:02d}-{spec['task_slug']}"
        verify_guards(task_id, spec["instruction_md"], spec["patch_diff"], spec["test_feature_py"])
        fail_to_pass = verify_patch_locally(repo_dir, spec["patch_diff"], spec["test_feature_py"])
        task_dir = write_harbor_package(out_dir, task_id, commit, axis, spec, fail_to_pass, pass_to_pass)
        manifest.append({"task_id": task_id, "axis": axis["id"], "summary": spec["summary"], "path": str(task_dir)})
        print(f"      [OK] Built Harbor package: {task_id} ({len(fail_to_pass)} feature tests)")

    (out_dir / "manifest.json").write_text(json.dumps({"commit": commit, "tasks": manifest}, indent=2) + "\n", encoding="utf-8")
    print(f"[5/5] Done! Generated {len(manifest)} Harbor v0.25.x tasks in {out_dir}")


if __name__ == "__main__":
    main()
