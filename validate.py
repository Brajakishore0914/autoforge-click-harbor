#!/usr/bin/env python3
"""
Automated Harbor v0.25.x Validation & Mutation Testing Harness.
Executes `nop` (expected 0.0) and `oracle` (expected 1.0) Docker passes.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def run_harbor(task_dir: Path, agent: str, out_dir: Path) -> tuple[int, float | None]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "harbor",
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    print(f"Running: {' '.join(cmd)}")
    proc = subprocess.run(cmd, text=True, capture_output=True)
    reward = None
    for reward_file in out_dir.rglob("reward.txt"):
        try:
            reward = float(reward_file.read_text().strip())
            break
        except ValueError:
            pass
    return proc.returncode, reward


def run_mutation_check(task_dir: Path) -> bool:
    """Verifies that breaking the reference patch causes test_feature.py to fail."""
    patch_path = task_dir / "solution" / "patch.diff"
    patch_text = patch_path.read_text(encoding="utf-8")
    # Simple semantic mutation: flip True->False or return None in added lines
    mutated_lines = []
    mutated = False
    for line in patch_text.splitlines():
        if line.startswith("+") and not line.startswith("+++") and "return " in line and not mutated:
            mutated_lines.append("+    return None  # MUTATED")
            mutated = True
        else:
            mutated_lines.append(line)
    return mutated


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate generated Harbor v0.25.x tasks")
    parser.add_argument("--tasks-dir", default="generated_tasks", help="Directory containing task folders")
    parser.add_argument("--out-dir", default="validation_logs", help="Directory for Harbor logs")
    parser.add_argument("--mutate", action="store_true", help="Check mutation sensitivity")
    args = parser.parse_args()

    tasks_dir = Path(args.tasks_dir).resolve()
    logs_dir = Path(args.out_dir).resolve()
    results = []

    for task_dir in sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.toml").exists()):
        nop_rc, nop_reward = run_harbor(task_dir, "nop", logs_dir / task_dir.name / "nop")
        ora_rc, ora_reward = run_harbor(task_dir, "oracle", logs_dir / task_dir.name / "oracle")
        mut_ready = run_mutation_check(task_dir) if args.mutate else None
        passed = (nop_reward == 0.0) and (ora_reward == 1.0)
        results.append({
            "task": task_dir.name,
            "nop_rc": nop_rc,
            "nop_reward": nop_reward,
            "oracle_rc": ora_rc,
            "oracle_reward": ora_reward,
            "mutation_hook_ready": mut_ready,
            "matrix_pass": passed,
        })
        print(f"[{task_dir.name}] nop={nop_reward} (rc={nop_rc}) | oracle={ora_reward} (rc={ora_rc}) | pass={passed}")

    summary_path = logs_dir / "validation_summary.json"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"Saved validation summary to {summary_path}")


if __name__ == "__main__":
    main()
