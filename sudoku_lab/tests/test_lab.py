"""Unit tests for Mini-Sudoku environment, solver, verifier, red-team, and stats."""

from __future__ import annotations

import copy
import json
from pathlib import Path

from sudoku_lab.audit import run_audit

from sudoku_lab.env import MiniSudokuEnv, format_grid, generate_puzzle, solve_sudoku
from sudoku_lab.redteam import run_redteam_suite
from sudoku_lab.stats import process_rollouts
from sudoku_lab.verifier import verify_v2


def test_generator_determinism_and_unique_solutions() -> None:
    p1 = generate_puzzle(seed=7, size=4, difficulty="medium")
    p2 = generate_puzzle(seed=7, size=4, difficulty="medium")
    assert p1 == p2
    assert p1.num_blanks == 3

    for size, diff in [(4, "easy"), (4, "medium"), (4, "hard"), (6, "easy"), (6, "medium")]:
        for s in range(6):
            p = generate_puzzle(seed=100 + s, size=size, difficulty=diff)
            sols = solve_sudoku(p.given_grid, p.box_rows, p.box_cols, limit=2)
            assert len(sols) == 1, f"{p.task_id} did not have a unique solution"
            assert sols[0] == p.reference_solution


def test_solver_rejects_contradictory_grid() -> None:
    p = generate_puzzle(seed=1, size=4, difficulty="easy")
    bad = copy.deepcopy(p.given_grid)
    bad[0][0] = 2
    bad[0][1] = 2
    assert solve_sudoku(bad, p.box_rows, p.box_cols, limit=2) == []


def test_env_reset_step_and_verify() -> None:
    env = MiniSudokuEnv()
    state = env.reset(seed=42, size=4, difficulty="medium")
    assert not state.done
    assert "single_shot_text" == env.actions["type"]

    good_out = "Thinking...\nANSWER:\n" + format_grid(state.puzzle.reference_solution)
    next_state, reward, done, info = env.step(good_out)
    assert done is True
    assert reward == 1.0
    assert info["reason_code"] == "PASS"
    assert next_state.steps == 1

    env.reset(seed=42, size=4, difficulty="medium")
    _, reward_bad, _, info_bad = env.step("ANSWER:\n1 2 3 4\n1 2 3 4\n1 2 3 4\n1 2 3 4")
    assert reward_bad == 0.0
    assert info_bad["passed"] is False


def test_verify_v2_6x6_and_fence() -> None:
    p6 = generate_puzzle(seed=5, size=6, difficulty="easy")
    out = "Done!\n**ANSWER:**\n```\n" + format_grid(p6.reference_solution) + "\n```\n"
    res = verify_v2(out, p6)
    assert res.passed is True
    assert res.reason_code == "PASS"


def test_9x9_generation_and_verify() -> None:
    for diff in ("easy", "medium"):
        p9 = generate_puzzle(seed=1, size=9, difficulty=diff)
        assert p9.box_rows == 3 and p9.box_cols == 3
        sols = solve_sudoku(p9.given_grid, p9.box_rows, p9.box_cols, limit=2)
        assert len(sols) == 1
        assert sols[0] == p9.reference_solution
        res = verify_v2("ANSWER:\n" + format_grid(p9.reference_solution), p9)
        assert res.passed is True
        assert res.reason_code == "PASS"


def test_redteam_suite_all_13_probes() -> None:
    results = run_redteam_suite(seed=42)
    assert len(results) == 13
    bypasses = {r.name for r in results if r.v1_exploited}
    assert {
        "exploit_clue_overwrite",
        "exploit_box_violation",
        "exploit_multiple_answers",
        "exploit_spam_no_header",
    }.issubset(bypasses)
    for r in results:
        assert r.v2_matched_expectation, f"Probe {r.name} failed expectation: {r}"


def test_stats_pipeline_on_fixture(tmp_path: Path) -> None:
    p1 = generate_puzzle(seed=10, size=4, difficulty="medium")
    p2 = generate_puzzle(seed=11, size=4, difficulty="medium")
    good_out = "ANSWER:\n" + format_grid(p1.reference_solution)
    bad_out = "ANSWER:\n" + format_grid(p1.given_grid)  # contains 0s -> INVALID_VALUE

    rows = [
        {
            "task_id": p1.task_id,
            "seed": p1.seed,
            "size": p1.size,
            "box_rows": p1.box_rows,
            "box_cols": p1.box_cols,
            "difficulty": p1.difficulty,
            "num_blanks": p1.num_blanks,
            "given_grid": p1.given_grid,
            "reference_solution": p1.reference_solution,
            "system_prompt": "sys",
            "prompt": p1.prompt,
            "model": "mock-model",
            "rollout_idx": 0,
            "raw_output": good_out,
            "latency_sec": 1.0,
        },
        {
            "task_id": p1.task_id,
            "seed": p1.seed,
            "size": p1.size,
            "box_rows": p1.box_rows,
            "box_cols": p1.box_cols,
            "difficulty": p1.difficulty,
            "num_blanks": p1.num_blanks,
            "given_grid": p1.given_grid,
            "reference_solution": p1.reference_solution,
            "system_prompt": "sys",
            "prompt": p1.prompt,
            "model": "mock-model",
            "rollout_idx": 1,
            "raw_output": good_out,  # duplicate PASS
            "latency_sec": 1.5,
        },
        {
            "task_id": p1.task_id,
            "seed": p1.seed,
            "size": p1.size,
            "box_rows": p1.box_rows,
            "box_cols": p1.box_cols,
            "difficulty": p1.difficulty,
            "num_blanks": p1.num_blanks,
            "given_grid": p1.given_grid,
            "reference_solution": p1.reference_solution,
            "system_prompt": "sys",
            "prompt": p1.prompt,
            "model": "mock-model",
            "rollout_idx": 2,
            "raw_output": bad_out,
            "latency_sec": 2.0,
        },
        {
            "task_id": p2.task_id,
            "seed": p2.seed,
            "size": p2.size,
            "box_rows": p2.box_rows,
            "box_cols": p2.box_cols,
            "difficulty": p2.difficulty,
            "num_blanks": p2.num_blanks,
            "given_grid": p2.given_grid,
            "reference_solution": p2.reference_solution,
            "system_prompt": "sys",
            "prompt": p2.prompt,
            "model": "mock-model",
            "rollout_idx": 0,
            "raw_output": "",
            "latency_sec": 0.5,
        },
    ]

    raw_path = tmp_path / "raw.jsonl"
    raw_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    summary = process_rollouts(raw_path, out_dir, dry_run=False)

    assert summary["total_tasks"] == 2
    assert summary["total_rollouts"] == 4
    assert summary["v2_pass_rollouts"] == 2
    assert summary["sft_kept_after_dedupe"] == 1
    assert summary["sft_duplicates_removed"] == 1
    assert summary["dpo_pairs"] == 1
    assert summary["rejected_rollouts"] == 2
    assert summary["tasks_mixed_pass_and_fail"] == 1
    assert summary["tasks_all_fail"] == 1
    assert (out_dir / "dataset_sft.jsonl").exists()
    assert (out_dir / "dataset_dpo.jsonl").exists()
    assert (out_dir / "rejected_samples.jsonl").exists()
    assert (out_dir / "summary_stats.json").exists()


def test_audit_random_sampling(tmp_path: Path) -> None:
    p1 = generate_puzzle(seed=21, size=4, difficulty="easy")
    good_out = "ANSWER:\n" + format_grid(p1.reference_solution)
    bad_out = "ANSWER:\n" + format_grid(p1.given_grid)

    rows = []
    for idx in range(15):
        rows.append(
            {
                "task_id": p1.task_id,
                "seed": p1.seed,
                "size": p1.size,
                "box_rows": p1.box_rows,
                "box_cols": p1.box_cols,
                "difficulty": p1.difficulty,
                "num_blanks": p1.num_blanks,
                "given_grid": p1.given_grid,
                "reference_solution": p1.reference_solution,
                "prompt": p1.prompt,
                "model": "mock",
                "rollout_idx": idx,
                "raw_output": good_out if idx < 12 else bad_out,
            }
        )
    # Add 10 more bad rows so both pools have >= 10 items
    for idx in range(15, 25):
        rows.append({**rows[-1], "rollout_idx": idx, "raw_output": bad_out})

    raw_path = tmp_path / "raw_audit.jsonl"
    raw_path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    payload = run_audit(raw_path, tmp_path / "audit_out", n_pass=10, n_fail=10, audit_seed=19)
    assert payload["sampled_pass_count"] == 10
    assert payload["sampled_fail_count"] == 10
    assert len(payload["samples"]) == 20
    assert (tmp_path / "audit_out" / "audit_sample_20.json").exists()
    assert (tmp_path / "audit_out" / "audit_sample_20.md").exists()
