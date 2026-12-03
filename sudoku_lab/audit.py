"""Deterministic 20-sample random audit (10 PASS + 10 FAIL) for manual cross-checking."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from .env import PuzzleSpec, format_grid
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


def run_audit(
    input_path: Path,
    out_dir: Path,
    n_pass: int = 10,
    n_fail: int = 10,
    audit_seed: int = 19,
) -> dict:
    """Randomly sample n_pass PASS and n_fail FAIL rollouts and save JSON + Markdown."""
    pass_items: list[dict] = []
    fail_items: list[dict] = []

    with input_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            puzzle = _puzzle_from_record(rec)
            v1 = verify_v1_naive(rec["raw_output"], puzzle)
            v2 = verify_v2(rec["raw_output"], puzzle)
            item = {
                "task_id": puzzle.task_id,
                "rollout_idx": int(rec["rollout_idx"]),
                "size": puzzle.size,
                "box_rows": puzzle.box_rows,
                "box_cols": puzzle.box_cols,
                "difficulty": puzzle.difficulty,
                "num_blanks": puzzle.num_blanks,
                "model": rec.get("model"),
                "v2_passed": v2.passed,
                "v2_reason": v2.reason_code,
                "v2_details": v2.details,
                "v1_passed": v1.passed,
                "v1_reason": v1.reason_code,
                "given_grid": puzzle.given_grid,
                "reference_solution": puzzle.reference_solution,
                "parsed_grid": v2.parsed_grid,
                "raw_output_snippet": rec["raw_output"][-400:].strip(),
            }
            if v2.passed:
                pass_items.append(item)
            else:
                fail_items.append(item)

    rng = random.Random(audit_seed)
    sampled_pass = rng.sample(pass_items, min(n_pass, len(pass_items)))
    sampled_fail = rng.sample(fail_items, min(n_fail, len(fail_items)))

    combined: list[dict] = []
    for idx, entry in enumerate(sampled_pass + sampled_fail, start=1):
        combined.append({"idx": idx, **entry})

    payload = {
        "input_file": str(input_path),
        "audit_seed": audit_seed,
        "pool_pass_count": len(pass_items),
        "pool_fail_count": len(fail_items),
        "sampled_pass_count": len(sampled_pass),
        "sampled_fail_count": len(sampled_fail),
        "samples": combined,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "audit_sample_20.json"
    md_path = out_dir / "audit_sample_20.md"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    md_lines = [
        f"# Random Audit Sample ({len(combined)} items: {len(sampled_pass)} PASS + {len(sampled_fail)} FAIL, seed={audit_seed})",
        "",
        "| # | Task | r | Bucket | `v2` | `v1` | Chi tiết |",
        "|---:|---|---:|---|---|---|---|",
    ]
    for s in combined:
        v2_lbl = f"**PASS**" if s["v2_passed"] else f"FAIL (`{s['v2_reason']}`)"
        v1_lbl = "PASS" if s["v1_passed"] else f"FAIL (`{s['v1_reason']}`)"
        if s["v1_passed"] and not s["v2_passed"]:
            v1_lbl += " [FP]"
        md_lines.append(
            f"| {s['idx']} | `{s['task_id']}` | {s['rollout_idx']} | "
            f"{s['size']}x{s['size']} {s['difficulty']} | {v2_lbl} | {v1_lbl} | {s['v2_details']} |"
        )
    md_lines.append("")
    for s in combined:
        md_lines.append(f"### #{s['idx']} · `{s['task_id']}` (rollout {s['rollout_idx']}) — {'PASS' if s['v2_passed'] else 'FAIL: ' + s['v2_reason']}")
        md_lines.append(f"- **Details:** {s['v2_details']}")
        md_lines.append(f"- **Given grid:** `{s['given_grid']}`")
        if s["parsed_grid"] is not None:
            md_lines.append("```text\n" + format_grid(s["parsed_grid"]) + "\n```")
        else:
            md_lines.append("```text\n" + s["raw_output_snippet"] + "\n```")
        md_lines.append("")

    md_path.write_text("\n".join(md_lines), encoding="utf-8")
    return payload


def main() -> int:
    default_dir = Path(__file__).resolve().parent / "data"
    parser = argparse.ArgumentParser(description="Sample 20 random rollouts (10 PASS + 10 FAIL) for audit.")
    parser.add_argument("--input", default=str(default_dir / "raw_rollouts.jsonl"))
    parser.add_argument("--out-dir", default=str(default_dir))
    parser.add_argument("--seed", type=int, default=19)
    args = parser.parse_args()

    payload = run_audit(Path(args.input), Path(args.out_dir), audit_seed=args.seed)
    print(
        f"Sampled {payload['sampled_pass_count']} PASS + {payload['sampled_fail_count']} FAIL "
        f"(seed={payload['audit_seed']}) from {payload['pool_pass_count']} PASS / {payload['pool_fail_count']} FAIL."
    )
    print("| # | Task | r | Bucket | v2 | v1 | Details |")
    print("|---:|---|---:|---|---|---|---|")
    for s in payload["samples"]:
        v2_txt = "PASS" if s["v2_passed"] else f"FAIL ({s['v2_reason']})"
        v1_txt = "PASS" if s["v1_passed"] else f"FAIL ({s['v1_reason']})"
        if s["v1_passed"] and not s["v2_passed"]:
            v1_txt += " [FP]"
        print(
            f"| {s['idx']} | {s['task_id']} | {s['rollout_idx']} | "
            f"{s['size']}x{s['size']}_{s['difficulty']} | {v2_txt} | {v1_txt} | {s['v2_details']} |"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
