# Random Audit Sample (16 items: 6 PASS + 10 FAIL, seed=19)

| # | Task | r | Bucket | `v2` | `v1` | Chi tiết |
|---:|---|---:|---|---|---|---|
| 1 | `sudoku_4x4_medium_s1107` | 0 | 4x4 medium | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 2 | `sudoku_4x4_easy_s1000` | 0 | 4x4 easy | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 3 | `sudoku_4x4_medium_s1106` | 0 | 4x4 medium | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 4 | `sudoku_4x4_easy_s1006` | 1 | 4x4 easy | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 5 | `sudoku_4x4_medium_s1100` | 0 | 4x4 medium | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 6 | `sudoku_4x4_easy_s1000` | 1 | 4x4 easy | **PASS** | PASS | Valid solution preserving all clues and satisfying row, column, and box constraints. |
| 7 | `sudoku_4x4_medium_s1102` | 0 | 4x4 medium | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (0, 1): expected 1, got 3. |
| 8 | `sudoku_4x4_medium_s1108` | 1 | 4x4 medium | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (0, 0): expected 4, got 2. |
| 9 | `sudoku_4x4_medium_s1100` | 1 | 4x4 medium | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (0, 0): expected 2, got 1. |
| 10 | `sudoku_4x4_hard_s1200` | 0 | 4x4 hard | FAIL (`NO_ANSWER_BLOCK`) | FAIL (`ROW_CONFLICT`) | Missing required 'ANSWER:' header line. |
| 11 | `sudoku_4x4_easy_s1005` | 0 | 4x4 easy | FAIL (`CLUE_MODIFIED`) | FAIL (`ROW_CONFLICT`) | Given clue overwritten at (0, 1): expected 1, got 2. |
| 12 | `sudoku_4x4_hard_s1200` | 2 | 4x4 hard | FAIL (`CLUE_MODIFIED`) | PASS [FP] | Given clue overwritten at (0, 2): expected 4, got 3. |
| 13 | `sudoku_4x4_easy_s1009` | 0 | 4x4 easy | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (1, 2): expected 2, got 1. |
| 14 | `sudoku_4x4_easy_s1003` | 3 | 4x4 easy | FAIL (`BAD_DIMENSIONS`) | FAIL (`COL_CONFLICT`) | Expected 4 grid rows after 'ANSWER:', got 5. |
| 15 | `sudoku_4x4_medium_s1104` | 0 | 4x4 medium | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (0, 0): expected 4, got 1. |
| 16 | `sudoku_4x4_medium_s1101` | 1 | 4x4 medium | FAIL (`CLUE_MODIFIED`) | FAIL (`COL_CONFLICT`) | Given clue overwritten at (0, 0): expected 2, got 3. |

### #1 · `sudoku_4x4_medium_s1107` (rollout 0) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[2, 1, 3, 4], [3, 0, 2, 1], [1, 3, 4, 0], [0, 2, 1, 3]]`
```text
2 1 3 4
3 4 2 1
1 3 4 2
4 2 1 3
```

### #2 · `sudoku_4x4_easy_s1000` (rollout 0) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[4, 1, 2, 3], [3, 2, 1, 4], [1, 3, 4, 0], [2, 4, 3, 0]]`
```text
4 1 2 3
3 2 1 4
1 3 4 2
2 4 3 1
```

### #3 · `sudoku_4x4_medium_s1106` (rollout 0) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[2, 3, 4, 0], [1, 4, 2, 3], [4, 1, 0, 2], [3, 2, 0, 4]]`
```text
2 3 4 1
1 4 2 3
4 1 3 2
3 2 1 4
```

### #4 · `sudoku_4x4_easy_s1006` (rollout 1) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[3, 0, 4, 2], [0, 2, 1, 3], [2, 4, 3, 1], [1, 3, 2, 4]]`
```text
3 1 4 2
4 2 1 3
2 4 3 1
1 3 2 4
```

### #5 · `sudoku_4x4_medium_s1100` (rollout 0) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[2, 3, 1, 4], [0, 4, 2, 3], [4, 2, 3, 1], [0, 1, 0, 2]]`
```text
2 3 1 4
1 4 2 3
4 2 3 1
3 1 4 2
```

### #6 · `sudoku_4x4_easy_s1000` (rollout 1) — PASS
- **Details:** Valid solution preserving all clues and satisfying row, column, and box constraints.
- **Given grid:** `[[4, 1, 2, 3], [3, 2, 1, 4], [1, 3, 4, 0], [2, 4, 3, 0]]`
```text
4 1 2 3
3 2 1 4
1 3 4 2
2 4 3 1
```

### #7 · `sudoku_4x4_medium_s1102` (rollout 0) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 1): expected 1, got 3.
- **Given grid:** `[[2, 1, 3, 4], [0, 0, 1, 0], [1, 2, 4, 3], [4, 3, 2, 1]]`
```text
2 3 1 4
1 2 4 3
4 3 2 1
2 1 4 3
```

### #8 · `sudoku_4x4_medium_s1108` (rollout 1) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 0): expected 4, got 2.
- **Given grid:** `[[4, 3, 1, 2], [1, 2, 3, 0], [0, 4, 2, 1], [0, 1, 4, 3]]`
```text
2 4 1 3
1 2 4 3
4 3 2 1
3 1 4 2
```

### #9 · `sudoku_4x4_medium_s1100` (rollout 1) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 0): expected 2, got 1.
- **Given grid:** `[[2, 3, 1, 4], [0, 4, 2, 3], [4, 2, 3, 1], [0, 1, 0, 2]]`
```text
1 3 4 2
4 2 1 3
2 1 4 3
3 4 2 1
```

### #10 · `sudoku_4x4_hard_s1200` (rollout 0) — FAIL: NO_ANSWER_BLOCK
- **Details:** Missing required 'ANSWER:' header line.
- **Given grid:** `[[1, 0, 4, 0], [4, 2, 1, 0], [2, 4, 0, 0], [3, 1, 2, 4]]`
```text
fourth row must be 2 to avoid a repeat in the third column.
- The fourth column's third row must be 2 to avoid a repeat in the third column.
- The fourth column's third row must be 4 to avoid a repeat in the third column.
- The fourth column's second row must be 1 to avoid a repeat in the second column.
- The fourth column's second row must be 2 to avoid a repeat in the second column.
- The fourth
```

### #11 · `sudoku_4x4_easy_s1005` (rollout 0) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 1): expected 1, got 2.
- **Given grid:** `[[0, 1, 4, 3], [4, 3, 1, 2], [1, 2, 3, 4], [3, 4, 0, 1]]`
```text
1 2 4 3
4 3 1 2
1 2 3 4
3 4 1 1
```

### #12 · `sudoku_4x4_hard_s1200` (rollout 2) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 2): expected 4, got 3.
- **Given grid:** `[[1, 0, 4, 0], [4, 2, 1, 0], [2, 4, 0, 0], [3, 1, 2, 4]]`
```text
1 2 3 4
2 1 4 3
3 4 1 2
4 3 2 1
```

### #13 · `sudoku_4x4_easy_s1009` (rollout 0) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (1, 2): expected 2, got 1.
- **Given grid:** `[[2, 3, 1, 4], [4, 0, 2, 3], [1, 4, 3, 2], [0, 2, 4, 1]]`
```text
2 3 1 4
4 2 1 3
1 4 3 2
3 1 4 2
```

### #14 · `sudoku_4x4_easy_s1003` (rollout 3) — FAIL: BAD_DIMENSIONS
- **Details:** Expected 4 grid rows after 'ANSWER:', got 5.
- **Given grid:** `[[4, 1, 3, 0], [2, 3, 4, 1], [3, 2, 0, 4], [1, 4, 2, 3]]`
```text
n (1,1-4) and the 2x2 box constraint for (1,3).
- (3,3) must be 1 as it's the only number left to satisfy the row (3,1-4) and the column (3,1-4).
- (4,1) must be 3 as it's the only number left to satisfy the row (4,1-4) and the column (1,1-4).

ANSWER:
4 1 3 2  
2 3 4 1  
3 1 2 4  
1 4 3 2  
Note: The original puzzle had a mistake. The correct answer should be a repeat of the original grid values.
```

### #15 · `sudoku_4x4_medium_s1104` (rollout 0) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 0): expected 4, got 1.
- **Given grid:** `[[4, 1, 0, 2], [0, 3, 1, 4], [0, 2, 4, 3], [3, 4, 2, 1]]`
```text
1 3 2 4
3 2 4 1
2 1 3 4
4 1 2 3
```

### #16 · `sudoku_4x4_medium_s1101` (rollout 1) — FAIL: CLUE_MODIFIED
- **Details:** Given clue overwritten at (0, 0): expected 2, got 3.
- **Given grid:** `[[2, 1, 3, 4], [0, 4, 1, 0], [4, 3, 0, 1], [1, 2, 4, 3]]`
```text
3 4 1 2
1 3 2 4
4 3 1 2
2 4 1 3
```
