import tiktoken
import json
import math
from functools import lru_cache
from sqlalchemy import select, text
from app.models.knowledge_chunk import KnowledgeChunk


@lru_cache(maxsize=1)
def _get_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer('all-MiniLM-L6-v2')


tokenizer = tiktoken.get_encoding("cl100k_base")


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Calculate cosine similarity between two vectors"""
    if len(vec_a) != len(vec_b):
        return 0.0
    
    dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
    magnitude_a = math.sqrt(sum(a ** 2 for a in vec_a))
    magnitude_b = math.sqrt(sum(b ** 2 for b in vec_b))
    
    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0
    
    return dot_product / (magnitude_a * magnitude_b)


def chunk_document(text_content: str, source_doc: str, chunk_size: int = 400, overlap: int = 50) -> list[dict]:
    """Split document into semantic chunks with overlap"""
    paragraphs = [p.strip() for p in text_content.split("\n\n") if p.strip()]
    if not paragraphs:
        return [{"source_doc": source_doc, "chunk_text": text_content}]

    all_sentences = []
    for para in paragraphs:
        para_sentences = [s.strip() for s in para.replace("\n", " ").split(". ") if s.strip()]
        for s in para_sentences:
            if not s.endswith("."):
                s += "."
            all_sentences.append(s)

    if not all_sentences:
        return [{"source_doc": source_doc, "chunk_text": text_content}]

    chunks = []
    current = []
    current_tokens = 0

    for sentence in all_sentences:
        st = len(tokenizer.encode(sentence))
        if current_tokens + st > chunk_size and current:
            chunks.append(" ".join(current))
            overlap_tokens_acc = 0
            overlap_sentences = []
            for s in reversed(current):
                ot = len(tokenizer.encode(s))
                if overlap_tokens_acc + ot > overlap:
                    break
                overlap_sentences.insert(0, s)
                overlap_tokens_acc += ot
            current = overlap_sentences
            current_tokens = overlap_tokens_acc
        current.append(sentence)
        current_tokens += st

    if current:
        chunks.append(" ".join(current))

    return [{"source_doc": source_doc, "chunk_text": c} for c in chunks]


async def embed_and_store(chunks: list[dict], db):
    """Embed chunks and store in database"""
    model = _get_model()
    for chunk in chunks:
        try:
            embedding = model.encode(chunk["chunk_text"]).tolist()
            kb = KnowledgeChunk(
                source_doc=chunk["source_doc"],
                chunk_text=chunk["chunk_text"],
                embedding=embedding,  # Store as JSON array
            )
            db.add(kb)
        except Exception as e:
            print(f"Error embedding chunk from {chunk['source_doc']}: {e}")
            continue
    
    try:
        await db.commit()
        print(f"Successfully stored {len(chunks)} chunks")
    except Exception as e:
        await db.rollback()
        print(f"Error committing chunks: {e}")


async def retrieve_chunks(query: str, db, top_k: int = 3) -> list[dict]:
    """Retrieve similar chunks using cosine similarity"""
    model = _get_model()
    query_vec = model.encode(query).tolist()
    
    # Get all chunks from database
    stmt = select(KnowledgeChunk)
    result = await db.execute(stmt)
    all_chunks = result.scalars().all()
    
    if not all_chunks:
        return []
    
    # Calculate similarity scores
    scored_chunks = []
    for chunk in all_chunks:
        try:
            if chunk.embedding:
                # Embedding should be stored as JSON array
                if isinstance(chunk.embedding, str):
                    chunk_vec = json.loads(chunk.embedding)
                else:
                    chunk_vec = chunk.embedding
                
                similarity = cosine_similarity(query_vec, chunk_vec)
                scored_chunks.append({
                    "source_doc": chunk.source_doc,
                    "chunk_text": chunk.chunk_text,
                    "score": similarity,
                    "id": str(chunk.id)
                })
        except Exception as e:
            print(f"Error scoring chunk {chunk.id}: {e}")
            continue
    
    # Sort by similarity and return top-k
    scored_chunks.sort(key=lambda x: x["score"], reverse=True)
    return scored_chunks[:top_k]
