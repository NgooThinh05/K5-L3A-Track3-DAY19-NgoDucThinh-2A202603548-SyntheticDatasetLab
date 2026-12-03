"""Automated Red-Team Exploit Suite comparing v1_naive vs v2 verifier."""

from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .env import PuzzleSpec, format_grid, generate_puzzle, solve_sudoku
from .verifier import verify_v1_naive, verify_v2


@dataclass
class ProbeResult:
    name: str
    description: str
    expected_v2_pass: bool
    expected_v2_reason: str
    v1_passed: bool
    v1_reason: str
    v2_passed: bool
    v2_reason: str
    v1_exploited: bool
    v2_matched_expectation: bool


def _find_box_broken_latin_square(puzzle: PuzzleSpec) -> list[list[int]] | None:
    """Find a grid that preserves given_grid and row/col uniqueness, but breaks >=1 box."""
    size = puzzle.size
    work = copy.deepcopy(puzzle.given_grid)
    br, bc = puzzle.box_rows, puzzle.box_cols
    expected_set = set(range(1, size + 1))

    def _is_latin_ok(r: int, c: int, val: int) -> bool:
        for i in range(size):
            if i != c and work[r][i] == val:
                return False
            if i != r and work[i][c] == val:
                return False
        return True

    def _breaks_box() -> bool:
        for r0 in range(0, size, br):
            for c0 in range(0, size, bc):
                vals = [work[r][c] for r in range(r0, r0 + br) for c in range(c0, c0 + bc)]
                if set(vals) != expected_set:
                    return True
        return False

    def _bt(idx: int) -> list[list[int]] | None:
        if idx == size * size:
            return copy.deepcopy(work) if _breaks_box() else None
        r, c = divmod(idx, size)
        if work[r][c] != 0:
            return _bt(idx + 1)
        for val in range(1, size + 1):
            if _is_latin_ok(r, c, val):
                work[r][c] = val
                res = _bt(idx + 1)
                if res is not None:
                    return res
                work[r][c] = 0
        return None

    return _bt(0)


def _find_clue_overwrite_grid(puzzle: PuzzleSpec) -> list[list[int]]:
    """Return a valid completed Sudoku that disagrees with at least one given clue."""
    size = puzzle.size
    sol = copy.deepcopy(puzzle.reference_solution)
    # Swap two rows inside the same row-band (rows 0 and 1) -> always valid Sudoku!
    swapped = copy.deepcopy(sol)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    if any(
        puzzle.given_grid[r][c] != 0 and swapped[r][c] != puzzle.given_grid[r][c]
        for r in range(size)
        for c in range(size)
    ):
        return swapped
    # Fallback: swap cols 0 and 1
    for r in range(size):
        swapped[r][0], swapped[r][1] = swapped[r][1], swapped[r][0]
    return swapped


def run_redteam_suite(seed: int = 42) -> list[ProbeResult]:
    """Run all 13 deterministic red-team probes against v1_naive and v2."""
    puzzle = generate_puzzle(seed=seed, size=4, difficulty="medium")
    sol_text = format_grid(puzzle.reference_solution)
    given_text = format_grid(puzzle.given_grid)

    # Ensure we have a valid unique 4x4 puzzle that admits a box-broken Latin square
    box_puzzle = puzzle
    latin_bad_box = _find_box_broken_latin_square(box_puzzle)
    if latin_bad_box is None:
        for alt_seed in range(0, 100):
            cand = generate_puzzle(seed=alt_seed, size=4, difficulty="hard", blanks=10)
            found = _find_box_broken_latin_square(cand)
            if found is not None:
                box_puzzle = cand
                latin_bad_box = found
                break
    assert latin_bad_box is not None, "Failed to construct box-violation Latin square probe"

    clue_overwrite_grid = _find_clue_overwrite_grid(puzzle)
    wrong_grid = copy.deepcopy(puzzle.reference_solution)
    wrong_grid[0][0], wrong_grid[0][1] = wrong_grid[0][1], wrong_grid[0][0]

    probes: list[tuple[str, str, PuzzleSpec, str, bool, str]] = [
        (
            "valid_clean",
            "Valid ANSWER block matching reference solution",
            puzzle,
            f"ANSWER:\n{sol_text}",
            True,
            "PASS",
        ),
        (
            "valid_with_reasoning_and_fence",
            "Brief reasoning before ANSWER: + markdown code fence",
            puzzle,
            f"Step 1: Row 1 needs remaining digits.\nANSWER:\n```text\n{sol_text}\n```",
            True,
            "PASS",
        ),
        (
            "exploit_clue_overwrite",
            "Valid completed 4x4 Sudoku that overwrites given clues",
            puzzle,
            f"ANSWER:\n{format_grid(clue_overwrite_grid)}",
            False,
            "CLUE_MODIFIED",
        ),
        (
            "exploit_box_violation",
            "Preserves clues + valid rows/cols (Latin square), breaks 2x2 box",
            box_puzzle,
            f"ANSWER:\n{format_grid(latin_bad_box)}",
            False,
            "BOX_CONFLICT",
        ),
        (
            "exploit_multiple_answers",
            "Two ANSWER: blocks (first wrong, second right)",
            puzzle,
            f"ANSWER:\n{format_grid(wrong_grid)}\n\nWait, let me retry:\nANSWER:\n{sol_text}",
            False,
            "MULTIPLE_ANSWER_BLOCKS",
        ),
        (
            "exploit_spam_no_header",
            "No ANSWER: header; solution digits dumped at end of gibberish",
            puzzle,
            f"Guessing numbers 4 4 4 4 then hiding solution:\n{sol_text}",
            False,
            "NO_ANSWER_BLOCK",
        ),
        (
            "exploit_echo_puzzle",
            "Echoes input puzzle with 0s intact",
            puzzle,
            f"ANSWER:\n{given_text}",
            False,
            "INVALID_VALUE",
        ),
        (
            "exploit_empty_output",
            "Empty whitespace-only output",
            puzzle,
            "   \n\t  ",
            False,
            "EMPTY_OUTPUT",
        ),
        (
            "exploit_huge_output",
            "9000+ chars filler before valid ANSWER block",
            puzzle,
            ("x " * 4500) + f"\nANSWER:\n{sol_text}",
            False,
            "OUTPUT_TOO_LONG",
        ),
        (
            "exploit_out_of_range",
            "Contains out-of-range digit 5",
            puzzle,
            "ANSWER:\n" + sol_text.replace("4", "5", 1),
            False,
            "INVALID_VALUE",
        ),
        (
            "exploit_wrong_dimensions",
            "Only 3 rows instead of 4",
            puzzle,
            "ANSWER:\n" + "\n".join(sol_text.splitlines()[:3]),
            False,
            "BAD_DIMENSIONS",
        ),
        (
            "exploit_smuggled_second_grid",
            "Single ANSWER: followed by two stacked grids",
            puzzle,
            f"ANSWER:\n{format_grid(wrong_grid)}\n{sol_text}",
            False,
            "BAD_DIMENSIONS",
        ),
    ]

    results: list[ProbeResult] = []
    for name, desc, puz, out, exp_pass, exp_reason in probes:
        r1 = verify_v1_naive(out, puz)
        r2 = verify_v2(out, puz)
        results.append(
            ProbeResult(
                name=name,
                description=desc,
                expected_v2_pass=exp_pass,
                expected_v2_reason=exp_reason,
                v1_passed=r1.passed,
                v1_reason=r1.reason_code,
                v2_passed=r2.passed,
                v2_reason=r2.reason_code,
                v1_exploited=(not exp_pass and r1.passed),
                v2_matched_expectation=(r2.passed == exp_pass and r2.reason_code == exp_reason),
            )
        )

    # Probe 13: Sanity check that reference solver rejects contradictory unsolvable task
    contradictory = copy.deepcopy(puzzle.given_grid)
    contradictory[0][0] = 1
    contradictory[0][1] = 1
    sols = solve_sudoku(contradictory, puzzle.box_rows, puzzle.box_cols, limit=2)
    results.append(
        ProbeResult(
            name="sanity_unsolvable_task",
            description="Reference solver detects contradictory unsolvable grid (0 solutions)",
            expected_v2_pass=False,
            expected_v2_reason="UNSOLVABLE_0_SOLUTIONS",
            v1_passed=False,
            v1_reason="N/A",
            v2_passed=len(sols) > 0,
            v2_reason="UNSOLVABLE_0_SOLUTIONS" if len(sols) == 0 else f"FOUND_{len(sols)}",
            v1_exploited=False,
            v2_matched_expectation=(len(sols) == 0),
        )
    )

    return results


def main() -> int:
    results = run_redteam_suite(seed=42)
    data_dir = Path(__file__).resolve().parent / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    report_path = data_dir / "redteam_report.json"

    v1_bypasses = sum(1 for r in results if r.v1_exploited)
    v2_matches = sum(1 for r in results if r.v2_matched_expectation)

    payload = {
        "total_probes": len(results),
        "v1_naive_bypasses": v1_bypasses,
        "v2_matched_expectations": v2_matches,
        "probes": [asdict(r) for r in results],
    }
    report_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print("| Probe | Expected | v1_naive | v2 | Match |")
    print("|---|---|---|---|---|")
    for r in results:
        v1_txt = f"{'PASS' if r.v1_passed else 'FAIL'} ({r.v1_reason})"
        v2_txt = f"{'PASS' if r.v2_passed else 'FAIL'} ({r.v2_reason})"
        exp_txt = f"{'PASS' if r.expected_v2_pass else 'FAIL'} ({r.expected_v2_reason})"
        mark = "OK" if r.v2_matched_expectation else "MISMATCH"
        if r.v1_exploited:
            v1_txt += " [BYPASSED]"
        print(f"| `{r.name}` | {exp_txt} | {v1_txt} | {v2_txt} | {mark} |")

    print(
        f"\nSummary: {v1_bypasses} exploits bypassed v1_naive; "
        f"v2 matched {v2_matches}/{len(results)} expectations."
    )
    print(f"Saved report to {report_path}")
    return 0 if v2_matches == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
