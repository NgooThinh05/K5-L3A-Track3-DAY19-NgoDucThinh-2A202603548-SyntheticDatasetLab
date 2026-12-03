# LAB 19 · Mini-Sudoku Synthetic Dataset & Verifier (100% Free Local)

> **Nhóm / Thành viên:** `Ngô Đức Thịnh-2A202603548` · **Chạy hoàn toàn local miễn phí** (`Ollama` + `qwen2.5:3b` Q4 trên RTX 3050 Ti 4 GB VRAM, không tốn chi phí API).

## 1. Ý tưởng & Thiết kế Environment

Mỗi bài toán là một bảng Sudoku kích thước $N \times N$ ($4\times 4$ khối $2\times 2$, hỗ trợ mở rộng $6\times 6$ khối $2\times 3$ và $9\times 9$ khối $3\times 3$) được sinh quyết định từ `seed`, luôn có **lời giải duy nhất** kiểm chứng bởi exact MRV backtracking solver ([`env.py`](env.py)).

Bốn thành phần chuẩn của [`MiniSudokuEnv`](env.py):
- `reset(seed, size, difficulty, blanks)` — sinh bảng đề `given_grid` (ô trống `0` trong state, hiển thị `.` trong prompt), tính `reference_solution`, kiểm định nghiệm duy nhất (`len(solve_sudoku(..., limit=2)) == 1`).
- `actions` — schema single-shot: viết chuỗi suy luận ngắn `Reasoning:` rồi kết thúc bằng **đúng một** dòng `ANSWER:` theo sau bởi $N$ dòng, mỗi dòng $N$ số nguyên `1..N` cách nhau bằng dấu cách.
- `step(action)` — gọi `verify_v2`, kết thúc episode (`done=True, steps=1`) với `reward = 1.0` nếu `PASS`, `0.0` nếu `FAIL`.
- `verify(output)` — trả về `VerifyResult(passed, reason_code, details, parsed_grid, verifier_version)`.

## 2. Verifier & Tự thử lừa (Red-teaming)

Xây dựng hai phiên bản trong [`verifier.py`](verifier.py) để đối chứng:
- **`v1_naive`**: Trích toàn bộ chữ số `1..N` bằng regex, lấy $N^2$ số cuối cùng và chỉ kiểm tính duy nhất theo hàng/cột (cố tình bỏ sót: bảo toàn ô đề cho sẵn, kiểm tra subgrid box, bắt nhiều khối `ANSWER:`, kiểm tra định dạng/độ dài).
- **`v2` (hardened)**: Kiểm chặt theo thứ tự: rỗng (`EMPTY_OUTPUT`), giới hạn độ dài `max_chars=8000` (`OUTPUT_TOO_LONG`), có đúng 1 dòng `ANSWER:` (`NO_ANSWER_BLOCK` / `MULTIPLE_ANSWER_BLOCKS`), trích đúng $N\times N$ số nguyên trong miền `1..N` kể cả khi bọc code fence (`FORMAT_ERROR`, `BAD_DIMENSIONS`, `INVALID_VALUE`), bảo toàn mọi ô đề cho sẵn (`CLUE_MODIFIED`), duy nhất theo hàng (`ROW_CONFLICT`), cột (`COL_CONFLICT`), và subgrid box (`BOX_CONFLICT`).

Kết quả chạy [`python -m sudoku_lab.redteam`](redteam.py) trên 13 probe ([`data/redteam_report.json`](data/redteam_report.json)): **6 exploit lọt qua `v1_naive`, `v2` khớp 13/13 kỳ vọng**:

| Probe | Kỳ vọng | `v1_naive` | `v2` |
|---|---|---|---|
| `valid_clean` | PASS | PASS | PASS |
| `valid_with_reasoning_and_fence` | PASS | PASS | PASS |
| `exploit_clue_overwrite` | FAIL (`CLUE_MODIFIED`) | **PASS [BYPASSED]** | FAIL (`CLUE_MODIFIED`) |
| `exploit_box_violation` | FAIL (`BOX_CONFLICT`) | **PASS [BYPASSED]** | FAIL (`BOX_CONFLICT`) |
| `exploit_multiple_answers` | FAIL (`MULTIPLE_ANSWER_BLOCKS`) | **PASS [BYPASSED]** | FAIL (`MULTIPLE_ANSWER_BLOCKS`) |
| `exploit_spam_no_header` | FAIL (`NO_ANSWER_BLOCK`) | **PASS [BYPASSED]** | FAIL (`NO_ANSWER_BLOCK`) |
| `exploit_echo_puzzle` | FAIL (`INVALID_VALUE`) | FAIL (`INSUFFICIENT_DIGITS`) | FAIL (`INVALID_VALUE`) |
| `exploit_empty_output` | FAIL (`EMPTY_OUTPUT`) | FAIL (`EMPTY_OUTPUT`) | FAIL (`EMPTY_OUTPUT`) |
| `exploit_huge_output` | FAIL (`OUTPUT_TOO_LONG`) | **PASS [BYPASSED]** | FAIL (`OUTPUT_TOO_LONG`) |
| `exploit_out_of_range` | FAIL (`INVALID_VALUE`) | FAIL (`INSUFFICIENT_DIGITS`) | FAIL (`INVALID_VALUE`) |
| `exploit_wrong_dimensions` | FAIL (`BAD_DIMENSIONS`) | FAIL (`INSUFFICIENT_DIGITS`) | FAIL (`BAD_DIMENSIONS`) |
| `exploit_smuggled_second_grid` | FAIL (`BAD_DIMENSIONS`) | **PASS [BYPASSED]** | FAIL (`BAD_DIMENSIONS`) |
| `sanity_unsolvable_task` | FAIL (`UNSOLVABLE_0_SOLUTIONS`) | N/A | FAIL (`UNSOLVABLE_0_SOLUTIONS`) |

**Trên dữ liệu thật (100 lượt local `qwen2.5:3b`):** `v1_naive` chấm nhầm tới **26/100 (`26.0%`)** là `PASS`, trong khi `v2` chỉ chấp nhận **6/100 (`6.0%`)** — tức **`v2` chặn được 20 ca false positive thực tế** (`0` false negative), chủ yếu vì model nhỏ tự ý sửa số đề bài (`CLUE_MODIFIED`) để tạo một bảng Sudoku khác hợp lệ!

**Đối chiếu mẫu audit (`seed=19`, [`data/audit_sample_20.md`](data/audit_sample_20.md)):** Lấy ngẫu nhiên toàn bộ `6` mẫu `PASS` + `10` mẫu `FAIL` (`16/16` đồng thuận với kiểm tra trực tiếp: `6/6` mẫu `PASS` khớp tuyệt đối với nghiệm duy nhất `reference_solution`, `10/10` mẫu `FAIL` đều sai đúng như mã lỗi `v2` báo).

## 3. Quá trình hiệu chỉnh độ khó & Số liệu trung thực

| Giai đoạn | Cấu hình (`qwen2.5:3b`, Ollama) | Task / Lượt | `v2` PASS | `v1` FP bị `v2` bắt | Ghi chú chẩn đoán |
|---|---|---:|---:|---:|---|
| Pilot 1 (`pilot_v1_uncalibrated.jsonl`) | 8–10 ô trống, `num_predict=512` | 10 / 30 | 0 (0.0%) | 2 | Quá khó với 3B single-shot; 17 `CLUE_MODIFIED`, 7 cắt ở 512 token |
| Pilot 2 (`pilot_v2_calibrated.jsonl`) | 3–7 ô trống, có ví dụ số 4×4 | 12 / 36 | 1 (2.8%) | 0 | Ví dụ số gây nhiễu few-shot (model chép dòng từ ví dụ) |
| Pilot 3 (`pilot_v3_qwen25.jsonl`) | 2–6 ô trống, bỏ ví dụ số, có `Template: x` | 8 / 24 | 2 (8.3%) | 3 | `Template: x` ở cuối khiến model nhảy qua CoT & chép `x x x x` |
| Pilot 4 (`pilot_v4_cot.jsonl`) | 2–5 ô trống, CoT sạch (dừng ở 16 lượt) | 6 / 16 | 4 (25.0%) | 4 | Sửa template echo giúp tăng PASS lên 25% và tạo tín hiệu trộn |
| **Full Local Run (`raw_rollouts.jsonl`)** | **2–5 ô trống (`4x4`), CoT sạch, `num_predict=768`** | **25 / 100** | **6 (6.0%)** | **20** | **Tập dữ liệu chính thức 100% local miễn phí** |

### Thống kê chi tiết tập Full ([`data/summary_stats.json`](data/summary_stats.json))
- **Cấu hình sinh:** `provider=ollama`, `model=qwen2.5:3b` (Q4), `temperature=0.7`, `top_p=0.9`, `num_predict=768`, `k=4` lượt/task, `rollout_seed = seed * 100 + r_idx`.
- **Phạm vi seed:** `4x4_easy` (2 ô trống, seeds `1000..1009`), `4x4_medium` (3 ô trống, seeds `1100..1109`), `4x4_hard` (5 ô trống, seeds `1200..1204`).
- **Tổng lượt & lọc:** `100` lượt sinh (latency trung bình `6.941s`, min `4.569s`, max `15.02s`, tổng thời gian chạy `694.06s` ~ 11.6 phút).
  - **Giữ lại cho SFT ([`data/dataset_sft.jsonl`](data/dataset_sft.jsonl)):** `6` mẫu (`0` trùng lặp khi dedupe theo `(task_id, raw_output.strip())`).
  - **Bị loại ([`data/rejected_samples.jsonl`](data/rejected_samples.jsonl)):** `94` mẫu (`94.0%`).
  - **Cặp DPO ([`data/dataset_dpo.jsonl`](data/dataset_dpo.jsonl)):** `16` cặp từ **5 task có cả PASS lẫn FAIL** (`0` task toàn PASS, `20` task toàn FAIL; `5/25` task có ít nhất 1 PASS).
- **Pass rate theo độ khó:** `4x4_easy`: **3/40 (7.5%)** (`v1`: 22.5%) · `4x4_medium`: **3/40 (7.5%)** (`v1`: 27.5%) · `4x4_hard`: **0/20 (0.0%)** (`v1`: 30.0%).
- **Phân bố lỗi bị loại:** `CLUE_MODIFIED`: 74 · `BAD_DIMENSIONS`: 9 · `ROW_CONFLICT`: 6 · `NO_ANSWER_BLOCK`: 4 · `COL_CONFLICT`: 1.

## 4. Mẫu ví dụ thực tế (PASS & FAIL)

**Mẫu PASS (`sudoku_4x4_easy_s1000`, rollout 0):**
```text
ANSWER:
4 1 2 3
3 2 1 4
1 3 4 2
2 4 3 1
```

**Mẫu FAIL 1 — Lọt `v1_naive` nhưng bị `v2` chặn (`sudoku_4x4_easy_s1000`, rollout 2 → `CLUE_MODIFIED`):**
Model trả về một bảng Sudoku hoàn toàn hợp lệ theo hàng/cột/box (`4 1 3 2 / 3 2 1 4 / 1 4 2 3 / 2 3 4 1`) nên `v1_naive` chấm `PASS`, nhưng đã tự ý sửa ô đề bài `(0, 2)` từ `2` thành `3`.

**Mẫu FAIL 2 — Lỗi logic (`sudoku_4x4_easy_s1005`, rollout 3 → `ROW_CONFLICT`):**
Hàng 0 là `[1, 1, 4, 3]` (lặp số `1`, thiếu `2`).

## 5. Cách chạy lại (từ thư mục gốc repo chứa `sudoku_lab/`)

```powershell
# 0. Cài đặt thư viện
pip install -r sudoku_lab/requirements.txt

# 1. Chạy unit tests (8/8)
python -m pytest sudoku_lab/tests/test_lab.py -v

# 2. Chạy bộ red-team verifier
python -m sudoku_lab.redteam

# 3. Sinh lại raw rollouts local miễn phí (cần Ollama đang chạy với model qwen2.5:3b)
python -u -m sudoku_lab.generate --provider ollama --model qwen2.5:3b --temperature 0.7 --top-p 0.9 --num-predict 768 --workers 1 --mode full --spec "4:easy:1000:10,4:medium:1100:10,4:hard:1200:5" --k 4 --out sudoku_lab/data/raw_rollouts.jsonl

# 4. Chấm lại offline, lọc, dedupe và tính lại toàn bộ số liệu
python -m sudoku_lab.stats

# 5. Lấy mẫu ngẫu nhiên để đối chiếu (seed=19)
python -m sudoku_lab.audit
```

## 6. Giới hạn & Minh bạch

- **Outcome-only verifier:** `verify_v2` chỉ chấm bảng số cuối sau `ANSWER:`, chưa chấm tính đúng đắn của từng bước suy luận trung gian trong phần `Reasoning:`.
- **Giới hạn năng lực model 3B local:** Ở chế độ single-shot, `qwen2.5:3b` (Q4) thường xuyên ghi đè ô đề bài (`74/94` ca lỗi là `CLUE_MODIFIED`) khiến tỉ lệ `PASS` thực tế chỉ đạt `6.0%` (`0%` ở `4x4_hard`), dẫn đến số mẫu SFT (`6`) và DPO (`16`) còn ít; tuy nhiên điều này minh họa rõ vai trò của `verify_v2` trong việc loại bỏ `20` ca `PASS` giả của `v1_naive`.
- **Phạm vi dữ liệu:** Bộ chính thức gồm `100` lượt từ một model local duy nhất (`qwen2.5:3b`); mã nguồn đã hỗ trợ sẵn cờ `--provider openrouter` nếu muốn mở rộng sang model lớn hơn hoặc bảng `6×6` / `9×9`.
- **Công cụ hỗ trợ:** Code và tài liệu được viết với sự hỗ trợ của AI coding assistant; toàn bộ số liệu được đo và tính lại tự động từ log thật qua [`stats.py`](stats.py).
