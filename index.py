"""
index.py — Sprint 1: Build RAG Index
====================================
Mục tiêu Sprint 1 (60 phút):
  - Đọc và preprocess tài liệu từ data/docs/
  - Chunk tài liệu theo cấu trúc tự nhiên (heading/section)
  - Gắn metadata: source, section, department, effective_date, access
  - Embed và lưu vào vector store (ChromaDB)

Definition of Done Sprint 1:
  ✓ Script chạy được và index đủ docs
  ✓ Có ít nhất 3 metadata fields hữu ích cho retrieval
  ✓ Có thể kiểm tra chunk bằng list_chunks()
"""

import os
import json
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

# =============================================================================
# CẤU HÌNH
# =============================================================================

DOCS_DIR = Path(__file__).parent / "data" / "docs"
CHROMA_DB_DIR = Path(__file__).parent / "chroma_db"

# TODO Sprint 1: Điều chỉnh chunk size và overlap theo quyết định của nhóm
# Gợi ý từ slide: chunk 300-500 tokens, overlap 50-80 tokens
CHUNK_SIZE = 400       # tokens (ước lượng bằng số ký tự / 4)
CHUNK_OVERLAP = 80     # tokens overlap giữa các chunk


# =============================================================================
# STEP 1: PREPROCESS
# Làm sạch text trước khi chunk và embed
# =============================================================================

def preprocess_document(raw_text: str, filepath: str) -> Dict[str, Any]:
    lines = raw_text.strip().split("\n")
    
    metadata = {
        "section": "General",
        "department": "unknown",
        "effective_date": "unknown",
        "access": "internal",
    }
    
    content_lines = []
    header_done = False
    
    meta_pattern = re.compile(r"^(Source|Department|Effective Date|Access):\s*(.*)$", re.IGNORECASE)
    
    for line in lines:
        stripped_line = line.strip()
        if not header_done:
            match = meta_pattern.match(stripped_line)
            if match:
                key = match.group(1).lower().replace(" ", "_")
                value = match.group(2).strip()
                metadata[key] = value
                continue
            
            if stripped_line.startswith("==="):
                header_done = True
                content_lines.append(stripped_line)
                continue
            
            if not stripped_line or stripped_line.isupper():
                continue
        else:
            content_lines.append(line)
            
    cleaned_text = "\n".join(content_lines)
    cleaned_text = re.sub(r"[^\x20-\x7Eà-ỹÀ-Ỹ\n]+", "", cleaned_text)
    cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text).strip()

    return {
        "text": cleaned_text,
        "metadata": metadata,
    }
# =============================================================================
# STEP 2: CHUNK
# Chia tài liệu thành các đoạn nhỏ theo cấu trúc tự nhiên
# =============================================================================

def chunk_document(doc: Dict[str, Any]) -> List[Dict[str, Any]]:
    text = doc["text"]
    base_metadata = doc["metadata"].copy()
    chunks = []
    
    sections = re.split(r"(==+.*?==+|#+.*?#+)", text)
    current_section = "General"
    current_section_text = ""

    for part in sections:
        if re.match(r"(==+.*?==+|#+.*?#+)", part):
            if current_section_text.strip():
                section_chunks = _split_by_size(
                    current_section_text.strip(),
                    base_metadata=base_metadata,
                    section=current_section
                )
                chunks.extend(section_chunks)
            current_section = part.strip("= #").strip()
            current_section_text = ""
        else:
            current_section_text += part
            
    if current_section_text.strip():
        section_chunks = _split_by_size(
            current_section_text.strip(),
            base_metadata=base_metadata,
            section=current_section
        )
        chunks.extend(section_chunks)
    
    return chunks

def _split_by_size(
    text: str,
    base_metadata: Dict,
    section: str,
    chunk_chars: int = CHUNK_SIZE * 4,
    overlap_chars: int = CHUNK_OVERLAP * 4,
) -> List[Dict[str, Any]]:
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk_text = ""
    
    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        
        if len(current_chunk_text) + len(para) > chunk_chars and current_chunk_text:
            chunks.append({
                "text": current_chunk_text.strip(),
                "metadata": {**base_metadata, "section": section}
            })
            current_chunk_text = current_chunk_text[-overlap_chars:] + "\n\n" + para
        else:
            if current_chunk_text:
                current_chunk_text += "\n\n" + para
            else:
                current_chunk_text = para
    if current_chunk_text:
        chunks.append({
            "text": current_chunk_text.strip(),
            "metadata": {**base_metadata, "section": section},
        })
    return chunks

# =============================================================================
# STEP 3: EMBED + STORE
# Embed các chunk và lưu vào ChromaDB
# =============================================================================
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('all-MiniLM-L6-v2')
def get_embedding(text: str) -> List[float]:
    # Lần đầu chạy sẽ hơi chậm do nó tải model (~400MB)
    return model.encode(text).tolist()


def build_index(docs_dir: Path = DOCS_DIR, db_dir: Path = CHROMA_DB_DIR) -> None:
    import chromadb
    from chromadb.config import Settings 
    
    print(f"Đang khởi tạo index từ: {docs_dir}")
    db_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(db_dir))
    collection = client.get_or_create_collection(
        name="rag_lab",
        metadata={"hnsw:space": "cosine"}
    )
    total_chunks = 0
    doc_files = list(docs_dir.glob("*.txt"))
    for filepath in doc_files:
        print(f"Processing: {filepath.name}")
        raw_text = filepath.read_text(encoding="utf-8")
        doc_data = preprocess_document(raw_text, filepath.name)
        chunks = chunk_document(doc_data)
        
        ids = []
        embeddings = []
        documents = []
        metadatas = []
        
        for i, chunk in enumerate(chunks):
            chunk_id = f"{filepath.stem}_{i}"
            embedding = get_embedding(chunk["text"])
            
            ids.append(chunk_id)
            embeddings.append(embedding)
            documents.append(chunk["text"])
            metadatas.append(chunk["metadata"])
            
        if ids:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            total_chunks += len(ids)
            print(f"Đã index {len(ids)} chunks")
    print(f"\nTổng số chunks trong hệ thống: {total_chunks}")
# =============================================================================
# STEP 4: INSPECT / KIỂM TRA
# Dùng để debug và kiểm tra chất lượng index
# =============================================================================

def list_chunks(db_dir: Path = CHROMA_DB_DIR, n: int = 5) -> None:
    try:
        import chromadb
        client = chromadb.PersistentClient(path=str(db_dir))
        # Lấy lại collection đã tạo
        collection = client.get_collection("rag_lab")
        
        # Truy vấn lấy n bản ghi đầu tiên
        results = collection.get(limit=n, include=["documents", "metadatas"])

        if not results["ids"]:
            print("Collection trống. Hãy chạy build_index() trước.")
            return

        print(f"\n=== Top {n} chunks trong index ===")
        for i in range(len(results["ids"])):
            doc = results["documents"][i]
            meta = results["metadatas"][i]
            print(f"\n[Chunk {i+1}] ID: {results['ids'][i]}")
            print(f"  Source: {meta.get('source', 'N/A')}")
            print(f"  Section: {meta.get('section', 'N/A')}")
            print(f"  Date: {meta.get('effective_date', 'N/A')}")
            print(f"  Text: {doc[:150].replace(chr(10), ' ')}...")
        print("=" * 40)

    except Exception as e:
        print(f"Lỗi khi đọc index: {e}")


def inspect_metadata_coverage(db_dir: Path = CHROMA_DB_DIR) -> None:
    """
    Phân tích metadata để đảm bảo không có chunk nào bị "mồ côi" thông tin.
    """
    try:
        import chromadb
        client = chromadb.PersistentClient(path=str(db_dir))
        collection = client.get_collection("rag_lab")
        results = collection.get(include=["metadatas"])

        total = len(results['metadatas'])
        print(f"\n=== Metadata Report (Tổng: {total} chunks) ===")

        stats = {
            "departments": {},
            "sources": {},
            "missing_date": 0
        }

        for meta in results["metadatas"]:
            # Đếm theo Department
            dept = meta.get("department", "unknown")
            stats["departments"][dept] = stats["departments"].get(dept, 0) + 1
            
            # Đếm theo Source file
            src = meta.get("source", "unknown")
            stats["sources"][src] = stats["sources"].get(src, 0) + 1
            
            # Kiểm tra ngày hiệu lực
            if meta.get("effective_date") in ("unknown", "", None):
                stats["missing_date"] += 1

        print("\nPhân bố Department:")
        for d, c in stats["departments"].items(): print(f"  - {d}: {c} chunks")
        
        print("\nPhân bố Source:")
        for s, c in stats["sources"].items(): print(f"  - {s}: {c} chunks")
        
        if stats["missing_date"] > 0:
            print(f"\nCẢNH BÁO: Có {stats['missing_date']} chunks thiếu Effective Date!")
        else:
            print("\nMọi chunks đều có Effective Date.")
        print("=" * 40)

    except Exception as e:
        print(f"Lỗi phân tích: {e}")

# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print(" SPRINT 1: BUILD RAG INDEX")
    print("=" * 60)

    # 1. Kiểm tra tài liệu đầu vào
    doc_files = list(DOCS_DIR.glob("*.txt"))
    if not doc_files:
        print(f" Lỗi: Không tìm thấy file .txt nào trong {DOCS_DIR}")
        exit()

    # 2. Thực hiện Build Index (Đọc -> Preprocess -> Chunk -> Embed -> Store)
    # Lưu ý: Hàm này sẽ gọi get_embedding() - hãy chắc chắn bạn đã implement nó!
    try:
        build_index()
    except NotImplementedError as e:
        print(f"\n DỪNG LẠI: {e}")
        exit()

    # 3. Kiểm tra kết quả sau khi build
    print("\n--- KIỂM TRA CHẤT LƯỢNG INDEX ---")
    list_chunks(n=3)
    inspect_metadata_coverage()

    print("\n Hoàn thành Sprint 1!")
    print("Giờ bạn có thể chuyển sang Sprint 2: Baseline Retrieval + Answer.")