"""Offline re-verification, filtering, deduplication, and metrics for Mini-Sudoku rollouts."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from .env import PuzzleSpec
from .verifier import verify_v1_naive, verify_v2


def _puzzle_from_record(rec: dict) -> PuzzleSpec:
    return PuzzleSpec(
        task_id=rec["task_id"],
        seed=int(rec["seed"]),
        size=int(rec["size"]),
        box_rows=int(rec["box_rows"]),
        box_cols=int(rec["box_cols"]),
        difficulty=rec["difficulty"],
        num_blanks=int(rec["num_blanks"]),
        given_grid=rec["given_grid"],
        reference_solution=rec["reference_solution"],
        prompt=rec["prompt"],
    )


def process_rollouts(
    input_path: Path,
    out_dir: Path,
    dry_run: bool = False,
) -> dict:
    """Re-verify every rollout offline, filter/dedupe, and compute exact stats."""
    records: list[dict] = []
    with input_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))

    by_task: dict[str, list[dict]] = defaultdict(list)
    by_bucket: dict[str, dict[str, int]] = defaultdict(lambda: {"total": 0, "v2_pass": 0, "v1_pass": 0})
    fail_reasons: Counter[str] = Counter()
    v1_false_positives = 0
    v1_false_negatives = 0
    latencies: list[float] = []

    sft_rows: list[dict] = []
    rejected_rows: list[dict] = []
    seen_sft_keys: set[tuple[str, str]] = set()

    total_v2_pass = 0
    total_v1_pass = 0

    for rec in records:
        puzzle = _puzzle_from_record(rec)
        raw_output = rec["raw_output"]
        v1 = verify_v1_naive(raw_output, puzzle)
        v2 = verify_v2(raw_output, puzzle)

        if isinstance(rec.get("latency_sec"), (int, float)):
            latencies.append(float(rec["latency_sec"]))

        bucket = f"{puzzle.size}x{puzzle.size}_{puzzle.difficulty}"
        by_bucket[bucket]["total"] += 1
        if v2.passed:
            total_v2_pass += 1
            by_bucket[bucket]["v2_pass"] += 1
        else:
            fail_reasons[v2.reason_code] += 1

        if v1.passed:
            total_v1_pass += 1
            by_bucket[bucket]["v1_pass"] += 1

        if v1.passed and not v2.passed:
            v1_false_positives += 1
        elif (not v1.passed) and v2.passed:
            v1_false_negatives += 1

        enriched = {
            **rec,
            "v1_reverified": v1.to_dict(),
            "v2_reverified": v2.to_dict(),
        }
        by_task[puzzle.task_id].append(enriched)

        if v2.passed:
            dedupe_key = (puzzle.task_id, raw_output.strip())
            if dedupe_key not in seen_sft_keys:
                seen_sft_keys.add(dedupe_key)
                sft_rows.append(
                    {
                        "task_id": puzzle.task_id,
                        "seed": puzzle.seed,
                        "size": puzzle.size,
                        "difficulty": puzzle.difficulty,
                        "num_blanks": puzzle.num_blanks,
                        "rollout_idx": rec["rollout_idx"],
                        "model": rec.get("model"),
                        "messages": [
                            {"role": "system", "content": rec.get("system_prompt", "")},
                            {"role": "user", "content": puzzle.prompt},
                            {"role": "assistant", "content": raw_output},
                        ],
                        "thinking": rec.get("thinking", ""),
                        "parsed_grid": v2.parsed_grid,
                    }
                )
        else:
            rejected_rows.append(
                {
                    "task_id": puzzle.task_id,
                    "seed": puzzle.seed,
                    "size": puzzle.size,
                    "difficulty": puzzle.difficulty,
                    "rollout_idx": rec["rollout_idx"],
                    "model": rec.get("model"),
                    "prompt": puzzle.prompt,
                    "raw_output": raw_output,
                    "reason_code": v2.reason_code,
                    "details": v2.details,
                    "v1_would_have_passed": v1.passed,
                }
            )

    # Task-level distribution & DPO pair construction
    tasks_with_any_pass = 0
    tasks_mixed_pass_fail = 0
    tasks_all_pass = 0
    tasks_all_fail = 0
    dpo_rows: list[dict] = []

    for task_id, items in sorted(by_task.items()):
        passes = [x for x in items if x["v2_reverified"]["passed"]]
        fails = [x for x in items if not x["v2_reverified"]["passed"]]
        if passes:
            tasks_with_any_pass += 1
        if passes and fails:
            tasks_mixed_pass_fail += 1
            # Deduplicate chosen & rejected texts inside task to avoid duplicate pairs
            seen_pairs: set[tuple[str, str]] = set()
            for p_item in passes:
                for f_item in fails:
                    pair_key = (p_item["raw_output"].strip(), f_item["raw_output"].strip())
                    if pair_key in seen_pairs:
                        continue
                    seen_pairs.add(pair_key)
                    dpo_rows.append(
                        {
                            "task_id": task_id,
                            "size": p_item["size"],
                            "difficulty": p_item["difficulty"],
                            "prompt": p_item["prompt"],
                            "chosen": p_item["raw_output"],
                            "rejected": f_item["raw_output"],
                            "rejected_reason_code": f_item["v2_reverified"]["reason_code"],
                            "rejected_details": f_item["v2_reverified"]["details"],
                        }
                    )
        elif passes and not fails:
            tasks_all_pass += 1
        elif fails and not passes:
            tasks_all_fail += 1

    total_rollouts = len(records)
    total_tasks = len(by_task)

    bucket_summary = {}
    for b_name, counts in sorted(by_bucket.items()):
        tot = counts["total"]
        bucket_summary[b_name] = {
            **counts,
            "v2_pass_rate": round(counts["v2_pass"] / tot, 4) if tot else 0.0,
            "v1_pass_rate": round(counts["v1_pass"] / tot, 4) if tot else 0.0,
        }

    summary = {
        "input_file": str(input_path),
        "models": sorted({rec.get("model", "unknown") for rec in records}),
        "total_tasks": total_tasks,
        "total_rollouts": total_rollouts,
        "v2_pass_rollouts": total_v2_pass,
        "v2_fail_rollouts": total_rollouts - total_v2_pass,
        "v2_pass_rate": round(total_v2_pass / total_rollouts, 4) if total_rollouts else 0.0,
        "v1_naive_pass_rollouts": total_v1_pass,
        "v1_false_positives_caught_by_v2": v1_false_positives,
        "v1_false_negatives": v1_false_negatives,
        "sft_kept_after_dedupe": len(sft_rows),
        "sft_duplicates_removed": total_v2_pass - len(sft_rows),
        "dpo_pairs": len(dpo_rows),
        "rejected_rollouts": len(rejected_rows),
        "tasks_with_at_least_1_pass": tasks_with_any_pass,
        "tasks_mixed_pass_and_fail": tasks_mixed_pass_fail,
        "tasks_all_pass": tasks_all_pass,
        "tasks_all_fail": tasks_all_fail,
        "by_bucket": bucket_summary,
        "fail_reason_counts": dict(fail_reasons.most_common()),
        "latency_sec": {
            "mean": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
            "min": round(min(latencies), 3) if latencies else 0.0,
            "max": round(max(latencies), 3) if latencies else 0.0,
            "total": round(sum(latencies), 2) if latencies else 0.0,
        },
    }

    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        _write_jsonl(out_dir / "dataset_sft.jsonl", sft_rows)
        _write_jsonl(out_dir / "dataset_dpo.jsonl", dpo_rows)
        _write_jsonl(out_dir / "rejected_samples.jsonl", rejected_rows)
        (out_dir / "summary_stats.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    return summary


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    default_dir = Path(__file__).resolve().parent / "data"
    parser = argparse.ArgumentParser(description="Re-verify, filter, dedupe, and summarize rollouts.")
    parser.add_argument("--input", default=str(default_dir / "raw_rollouts.jsonl"))
    parser.add_argument("--out-dir", default=str(default_dir))
    parser.add_argument("--dry-run", action="store_true", help="Compute and print stats without writing files")
    args = parser.parse_args()

    summary = process_rollouts(Path(args.input), Path(args.out_dir), dry_run=args.dry_run)
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
