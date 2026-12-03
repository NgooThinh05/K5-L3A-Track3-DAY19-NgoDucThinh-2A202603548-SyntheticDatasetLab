# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `NgoDucThinh`
- Lớp: `L3A`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): `https://github.com/NgooThinh05/K5-L3A-Track3-DAY19-NgoDucThinh-2A202603548-SyntheticDatasetLab` (thư mục `sudoku_lab/`, báo cáo chính tại [sudoku_lab/README.md](sudoku_lab/README.md))
- Task nhóm chọn: `Mini-Sudoku (4x4, hỗ trợ mở rộng 6x6 & 9x9) — giải câu đố Sudoku nghiệm duy nhất ở chế độ single-shot và chấm/lọc synthetic dataset bằng code verifier`

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Ngô Đức Thịnh | 2A202603548 | Toàn bộ |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## NgoDucThinh-2A202603548

### Phần việc phụ trách

Phụ trách toàn bộ cả hai phần của lab (nhóm 1 người):
- **Phần 1 (Environment, Verifier, Red-team & Unit tests):** `sudoku_lab/env.py`, `sudoku_lab/verifier.py`, `sudoku_lab/redteam.py`, `sudoku_lab/tests/test_lab.py`.
- **Phần 2 (Sinh rollout local miễn phí, chấm lại offline, lọc/dedupe, audit & README):** `sudoku_lab/generate.py`, `sudoku_lab/stats.py`, `sudoku_lab/audit.py`, `sudoku_lab/requirements.txt`, `sudoku_lab/README.md`, và dữ liệu trong `sudoku_lab/data/`.

### Đóng góp cụ thể

- **Environment (`MiniSudokuEnv`):** thiết kế đầy đủ `reset(seed)`, `actions`, `step(action)`, `verify(output)` kèm exact MRV backtracking solver bảo đảm 100% puzzle sinh ra từ `seed` có nghiệm duy nhất.
- **Verifier (`v1_naive` vs `v2`):** `v2` kiểm tra chặt theo thứ tự: rỗng (`EMPTY_OUTPUT`), giới hạn độ dài `<= 8000` (`OUTPUT_TOO_LONG`), đúng 1 dòng `ANSWER:` (`NO_ANSWER_BLOCK` / `MULTIPLE_ANSWER_BLOCKS`), đúng kích thước `N×N` và số nguyên `1..N` (`FORMAT_ERROR`, `BAD_DIMENSIONS`, `INVALID_VALUE`), bảo toàn mọi ô đề cho sẵn (`CLUE_MODIFIED`), và duy nhất theo hàng/cột/subgrid box (`ROW_CONFLICT`, `COL_CONFLICT`, `BOX_CONFLICT`).
- **Tự thử lừa verifier (Red-team):** chạy 13 probe đối chứng `v1_naive` vs `v2` (`sudoku_lab/redteam.py`): **6 exploit lọt qua `v1_naive`** (`exploit_clue_overwrite`, `exploit_box_violation`, `exploit_multiple_answers`, `exploit_spam_no_header`, `exploit_huge_output`, `exploit_smuggled_second_grid`), còn `v2` chặn toàn bộ và khớp **13/13** kỳ vọng. Trên 100 lượt chạy thật, `v2` chặn được **20 ca false positive** mà `v1_naive` chấm nhầm PASS (`26/100` PASS ở `v1_naive` vs `6/100` PASS ở `v2`).
- **Dataset (100% local miễn phí qua Ollama `qwen2.5:3b` Q4):** sau 4 vòng hiệu chỉnh độ khó & prompt (Pilot 1–4), sinh **100 lượt** trên **25 task** (`10` `4x4_easy`, `10` `4x4_medium`, `5` `4x4_hard`, `4` lượt/task, `temperature=0.7`, `top_p=0.9`, `num_predict=768`). Giữ **6 mẫu PASS** cho SFT (`0` trùng lặp sau dedupe), ghép được **16 cặp DPO** từ **5 task** có cả PASS lẫn FAIL, và lưu toàn bộ **94 mẫu bị loại** kèm lý do (`CLUE_MODIFIED`: 74, `BAD_DIMENSIONS`: 9, `ROW_CONFLICT`: 6, `NO_ANSWER_BLOCK`: 4, `COL_CONFLICT`: 1).
- **Minh bạch công cụ:** có sử dụng AI coding assistant để hỗ trợ viết code và tài liệu; toàn bộ verifier, red-team, audit 16 mẫu ngẫu nhiên (`seed=19`, `6/6` PASS khớp nghiệm duy nhất) và số liệu đều được chạy kiểm chứng trực tiếp.

### Bằng chứng

- Mã nguồn & báo cáo: thư mục `sudoku_lab/`, báo cáo chính [sudoku_lab/README.md](sudoku_lab/README.md), dữ liệu tại `sudoku_lab/data/raw_rollouts.jsonl`, `dataset_sft.jsonl`, `dataset_dpo.jsonl`, `rejected_samples.jsonl`, `summary_stats.json`, `redteam_report.json`, `audit_sample_20.md`.
- Lệnh chạy lại từ thư mục gốc repo để kiểm chứng và tính lại toàn bộ số liệu:
  - `python -m pytest sudoku_lab/tests/test_lab.py -v` (`8/8 passed`)
  - `python -m sudoku_lab.redteam` (`13/13` khớp, `6` bypass `v1_naive`)
  - `python -m sudoku_lab.stats` (tính lại offline toàn bộ thống kê từ `raw_rollouts.jsonl`)
  - `python -m sudoku_lab.audit` (tái lập 16 mẫu audit với `seed=19`)
- Phần giới hạn đã ghi nhận: `verify_v2` là outcome-only verifier (chưa chấm từng bước suy luận trung gian), và ở `4x4_hard` (5 ô trống) `qwen2.5:3b` đạt `0/20` PASS (đã nêu rõ trong [sudoku_lab/README.md](sudoku_lab/README.md)).
