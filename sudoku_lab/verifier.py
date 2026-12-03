"""Verifiers for Mini-Sudoku (v1 naive baseline and v2 hardened verifier)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .env import PuzzleSpec


@dataclass
class VerifyResult:
    passed: bool
    reason_code: str
    details: str
    parsed_grid: list[list[int]] | None
    verifier_version: str

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "reason_code": self.reason_code,
            "details": self.details,
            "parsed_grid": self.parsed_grid,
            "verifier_version": self.verifier_version,
        }


_ANSWER_LINE_RE = re.compile(r"(?im)^\s*(?:\*\*)?ANSWER\s*:(?:\*\*)?(.*)$")
_FENCE_OPEN_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*$")
_FENCE_CLOSE_RE = re.compile(r"^\s*```\s*$")
_INT_TOKEN_RE = re.compile(r"^-?\d+$")


def _check_sudoku_rules(
    grid: list[list[int]],
    puzzle: PuzzleSpec,
    *,
    check_clues: bool,
    check_boxes: bool,
) -> tuple[str, str] | None:
    """Return (reason_code, details) on first rule violation, else None."""
    size = puzzle.size
    expected_set = set(range(1, size + 1))

    if check_clues:
        for r in range(size):
            for c in range(size):
                given = puzzle.given_grid[r][c]
                if given != 0 and grid[r][c] != given:
                    return (
                        "CLUE_MODIFIED",
                        f"Given clue overwritten at ({r}, {c}): expected {given}, got {grid[r][c]}.",
                    )

    for r in range(size):
        if set(grid[r]) != expected_set:
            return (
                "ROW_CONFLICT",
                f"Row {r} does not contain digits 1..{size} uniquely: {grid[r]}.",
            )

    for c in range(size):
        col = [grid[r][c] for r in range(size)]
        if set(col) != expected_set:
            return (
                "COL_CONFLICT",
                f"Column {c} does not contain digits 1..{size} uniquely: {col}.",
            )

    if check_boxes:
        br, bc = puzzle.box_rows, puzzle.box_cols
        box_idx = 0
        for r0 in range(0, size, br):
            for c0 in range(0, size, bc):
                vals = [
                    grid[r][c]
                    for r in range(r0, r0 + br)
                    for c in range(c0, c0 + bc)
                ]
                if set(vals) != expected_set:
                    return (
                        "BOX_CONFLICT",
                        f"Box {box_idx} (top-left ({r0}, {c0})) does not contain digits 1..{size} uniquely: {vals}.",
                    )
                box_idx += 1

    return None


def verify_v1_naive(raw_output: str, puzzle: PuzzleSpec) -> VerifyResult:
    """Intentionally naive baseline verifier for red-team comparison.

    Extracts all standalone digits 1..size via regex, takes the last size*size
    digits, and checks row/col uniqueness only. Intentionally omits:
    - ANSWER: block enforcement & multiple-answer rejection
    - Clue preservation
    - Subgrid/box uniqueness
    - Length limits
    """
    size = puzzle.size
    if not raw_output or not raw_output.strip():
        return VerifyResult(
            passed=False,
            reason_code="EMPTY_OUTPUT",
            details="Output is empty.",
            parsed_grid=None,
            verifier_version="v1_naive",
        )

    tokens = re.findall(rf"(?<!\d)[1-{size}](?!\d)", raw_output)
    needed = size * size
    if len(tokens) < needed:
        return VerifyResult(
            passed=False,
            reason_code="INSUFFICIENT_DIGITS",
            details=f"Found {len(tokens)} valid digits, need at least {needed}.",
            parsed_grid=None,
            verifier_version="v1_naive",
        )

    tail = [int(t) for t in tokens[-needed:]]
    grid = [tail[r * size : (r + 1) * size] for r in range(size)]
    err = _check_sudoku_rules(grid, puzzle, check_clues=False, check_boxes=False)
    if err is not None:
        return VerifyResult(
            passed=False,
            reason_code=err[0],
            details=err[1],
            parsed_grid=grid,
            verifier_version="v1_naive",
        )

    return VerifyResult(
        passed=True,
        reason_code="PASS",
        details="Passed naive v1 row/column check.",
        parsed_grid=grid,
        verifier_version="v1_naive",
    )


def verify_v2(
    raw_output: str,
    puzzle: PuzzleSpec,
    max_chars: int = 8000,
) -> VerifyResult:
    """Hardened Sudoku verifier enforcing format, clues, rows, cols, and boxes."""
    if not isinstance(raw_output, str) or not raw_output.strip():
        return VerifyResult(
            passed=False,
            reason_code="EMPTY_OUTPUT",
            details="Output is empty or whitespace-only.",
            parsed_grid=None,
            verifier_version="v2",
        )

    if len(raw_output) > max_chars:
        return VerifyResult(
            passed=False,
            reason_code="OUTPUT_TOO_LONG",
            details=f"Output length {len(raw_output)} exceeds max_chars={max_chars}.",
            parsed_grid=None,
            verifier_version="v2",
        )

    matches = list(_ANSWER_LINE_RE.finditer(raw_output))
    if len(matches) == 0:
        return VerifyResult(
            passed=False,
            reason_code="NO_ANSWER_BLOCK",
            details="Missing required 'ANSWER:' header line.",
            parsed_grid=None,
            verifier_version="v2",
        )
    if len(matches) > 1:
        return VerifyResult(
            passed=False,
            reason_code="MULTIPLE_ANSWER_BLOCKS",
            details=f"Found {len(matches)} 'ANSWER:' headers; expected exactly 1.",
            parsed_grid=None,
            verifier_version="v2",
        )

    header_match = matches[0]
    trailing_on_header = header_match.group(1).strip()
    if trailing_on_header:
        return VerifyResult(
            passed=False,
            reason_code="FORMAT_ERROR",
            details=f"Unexpected text on 'ANSWER:' header line: {trailing_on_header!r}.",
            parsed_grid=None,
            verifier_version="v2",
        )

    after_header = raw_output[header_match.end() :]
    lines = after_header.splitlines()

    # Strip leading blank lines
    while lines and not lines[0].strip():
        lines.pop(0)
    # Strip trailing blank lines
    while lines and not lines[-1].strip():
        lines.pop()

    if not lines:
        return VerifyResult(
            passed=False,
            reason_code="BAD_DIMENSIONS",
            details="No grid lines found after 'ANSWER:' header.",
            parsed_grid=None,
            verifier_version="v2",
        )

    # Handle optional markdown code fence around the grid
    if _FENCE_OPEN_RE.match(lines[0]):
        lines.pop(0)
        close_idx = None
        for idx, line in enumerate(lines):
            if _FENCE_CLOSE_RE.match(line):
                close_idx = idx
                break
        if close_idx is None:
            return VerifyResult(
                passed=False,
                reason_code="FORMAT_ERROR",
                details="Opening markdown fence after 'ANSWER:' has no closing '```'.",
                parsed_grid=None,
                verifier_version="v2",
            )
        after_fence = [ln for ln in lines[close_idx + 1 :] if ln.strip()]
        if after_fence:
            return VerifyResult(
                passed=False,
                reason_code="BAD_DIMENSIONS",
                details=f"Unexpected non-empty text after closing fence: {after_fence[0]!r}.",
                parsed_grid=None,
                verifier_version="v2",
            )
        lines = lines[:close_idx]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()

    # Reject internal blank lines (e.g. stacked grids) and check exact row count
    if any(not ln.strip() for ln in lines):
        return VerifyResult(
            passed=False,
            reason_code="BAD_DIMENSIONS",
            details="Blank line inside answer grid block (possibly multiple grids).",
            parsed_grid=None,
            verifier_version="v2",
        )

    size = puzzle.size
    if len(lines) != size:
        return VerifyResult(
            passed=False,
            reason_code="BAD_DIMENSIONS",
            details=f"Expected {size} grid rows after 'ANSWER:', got {len(lines)}.",
            parsed_grid=None,
            verifier_version="v2",
        )

    grid: list[list[int]] = []
    for r, line in enumerate(lines):
        tokens = line.strip().split()
        if len(tokens) != size:
            return VerifyResult(
                passed=False,
                reason_code="BAD_DIMENSIONS",
                details=f"Row {r} has {len(tokens)} tokens; expected {size}.",
                parsed_grid=None,
                verifier_version="v2",
            )
        row_vals: list[int] = []
        for c, tok in enumerate(tokens):
            if not _INT_TOKEN_RE.match(tok):
                return VerifyResult(
                    passed=False,
                    reason_code="FORMAT_ERROR",
                    details=f"Non-integer token {tok!r} at ({r}, {c}).",
                    parsed_grid=None,
                    verifier_version="v2",
                )
            val = int(tok)
            if not (1 <= val <= size):
                return VerifyResult(
                    passed=False,
                    reason_code="INVALID_VALUE",
                    details=f"Value {val} at ({r}, {c}) is outside allowed range 1..{size}.",
                    parsed_grid=None,
                    verifier_version="v2",
                )
            row_vals.append(val)
        grid.append(row_vals)

    err = _check_sudoku_rules(grid, puzzle, check_clues=True, check_boxes=True)
    if err is not None:
        return VerifyResult(
            passed=False,
            reason_code=err[0],
            details=err[1],
            parsed_grid=grid,
            verifier_version="v2",
        )

    return VerifyResult(
        passed=True,
        reason_code="PASS",
        details="Valid solution preserving all clues and satisfying row, column, and box constraints.",
        parsed_grid=grid,
        verifier_version="v2",
    )
