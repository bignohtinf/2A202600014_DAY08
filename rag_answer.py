"""
rag_answer.py — Sprint 2 + Sprint 3: Retrieval & Grounded Answer
================================================================
Sprint 2 (60 phút): Baseline RAG
  - Dense retrieval từ ChromaDB
  - Grounded answer function với prompt ép citation
  - Trả lời được ít nhất 3 câu hỏi mẫu, output có source

Sprint 3 (60 phút): Tuning tối thiểu
  - Thêm hybrid retrieval (dense + sparse/BM25)
  - Hoặc thêm rerank (cross-encoder)
  - Hoặc thử query transformation (expansion, decomposition, HyDE)
  - Tạo bảng so sánh baseline vs variant

Definition of Done Sprint 2:
  ✓ rag_answer("SLA ticket P1?") trả về câu trả lời có citation
  ✓ rag_answer("Câu hỏi không có trong docs") trả về "Không đủ dữ liệu"

Definition of Done Sprint 3:
  ✓ Có ít nhất 1 variant (hybrid / rerank / query transform) chạy được
  ✓ Giải thích được tại sao chọn biến đó để tune
"""

import os
from typing import List, Dict, Any, Optional, Tuple
from dotenv import load_dotenv
import chromadb
import re
from index import get_embedding, CHROMA_DB_DIR
from rank_bm25 import BM25Okapi
load_dotenv()

# =============================================================================
# CẤU HÌNH
# =============================================================================

TOP_K_SEARCH = 10    # Số chunk lấy từ vector store trước rerank (search rộng)
TOP_K_SELECT = 3     # Số chunk gửi vào prompt sau rerank/select (top-3 sweet spot)

LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")


# =============================================================================
# RETRIEVAL — DENSE (Vector Search)
# =============================================================================

def retrieve_dense(query: str, top_k: int = TOP_K_SEARCH) -> List[Dict[str, Any]]:
    # Kết nối tới collection đã tạo ở Sprint 1
    client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
    collection = client.get_collection("rag_lab")

    # Embed câu hỏi của người dùng
    query_embedding = get_embedding(query)
    
    # Truy vấn ChromaDB
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    
    chunks = []
    if results["ids"]:
        for i in range(len(results["ids"][0])):
            # ChromaDB trả về distances (càng nhỏ càng gần). 
            # Quy đổi sang score: 1 - distance (giả định cosine distance)
            score = 1 - results["distances"][0][i]
            chunks.append({
                "text": results["documents"][0][i],
                "metadata": results["metadatas"][0][i],
                "score": score
            })
    return chunks


# =============================================================================
# RETRIEVAL — SPARSE / BM25 (Keyword Search)
# Dùng cho Sprint 3 Variant hoặc kết hợp Hybrid
# =============================================================================


def retrieve_sparse(query: str, top_k: int = TOP_K_SEARCH) -> List[Dict[str, Any]]:
    client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
    collection = client.get_collection("rag_lab")
    
    # Lấy toàn bộ chunks để build BM25 index (vì tập dữ liệu nhỏ)
    all_docs = collection.get(include=["documents", "metadatas"])
    corpus = all_docs["documents"]
    metadatas = all_docs["metadatas"]
    
    # Tokenize đơn giản (lower case & split)
    tokenized_corpus = [doc.lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized_corpus)
    
    tokenized_query = query.lower().split()
    # Lấy top_k kết quả
    top_chunks_text = bm25.get_top_n(tokenized_query, corpus, n=top_k)
    
    # Re-construct structure để giống retrieve_dense
    results = []
    for text in top_chunks_text:
        idx = corpus.index(text)
        results.append({
            "text": text,
            "metadata": metadatas[idx],
            "score": 1.0 # BM25 score thô khó quy đổi, tạm để 1.0
        })
    return results

def retrieve_hybrid(query: str, top_k: int = TOP_K_SEARCH) -> List[Dict[str, Any]]:
    dense_res = retrieve_dense(query, top_k=20) # Search rộng
    sparse_res = retrieve_sparse(query, top_k=20)
    
    # Merge bằng Reciprocal Rank Fusion (RRF)
    rrf_scores = {}
    doc_map = {} # Lưu nội dung chunk
    
    def update_rrf(results, weight):
        for rank, res in enumerate(results, 1):
            doc_text = res["text"]
            if doc_text not in rrf_scores:
                rrf_scores[doc_text] = 0
                doc_map[doc_text] = res
            rrf_scores[doc_text] += weight * (1 / (60 + rank))

    update_rrf(dense_res, 0.6)
    update_rrf(sparse_res, 0.4)
    
    # Sắp xếp lại theo RRF score
    sorted_docs = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    
    final_results = []
    for text, score in sorted_docs[:top_k]:
        chunk = doc_map[text]
        chunk["score"] = score # Gán score mới là RRF score
        final_results.append(chunk)
        
    return final_results

# =============================================================================
# RERANK (Sprint 3 alternative)
# Cross-encoder để chấm lại relevance sau search rộng
# =============================================================================

def rerank(query: str, candidates: List[Dict[str, Any]], top_k: int = TOP_K_SELECT) -> List[Dict[str, Any]]:
    from sentence_transformers import CrossEncoder
    # Model cross-encoder nhẹ và hiệu quả
    model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    
    pairs = [[query, c["text"]] for c in candidates]
    scores = model.predict(pairs)
    
    # Ghép score vào candidates và sort
    for i, score in enumerate(scores):
        candidates[i]["rerank_score"] = float(score)
        
    ranked = sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
    return ranked[:top_k]


# =============================================================================
# QUERY TRANSFORMATION (Sprint 3 alternative)
# =============================================================================

import json

def transform_query(query: str, strategy: str = "expansion") -> List[str]:
    """
    Biến đổi query để tăng khả năng truy xuất đúng tài liệu.
    """
    if strategy == "none":
        return [query]

    # Định nghĩa Prompt dựa trên chiến thuật
    prompts = {
        "expansion": f"""Bạn là chuyên gia IT Helpdesk. Với câu hỏi: '{query}'
Hãy tạo ra 2-3 câu hỏi tương tự hoặc chứa các thuật ngữ đồng nghĩa, từ viết tắt, hoặc tên gọi khác trong ngành IT/CS bằng tiếng Việt.
Trả về kết quả dưới dạng JSON array strings.
Ví dụ: ["SLA xử lý ticket P1", "Thời gian giải quyết sự cố ưu tiên 1", "Cam kết dịch vụ cho lỗi nghiêm trọng"]""",

        "decomposition": f"""Chia nhỏ câu hỏi phức tạp sau thành 2-3 câu hỏi đơn giản hơn: '{query}'
Mục tiêu là để tìm kiếm bằng chứng trong các tài liệu khác nhau.
Trả về kết quả dưới dạng JSON array strings.""",

        "hyde": f"""Hãy viết một đoạn văn ngắn (2-3 câu) trả lời giả định cho câu hỏi: '{query}'
Đoạn văn này nên chứa các từ khóa kỹ thuật có khả năng xuất hiện trong tài liệu hướng dẫn chính thức.
Trả về kết quả dưới dạng JSON array strings (chỉ 1 phần tử là đoạn văn đó)."""
    }

    selected_prompt = prompts.get(strategy, prompts["expansion"])

    try:
        # Gọi LLM (sử dụng hàm call_llm bạn đã implement ở trên)
        response_text = call_llm(selected_prompt)
        
        # Làm sạch response để parse JSON (đề phòng LLM trả về markdown ```json ...)
        clean_json = re.sub(r"```json|```", "", response_text).strip()
        transformed_queries = json.loads(clean_json)
        
        if isinstance(transformed_queries, list):
            # Luôn bao gồm query gốc để đảm bảo an toàn
            if query not in transformed_queries:
                transformed_queries.append(query)
            return transformed_queries
            
    except Exception as e:
        print(f"⚠️ Query Transform Error ({strategy}): {e}")
        
    return [query]


# =============================================================================
# GENERATION — GROUNDED ANSWER FUNCTION
# =============================================================================

def build_context_block(chunks: List[Dict[str, Any]]) -> str:
    """
    Đóng gói danh sách chunks thành context block để đưa vào prompt.
    Bao gồm đầy đủ metadata: source, section, department, effective_date.
    """
    context_parts = []
    
    if not chunks:
        return "NO RELEVANT CONTEXT FOUND."

    for i, chunk in enumerate(chunks, 1):
        meta = chunk.get("metadata", {})
        source = meta.get("source", "unknown")
        section = meta.get("section", "N/A")
        score = chunk.get("score", 0)
        text = chunk.get("text", "")
        effective_date = meta.get("effective_date", "unknown")
        department = meta.get("department", "unknown")

        # Tạo header chuyên nghiệp để LLM dễ nhận diện ranh giới giữa các chunk
        header = f"--- CHUNK [{i}] ---"
        header += f"\nSource: {source}"
        header += f" | Section: {section}"
        header += f" | Department: {department}"
        header += f" | Effective Date: {effective_date}"
        
        # Chỉ hiển thị score nếu nó có giá trị hữu ích (thường dùng để debug)
        if score > 0:
            header += f" | Relevance: {score:.2f}"

        # Đóng gói text vào block
        context_parts.append(f"{header}\nContent: {text}")

    # Nối các chunk bằng 2 dấu xuống dòng để tạo khoảng cách rõ rệt
    return "\n\n".join(context_parts)

def build_grounded_prompt(query: str, context_block: str) -> str:
    """
    Xây dựng grounded prompt tối ưu để chống bịa chuyện (Hallucination) 
    và ép trích dẫn nguồn.
    """
    
    # SYSTEM INSTRUCTIONS: Thiết lập "luật chơi" nghiêm ngặt
    system_instructions = """You are a professional IT Helpdesk Assistant. 
Your task is to answer the user's question based ONLY on the provided context snippets.

STRICT RULES:
1. EVIDENCE-ONLY: Answer strictly using the information in the provided context. 
2. ABSTAIN: If the context does not contain the answer, explicitly state: "Tôi không tìm thấy thông tin này trong tài liệu hệ thống." or "Thông tin này không được đề cập." DO NOT use your internal knowledge to answer.
3. CITATION: Every factual statement must be followed by a citation in brackets, e.g., [1] or [source_file.txt].
4. ACCURACY: Do not hallucinate numbers, dates, or specific names not found in the text.
5. LANGUAGE: Always respond in the same language as the user's question (Vietnamese/English).
6. TONE: Professional, concise, and helpful."""

    # Cấu trúc hóa Prompt
    prompt = f"""{system_instructions}

---
CONTEXT SNIPPETS:
{context_block}
---

QUESTION: {query}

FINAL ANSWER:"""
    
    return prompt


def call_llm(prompt: str) -> str:
    """
    Sử dụng OpenAI API để sinh câu trả lời grounded.
    """
    from openai import OpenAI
    
    # Khởi tạo client
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    try:
        response = client.chat.completions.create(
            model=LLM_MODEL, # Thường là "gpt-4o-mini"
            messages=[
                {"role": "system", "content": "You are a helpful IT Helpdesk assistant."},
                {"role": "user", "content": prompt}
            ],
            temperature=0,    # Quan trọng: Giữ câu trả lời nhất quán để Evaluation chính xác
            max_tokens=512,
            top_p=1,
            frequency_penalty=0,
            presence_penalty=0
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Lỗi gọi OpenAI API: {str(e)}"


def rag_answer(
    query: str,
    retrieval_mode: str = "dense",
    top_k_search: int = TOP_K_SEARCH,
    top_k_select: int = TOP_K_SELECT,
    use_rerank: bool = False,
    use_query_transform: bool = False, # Bật cho Sprint 3
    verbose: bool = False,
) -> Dict[str, Any]:
    """
    Pipeline RAG hoàn chỉnh: query → transform → retrieve → (rerank) → generate.
    """
    config = {
        "retrieval_mode": retrieval_mode,
        "top_k_search": top_k_search,
        "top_k_select": top_k_select,
        "use_rerank": use_rerank,
        "use_query_transform": use_query_transform
    }

    # --- Bước 0: Query Transformation (Sprint 3) ---
    search_queries = [query]
    if use_query_transform:
        # Expansion giúp tăng recall cho các câu hỏi dùng thuật ngữ không khớp docs
        search_queries = transform_query(query, strategy="expansion")
        if verbose:
            print(f"[RAG] Transformed Queries: {search_queries}")

    # --- Bước 1: Retrieve ---
    all_candidates = []
    for q in search_queries:
        if retrieval_mode == "dense":
            candidates = retrieve_dense(q, top_k=top_k_search)
        elif retrieval_mode == "sparse":
            candidates = retrieve_sparse(q, top_k=top_k_search)
        elif retrieval_mode == "hybrid":
            candidates = retrieve_hybrid(q, top_k=top_k_search)
        else:
            raise ValueError(f"retrieval_mode không hợp lệ: {retrieval_mode}")
        all_candidates.extend(candidates)

    # --- Bước 1.5: Deduplicate (Nếu dùng Query Transform) ---
    # Loại bỏ các chunk trùng lặp dựa trên nội dung text
    unique_candidates = []
    seen_texts = set()
    for c in all_candidates:
        if c["text"] not in seen_texts:
            unique_candidates.append(c)
            seen_texts.add(c["text"])
    
    candidates = unique_candidates

    if verbose:
        print(f"\n[RAG] Query: {query}")
        print(f"[RAG] Retrieved {len(candidates)} unique candidates")

    # --- Bước 2: Rerank hoặc Select ---
    if use_rerank:
        # Rerank giúp đẩy các chunk thực sự liên quan lên đầu sau khi search rộng
        candidates = rerank(query, candidates, top_k=top_k_select)
    else:
        # Nếu không rerank, chỉ lấy top_k dựa trên score của bước retrieve
        candidates = sorted(candidates, key=lambda x: x.get("score", 0), reverse=True)[:top_k_select]

    # --- Bước 3: Build context và prompt ---
    context_block = build_context_block(candidates)
    prompt = build_grounded_prompt(query, context_block)

    # --- Bước 4: Generate ---
    # LLM sẽ sinh câu trả lời dựa trên context đã được lọc kỹ
    answer = call_llm(prompt)

    # --- Bước 5: Extract sources ---
    # Lấy danh sách các file đã được trích dẫn để người dùng đối chiếu
    sources = list({
        c["metadata"].get("source", "unknown")
        for c in candidates
    })

    return {
        "query": query,
        "answer": answer,
        "sources": sources,
        "chunks_used": candidates,
        "config": config,
    }


# =============================================================================
# SPRINT 3: SO SÁNH BASELINE VS VARIANT
# =============================================================================

def compare_retrieval_strategies(query: str) -> None:
    """
    So sánh các chiến lược Retrieval để phục vụ báo cáo Sprint 3.
    """
    print(f"\n{'='*80}")
    print(f" EXPERIMENT: Comparing Retrieval Strategies")
    print(f"Query: {query}")
    print(f"{'='*80}")

    # Danh sách các cấu hình muốn so sánh
    # Bạn có thể thêm các tổ hợp như use_rerank=True để test
    test_configs = [
        {"mode": "dense", "rerank": False, "desc": "Baseline (Dense Only)"},
        {"mode": "sparse", "rerank": False, "desc": "Keyword Only (BM25)"},
        {"mode": "hybrid", "rerank": False, "desc": "Hybrid (Dense + BM25)"},
        {"mode": "hybrid", "rerank": True, "desc": "Advanced (Hybrid + Rerank)"},
    ]

    for cfg in test_configs:
        print(f"\nSTRATEGY: {cfg['desc']}")
        print(f"{'-'*40}")
        try:
            # Gọi pipeline RAG với cấu hình tương ứng
            result = rag_answer(
                query, 
                retrieval_mode=cfg["mode"], 
                use_rerank=cfg["rerank"],
                verbose=False
            )
            
            # In các source được tìm thấy và điểm số của chunk đầu tiên
            if result["chunks_used"]:
                top_chunk = result["chunks_used"][0]
                score_type = "Rerank Score" if cfg["rerank"] else "Retrieval Score"
                print(f"Top Source: {top_chunk['metadata'].get('source')} | Section: {top_chunk['metadata'].get('section')}")
                print(f"{score_type}: {top_chunk.get('score', top_chunk.get('rerank_score', 0)):.4f}")
            
            print(f"🤖 Answer: {result['answer']}")
            print(f"Cited Sources: {result['sources']}")

        except NotImplementedError:
            print(f"Strategy '{cfg['mode']}' chưa được implement hoàn thiện.")
        except Exception as e:
            print(f"Lỗi khi thực hiện strategy: {e}")
    
    print(f"\n{'='*80}\n")


# =============================================================================
# MAIN — Demo và Test
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print(" SPRINT 2 + 3: RAG ANSWER PIPELINE")
    print("=" * 60)

    # Các câu hỏi kiểm thử đại diện cho các tình huống khác nhau
    test_queries = [
        "SLA xử lý ticket P1 là bao lâu?",              # Kiểm tra Fact
        "Ai phải phê duyệt để cấp quyền Level 3?",      # Kiểm tra Multi-section retrieval
        "Khách hàng hoàn tiền sau 45 ngày được không?", # Kiểm tra Logic/Exception
        "ERR-403-AUTH là lỗi gì?",                      # Kiểm tra Abstain (Không có trong docs)
    ]

    # --- SPRINT 2: TEST BASELINE ---
    print("\n--- SPRINT 2: BASELINE (Dense Only) ---")
    for query in test_queries[:2]:
        print(f"\nQuery: {query}")
        try:
            result = rag_answer(query, retrieval_mode="dense", verbose=False)
            print(f" Answer: {result['answer']}")
            print(f" Sources: {result['sources']}")
        except Exception as e:
            print(f" Lỗi: {e}")

    # --- SPRINT 3: TUNING & COMPARISON ---
    print("\n" + "="*60)
    print(" SPRINT 3: TUNING COMPARISON (Hybrid + Rerank)")
    print("="*60)

    # Chạy hàm so sánh để có số liệu cho tuning-log.md
    # Câu hỏi này thường gây khó cho Dense nhưng Hybrid sẽ xử lý tốt
    compare_retrieval_strategies("Quy trình cấp quyền Level 3 và phê duyệt?")
    
    # Kiểm tra tính ABSTAIN với câu hỏi lỗi giả định
    print("\n--- Testing Abstain Policy ---")
    result_abstain = rag_answer("Mức phạt vi phạm SLA là bao nhiêu?", retrieval_mode="hybrid")
    print(f"Query: Mức phạt vi phạm SLA là bao nhiêu?")
    print(f" Answer: {result_abstain['answer']}") 
    # Hy vọng answer: "Tôi không tìm thấy thông tin này..."

    print("\n" + "="*60)
    print(" PIPELINE READY FOR GRADING QUESTIONS")
    print("="*60)
    print(" Nhắc nhở cho Tech Lead (Thông):")
    print("  1. Đảm bảo file .env đã có API_KEY.")
    print("  2. Lúc 17:00, chạy script grading để tạo logs/grading_run.json.")
    print("  3. Check kỹ xem sources có bị trống không trước khi nộp.")