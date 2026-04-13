(python3.11) D:\Vin\Day08\Vinno>python index.py
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
============================================================
 SPRINT 1: BUILD RAG INDEX
============================================================
Đang khởi tạo index từ: D:\Vin\Day08\Vinno\data\docs
Processing: access_control_sop.txt
Đã index 7 chunks
Processing: hr_leave_policy.txt
Đã index 5 chunks
Processing: it_helpdesk_faq.txt
Đã index 6 chunks
Processing: policy_refund_v4.txt
Đã index 6 chunks
Processing: sla_p1_2026.txt
Đã index 6 chunks

Tổng số chunks trong hệ thống: 30

--- KIỂM TRA CHẤT LƯỢNG INDEX ---

=== Top 3 chunks trong index ===

[Chunk 1] ID: access_control_sop_0
  Source: it/access-control-sop.md
  Section: Section 1: Phạm vi và mục đích
  Date: 2026-01-01
  Text: Tài liệu này quy định quy trình cấp phép truy cập vào các hệ thống nội bộ của công ty. Áp dụng cho tất cả nhân viên, contractor, và third-party vendor...

[Chunk 2] ID: access_control_sop_1
  Source: it/access-control-sop.md
  Section: Section 2: Phân cấp quyền truy cập
  Date: 2026-01-01
  Text: Level 1  Read Only: Áp dụng cho: Tất cả nhân viên mới trong 30 ngày đầu. Phê duyệt: Line Manager. Thời gian xử lý: 1 ngày làm việc.  Level 2  Standard...

[Chunk 3] ID: access_control_sop_2
  Source: it/access-control-sop.md
  Section: Section 3: Quy trình yêu cầu cấp quyền
  Date: 2026-01-01
  Text: Bước 1: Nhân viên tạo Access Request ticket trên Jira (project IT-ACCESS). Bước 2: Line Manager phê duyệt yêu cầu trong 1 ngày làm việc. Bước 3: IT Ad...
========================================

=== Metadata Report (Tổng: 30 chunks) ===

Phân bố Department:
  - IT Security: 7 chunks
  - HR: 5 chunks
  - IT: 12 chunks
  - CS: 6 chunks

Phân bố Source:
  - it/access-control-sop.md: 7 chunks
  - hr/leave-policy-2026.pdf: 5 chunks
  - support/helpdesk-faq.md: 6 chunks
  - policy/refund-v4.pdf: 6 chunks
  - support/sla-p1-2026.pdf: 6 chunks

Mọi chunks đều có Effective Date.
========================================

 Hoàn thành Sprint 1!
Giờ bạn có thể chuyển sang Sprint 2: Baseline Retrieval + Answer.

(python3.11) D:\Vin\Day08\Vinno>python rag_answer.py
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
============================================================
 SPRINT 2 + 3: RAG ANSWER PIPELINE
============================================================

--- SPRINT 2: BASELINE (Dense Only) ---

Query: SLA xử lý ticket P1 là bao lâu?
 Answer: SLA xử lý ticket P1 là 4 giờ cho việc xử lý và khắc phục sau khi có phản hồi ban đầu trong 15 phút kể từ khi ticket được tạo [2].
 Sources: ['support/sla-p1-2026.pdf', 'support/helpdesk-faq.md']

Query: Ai phải phê duyệt để cấp quyền Level 3?
 Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống.
 Sources: ['it/access-control-sop.md', 'support/helpdesk-faq.md']

============================================================
 SPRINT 3: TUNING COMPARISON (Hybrid + Rerank)
============================================================

================================================================================
 EXPERIMENT: Comparing Retrieval Strategies
Query: Quy trình cấp quyền Level 3 và phê duyệt?
================================================================================

STRATEGY: Baseline (Dense Only)
----------------------------------------
Top Source: it/access-control-sop.md | Section: Section 4: Escalation khi cần thay đổi quyền hệ thống
Retrieval Score: 0.5623
🤖 Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống.
Cited Sources: ['it/access-control-sop.md']

STRATEGY: Keyword Only (BM25)
----------------------------------------
Top Source: it/access-control-sop.md | Section: Section 4: Escalation khi cần thay đổi quyền hệ thống
Retrieval Score: 1.0000
🤖 Answer: Quy trình cấp quyền Level 3 bao gồm các bước sau:

1. Nhân viên tạo Access Request ticket trên Jira (project IT-ACCESS).
2. Line Manager phê duyệt yêu cầu trong 1 ngày làm việc.
3. IT Admin kiểm tra compliance và cấp quyền.
4. IT Security review với Level 3 và Level 4.
5. Nhân viên nhận thông báo qua email khi quyền được cấp [2].
Cited Sources: ['it/access-control-sop.md']

STRATEGY: Hybrid (Dense + BM25)
----------------------------------------
Top Source: it/access-control-sop.md | Section: Section 4: Escalation khi cần thay đổi quyền hệ thống
Retrieval Score: 0.0164
🤖 Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống.
Cited Sources: ['it/access-control-sop.md']

STRATEGY: Advanced (Hybrid + Rerank)
----------------------------------------
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
config.json: 100%|████████████████████████████████████████████████████████████████████████████| 794/794 [00:00<?, ?B/s]
model.safetensors: 100%|██████████████████████████████████████████████████████████| 90.9M/90.9M [00:16<00:00, 5.61MB/s]
tokenizer_config.json: 1.33kB [00:00, 1.32MB/s]
vocab.txt: 232kB [00:00, 23.9MB/s]
tokenizer.json: 711kB [00:00, 2.13MB/s]
special_tokens_map.json: 100%|████████████████████████████████████████████████████████████████| 132/132 [00:00<?, ?B/s]
Top Source: it/access-control-sop.md | Section: Section 3: Quy trình yêu cầu cấp quyền
Rerank Score: 0.0148
🤖 Answer: Quy trình cấp quyền Level 3 (Elevated Access) bao gồm các bước sau:

1. Áp dụng cho: Team Lead, Senior Engineer, Manager.
2. Phê duyệt: Line Manager + IT Admin + IT Security.
3. Thời gian xử lý: 3 ngày làm việc [3].
Cited Sources: ['it/access-control-sop.md']

================================================================================


--- Testing Abstain Policy ---
Query: Mức phạt vi phạm SLA là bao nhiêu?
 Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống.

============================================================
 PIPELINE READY FOR GRADING QUESTIONS
============================================================
 Nhắc nhở cho Tech Lead (Thông):
  1. Đảm bảo file .env đã có API_KEY.
  2. Lúc 17:00, chạy script grading để tạo logs/grading_run.json.
  3. Check kỹ xem sources có bị trống không trước khi nộp.

(python3.11) D:\Vin\Day08\Vinno>python eval.py
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
C:\Users\LEGION\miniconda3\envs\python3.11\Lib\site-packages\huggingface_hub\file_download.py:949: FutureWarning: `resume_download` is deprecated and will be removed in version 1.0.0. Downloads always resume when possible. If you want to force a new download, use `force_download=True`.
  warnings.warn(
============================================================
Sprint 4: Evaluation & Scorecard
============================================================

Loading test questions từ: D:\Vin\Day08\Vinno\data\test_questions.json
Tìm thấy 10 câu hỏi
  [q01] SLA xử lý ticket P1 là bao lâu? (SLA)
  [q02] Khách hàng có thể yêu cầu hoàn tiền trong bao nhiêu ngày? (Refund)
  [q03] Ai phải phê duyệt để cấp quyền Level 3? (Access Control)
  ...

--- Chạy Baseline ---
Lưu ý: Cần hoàn thành Sprint 2 trước khi chạy scorecard!

======================================================================
Chạy scorecard: baseline_dense
Config: {'retrieval_mode': 'dense', 'top_k_search': 10, 'top_k_select': 3, 'use_rerank': False, 'label': 'baseline_dense'}
======================================================================

[q01] SLA xử lý ticket P1 là bao lâu?
  Answer: SLA xử lý ticket P1 bao gồm phản hồi ban đầu trong 15 phút kể từ khi ticket được tạo và thời gian xử...
  Faithful: 5 | Relevant: 5 | Recall: 5 | Complete: 5

[q02] Khách hàng có thể yêu cầu hoàn tiền trong bao nhiêu ngày?
  Answer: Khách hàng có thể yêu cầu hoàn tiền trong vòng 7 ngày làm việc kể từ thời điểm xác nhận đơn hàng [1]...
  Faithful: 5 | Relevant: 5 | Recall: 5 | Complete: 5

[q03] Ai phải phê duyệt để cấp quyền Level 3?
  Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống....
  Faithful: 5 | Relevant: 1 | Recall: 5 | Complete: 1

[q04] Sản phẩm kỹ thuật số có được hoàn tiền không?
  Answer: Sản phẩm thuộc danh mục hàng kỹ thuật số (license key, subscription) không được hoàn tiền [1]....
  Faithful: 5 | Relevant: 5 | Recall: 5 | Complete: 5

[q05] Tài khoản bị khóa sau bao nhiêu lần đăng nhập sai?
  Answer: Tài khoản bị khóa sau 5 lần đăng nhập sai liên tiếp. Để mở khóa, liên hệ IT Helpdesk hoặc tự reset q...
  Faithful: 5 | Relevant: 5 | Recall: 5 | Complete: 5

[q06] Escalation trong sự cố P1 diễn ra như thế nào?
  Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống....
  Faithful: 5 | Relevant: 1 | Recall: 5 | Complete: 1

[q07] Approval Matrix để cấp quyền hệ thống là tài liệu nào?
  Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống....
  Faithful: 5 | Relevant: 1 | Recall: 5 | Complete: 1

[q08] Nhân viên được làm remote tối đa mấy ngày mỗi tuần?
  Answer: Nhân viên sau probation period có thể làm remote tối đa 2 ngày/tuần [1]....
  Faithful: 5 | Relevant: 5 | Recall: 5 | Complete: 4

[q09] ERR-403-AUTH là lỗi gì và cách xử lý?
  Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống....
  Faithful: 1 | Relevant: 1 | Recall: None | Complete: 3

[q10] Nếu cần hoàn tiền khẩn cấp cho khách hàng VIP, quy trình có khác không?
  Answer: Tôi không tìm thấy thông tin này trong tài liệu hệ thống....
  Faithful: 1 | Relevant: 1 | Recall: 5 | Complete: 2

Average faithfulness: 4.20

Average relevance: 3.00

Average context_recall: 5.00

Average completeness: 3.20

Scorecard lưu tại: D:\Vin\Day08\Vinno\results\scorecard_baseline.md


Việc cần làm Sprint 4:
  1. Hoàn thành Sprint 2 + 3 trước
  2. Chấm điểm thủ công hoặc implement LLM-as-Judge trong score_* functions
  3. Chạy run_scorecard(BASELINE_CONFIG)
  4. Chạy run_scorecard(VARIANT_CONFIG)
  5. Gọi compare_ab() để thấy delta
  6. Cập nhật docs/tuning-log.md với kết quả và nhận xét