"""Mini-Sudoku (4x4 & 6x6) environment, deterministic generator, and exact solver."""

from __future__ import annotations

import copy
import random
from dataclasses import asdict, dataclass

from .verifier import VerifyResult, verify_v2

DIFFICULTY_BLANKS: dict[int, dict[str, int]] = {
    4: {"easy": 2, "medium": 3, "hard": 5},
    6: {"easy": 6, "medium": 14, "hard": 20},
    9: {"easy": 36, "medium": 45, "hard": 52},
}


def box_dims(size: int) -> tuple[int, int]:
    """Return (box_rows, box_cols) for supported Sudoku board sizes."""
    if size == 4:
        return (2, 2)
    if size == 6:
        return (2, 3)
    if size == 9:
        return (3, 3)
    raise ValueError(f"Unsupported Sudoku size={size}; expected 4, 6, or 9.")


@dataclass
class PuzzleSpec:
    task_id: str
    seed: int
    size: int
    box_rows: int
    box_cols: int
    difficulty: str
    num_blanks: int
    given_grid: list[list[int]]
    reference_solution: list[list[int]]
    prompt: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class EnvState:
    puzzle: PuzzleSpec
    submitted_output: str | None
    done: bool
    steps: int
    verify_result: dict | None


def is_valid_placement(
    grid: list[list[int]],
    r: int,
    c: int,
    val: int,
    box_rows: int,
    box_cols: int,
) -> bool:
    """Check whether placing `val` at (r, c) violates row, col, or box rules."""
    size = len(grid)
    for idx in range(size):
        if idx != c and grid[r][idx] == val:
            return False
        if idx != r and grid[idx][c] == val:
            return False

    r0 = (r // box_rows) * box_rows
    c0 = (c // box_cols) * box_cols
    for rr in range(r0, r0 + box_rows):
        for cc in range(c0, c0 + box_cols):
            if (rr != r or cc != c) and grid[rr][cc] == val:
                return False
    return True


def _initial_grid_valid(grid: list[list[int]], box_rows: int, box_cols: int) -> bool:
    size = box_rows * box_cols
    if len(grid) != size or any(len(row) != size for row in grid):
        return False
    for r in range(size):
        for c in range(size):
            val = grid[r][c]
            if val == 0:
                continue
            if not (1 <= val <= size):
                return False
            if not is_valid_placement(grid, r, c, val, box_rows, box_cols):
                return False
    return True


def solve_sudoku(
    grid: list[list[int]],
    box_rows: int,
    box_cols: int,
    limit: int = 2,
    rng: random.Random | None = None,
) -> list[list[list[int]]]:
    """Exact MRV backtracking solver; returns up to `limit` valid solutions."""
    if not _initial_grid_valid(grid, box_rows, box_cols):
        return []

    size = len(grid)
    work = copy.deepcopy(grid)
    solutions: list[list[list[int]]] = []
    all_vals = list(range(1, size + 1))

    def _candidates(r: int, c: int) -> list[int]:
        cands = [
            v for v in all_vals if is_valid_placement(work, r, c, v, box_rows, box_cols)
        ]
        if rng is not None and len(cands) > 1:
            rng.shuffle(cands)
        return cands

    def _backtrack() -> None:
        if len(solutions) >= limit:
            return

        best_cell: tuple[int, int] | None = None
        best_cands: list[int] | None = None

        for r in range(size):
            for c in range(size):
                if work[r][c] == 0:
                    cands = _candidates(r, c)
                    if not cands:
                        return
                    if best_cands is None or len(cands) < len(best_cands):
                        best_cell = (r, c)
                        best_cands = cands
                        if len(best_cands) == 1:
                            break
            if best_cands is not None and len(best_cands) == 1:
                break

        if best_cell is None:
            solutions.append(copy.deepcopy(work))
            return

        r, c = best_cell
        assert best_cands is not None
        for val in best_cands:
            work[r][c] = val
            _backtrack()
            work[r][c] = 0
            if len(solutions) >= limit:
                return

    _backtrack()
    return solutions


def format_grid(grid: list[list[int]]) -> str:
    """Format a 2D integer grid as space-separated rows."""
    return "\n".join(" ".join(str(v) for v in row) for row in grid)


def format_puzzle_prompt_grid(grid: list[list[int]]) -> str:
    """Format a 2D integer grid rendering 0 (blanks) as '.' for prompt clarity."""
    return "\n".join(" ".join("." if v == 0 else str(v) for v in row) for row in grid)


def build_prompt(
    given_grid: list[list[int]],
    size: int,
    box_rows: int,
    box_cols: int,
) -> str:
    """Build a concise, unambiguous single-shot CoT prompt without template echo."""
    grid_str = format_puzzle_prompt_grid(given_grid)

    return (
        f"Solve this {size}x{size} Mini-Sudoku puzzle.\n"
        f"Rules:\n"
        f"- Replace every '.' with an integer from 1 to {size}.\n"
        f"- Keep EVERY given digit unchanged in its exact row and column.\n"
        f"- Every row, every column, and every {box_rows}x{box_cols} subgrid box must contain 1..{size} with no repeats.\n\n"
        f"Puzzle ('.' = empty cell):\n"
        f"{grid_str}\n\n"
        f"Instructions:\n"
        f"1. Start with `Reasoning:` and briefly deduce each '.' cell row by row (max 6 short lines), checking row, column, and {box_rows}x{box_cols} box constraints.\n"
        f"2. Double-check that every originally given digit is still in its exact position.\n"
        f"3. End with EXACTLY ONE `ANSWER:` line on its own, followed by exactly {size} lines of {size} space-separated integers (1..{size}), and stop immediately after the last row."
    )


def generate_puzzle(
    seed: int,
    size: int = 4,
    difficulty: str = "medium",
    blanks: int | None = None,
) -> PuzzleSpec:
    """Deterministically generate a Mini-Sudoku puzzle with a unique solution."""
    br, bc = box_dims(size)
    if blanks is None:
        if difficulty not in DIFFICULTY_BLANKS[size]:
            raise ValueError(
                f"Unknown difficulty={difficulty!r}; choose from {list(DIFFICULTY_BLANKS[size])}."
            )
        target_blanks = DIFFICULTY_BLANKS[size][difficulty]
    else:
        target_blanks = blanks

    if not (1 <= target_blanks <= size * size - 1):
        raise ValueError(f"blanks={target_blanks} out of valid range for {size}x{size}.")

    for attempt in range(50):
        rng = random.Random(seed * 1009 + attempt)
        empty = [[0] * size for _ in range(size)]
        solved = solve_sudoku(empty, br, bc, limit=1, rng=rng)
        if not solved:
            continue
        solution = solved[0]
        puzzle_grid = copy.deepcopy(solution)
        coords = [(r, c) for r in range(size) for c in range(size)]
        rng.shuffle(coords)

        removed = 0
        for r, c in coords:
            if removed >= target_blanks:
                break
            backup = puzzle_grid[r][c]
            puzzle_grid[r][c] = 0
            if len(solve_sudoku(puzzle_grid, br, bc, limit=2)) == 1:
                removed += 1
            else:
                puzzle_grid[r][c] = backup

        if removed == target_blanks:
            task_id = f"sudoku_{size}x{size}_{difficulty}_s{seed:04d}"
            prompt = build_prompt(puzzle_grid, size, br, bc)
            return PuzzleSpec(
                task_id=task_id,
                seed=seed,
                size=size,
                box_rows=br,
                box_cols=bc,
                difficulty=difficulty,
                num_blanks=removed,
                given_grid=puzzle_grid,
                reference_solution=solution,
                prompt=prompt,
            )

    raise RuntimeError(
        f"Failed to generate unique {size}x{size} puzzle with {target_blanks} blanks for seed={seed}."
    )


class MiniSudokuEnv:
    """Single-shot Mini-Sudoku environment with reset, actions, step, and verify."""

    def __init__(self) -> None:
        self._state: EnvState | None = None

    @property
    def state(self) -> EnvState:
        if self._state is None:
            raise RuntimeError("Environment not initialized; call reset() first.")
        return self._state

    @property
    def actions(self) -> dict:
        size = self._state.puzzle.size if self._state else "4, 6, or 9"
        return {
            "type": "single_shot_text",
            "description": (
                f"Submit a single string ending with 'ANSWER:' followed by a "
                f"{size}x{size} grid of space-separated integers 1..{size}."
            ),
        }

    def reset(
        self,
        seed: int,
        size: int = 4,
        difficulty: str = "medium",
        blanks: int | None = None,
    ) -> EnvState:
        puzzle = generate_puzzle(seed=seed, size=size, difficulty=difficulty, blanks=blanks)
        self._state = EnvState(
            puzzle=puzzle,
            submitted_output=None,
            done=False,
            steps=0,
            verify_result=None,
        )
        return self._state

    def verify(self, output: str) -> VerifyResult:
        return verify_v2(output, self.state.puzzle)

    def step(self, action: str) -> tuple[EnvState, float, bool, dict]:
        if self.state.done:
            raise RuntimeError("Episode already done; call reset() before step().")
        vr = self.verify(action)
        reward = 1.0 if vr.passed else 0.0
        self._state = EnvState(
            puzzle=self.state.puzzle,
            submitted_output=action,
            done=True,
            steps=1,
            verify_result=vr.to_dict(),
        )
        return self._state, reward, True, vr.to_dict()
