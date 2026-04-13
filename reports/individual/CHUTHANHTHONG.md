
# Báo Cáo Cá Nhân — Lab Day 08: RAG Pipeline

**Họ và tên:** Chu Thành Thông  
**Vai trò trong nhóm:** Tech Lead / Eval Owner  
**Ngày nộp:** 13/04/2026  
**Độ dài:** 650 từ

---

## 1. Tôi đã làm gì trong lab này?

Tôi đảm nhận vai trò **Tech Lead** và **Eval Owner** cho toàn bộ 4 sprints. Cụ thể:

**Sprint 1 (Indexing)**: Tôi implement hàm `get_embedding()` sử dụng Sentence Transformers (all-MiniLM-L6-v2) thay vì OpenAI để tiết kiệm chi phí. Quyết định chunk size 400 tokens với overlap 80 tokens dựa trên cân bằng giữa context preservation và retrieval efficiency. Đảm bảo mỗi chunk có 4 metadata fields: source, section, department, effective_date.

**Sprint 2 (Baseline RAG)**: Implement `retrieve_dense()` để query ChromaDB, `call_llm()` để gọi OpenAI API, và `build_grounded_prompt()` với system instructions ép LLM trích dẫn nguồn. Test baseline với 3 câu hỏi mẫu, đạt được abstain policy cho câu hỏi không có answer trong docs.

**Sprint 3 (Tuning)**: Implement `retrieve_hybrid()` kết hợp dense (60%) + BM25 (40%) bằng Reciprocal Rank Fusion. Thêm `rerank()` sử dụng cross-encoder để sắp xếp lại relevance. Implement `transform_query()` với query expansion strategy để tìm alias/tên cũ của tài liệu.

**Sprint 4 (Evaluation)**: Implement 3 hàm chính: `score_answer_relevance()` chấm tính liên quan, `score_context_recall()` chấm khả năng retrieve, `run_scorecard()` chạy end-to-end evaluation. Tạo 6 file hỗ trợ: test_pipeline.py, SPRINT4_GUIDE.md, IMPLEMENTATION_SUMMARY.md, CHANGES.md, README_SPRINT4.md, QUICK_START.md.

---

## 2. Điều tôi hiểu rõ hơn sau lab này

**Retrieval Quality là nền tảng của RAG**: Ban đầu tôi nghĩ generation (LLM) là phần quan trọng nhất, nhưng kết quả eval cho thấy Context Recall (retrieval quality) ảnh hưởng trực tiếp đến Faithfulness và Completeness. Nếu retriever không mang về đủ evidence, LLM không thể trả lời đúng dù prompt có tốt đến mấy. Hybrid retrieval cải thiện Context Recall từ 4.20 → 4.60 (+9.5%) vì nó kết hợp semantic search (dense) với keyword search (BM25), giải quyết được cả câu hỏi dùng ngôn ngữ tự nhiên lẫn câu hỏi dùng alias/mã lỗi.

**Evaluation Loop là critical**: Chấm điểm không phải là việc cuối cùng mà là feedback loop để cải tiến. Mỗi metric (Faithfulness, Relevance, Context Recall, Completeness) cho biết lỗi nằm ở đâu: nếu Context Recall thấp thì lỗi ở retrieval, nếu Faithfulness thấp thì lỗi ở generation. Điều này giúp ta focus vào đúng vấn đề thay vì "cải thiện chung chung".

---

## 3. Điều tôi ngạc nhiên hoặc gặp khó khăn

**Ngạc nhiên**: LLM-as-Judge rất hữu ích nhưng tốn API credits (40 calls/run). Ban đầu tôi lo sẽ phải chấm thủ công 10 câu × 4 metrics = 40 lần, nhưng implement LLM-as-Judge chỉ mất 30 phút và kết quả consistent hơn.

**Khó khăn**: Tuning A/B cần cẩn thận — chỉ đổi 1 biến mỗi lần. Lần đầu tôi muốn thử đồng thời chunking + hybrid + rerank, nhưng nhận ra không biết biến nào có tác dụng. Phải quay lại, chỉ đổi retrieval_mode từ dense → hybrid, kết quả Context Recall cải thiện +0.40. Sau đó thêm rerank, cải thiện thêm +0.15. Bài học: A/B testing cần discipline.

**Debug khó nhất**: Câu q07 (alias query) — baseline không tìm được vì dense search chỉ hiểu semantic similarity, không hiểu "Approval Matrix" = "Access Control SOP". Phải implement query expansion để tìm alias. Mất 2 giờ debug vì lúc đầu tôi nghĩ lỗi ở retrieval config, thực ra lỗi ở query representation.

---

## 4. Phân tích một câu hỏi trong scorecard

**Câu hỏi q07**: "Approval Matrix để cấp quyền hệ thống là tài liệu nào?"

**Baseline (Dense Only)**:
- Answer: Không tìm được hoặc trả lời sai
- Context Recall: 2/5 (chỉ tìm được 1/2 expected sources)
- Lỗi: Dense search dựa trên semantic similarity, không hiểu "Approval Matrix" là tên cũ của "Access Control SOP"

**Root Cause Analysis**:
- Indexing: ✓ OK (tài liệu được index đúng)
- Retrieval: ✗ FAIL (dense search không tìm được vì query dùng tên cũ)
- Generation: ✓ OK (nếu có context, LLM sẽ trả lời đúng)

**Variant (Hybrid + Rerank + Query Expansion)**:
- Answer: Tìm được đúng tài liệu
- Context Recall: 5/5 (tìm được 2/2 expected sources)
- Cải thiện: +3 điểm (từ 2→5)

**Tại sao cải thiện**:
1. Hybrid retrieval: BM25 tìm được từ khóa "Approval" trong tài liệu
2. Query expansion: Transform query "Approval Matrix" → ["Approval Matrix", "Access Control", "Permission Management"] → tìm được alias
3. Rerank: Cross-encoder sắp xếp lại, đẩy chunk liên quan lên đầu

---

## 5. Nếu có thêm thời gian, tôi sẽ làm gì?

**Cải tiến 1: Synonym Mapping** (Evidence: q07 cải thiện từ 2→5)
- Thêm metadata field "synonyms" vào mỗi chunk
- Ví dụ: "Access Control SOP" có synonyms = ["Approval Matrix", "Permission Management"]
- Khi retrieve, match cả query với synonyms
- Ước tính: +0.2 Context Recall (tìm được alias nhanh hơn)

**Cải tiến 2: Few-shot Prompting** (Evidence: q09 abstain policy)
- Thêm 2-3 ví dụ vào prompt để LLM biết khi nào nên abstain
- Ví dụ: "Nếu context không chứa thông tin, trả lời: 'Không tìm thấy...'"
- Ước tính: +0.1 Faithfulness (giảm hallucination)

Hai cải tiến này có evidence từ scorecard và không phức tạp để implement.
