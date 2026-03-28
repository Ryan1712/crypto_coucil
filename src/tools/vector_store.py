# src/tools/vector_store.py
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from src.core.config import settings

_embeddings = OpenAIEmbeddings(
    model=settings.EMBEDDING_MODEL,
    api_key=settings.OPENAI_API_KEY,
)

_db_strategies: Chroma | None = None
_db_risk: Chroma | None = None


def _load_docs(path: str) -> list[Document]:
    docs = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        print(f"  [vector_store] File not found: {path}")
        return []

    blocks = [b.strip() for b in content.split("\n\n") if b.strip()]
    current_meta: dict = {}
    current_lines: list = []

    for block in blocks:
        lines = block.split("\n")
        if lines[0].startswith("[") and lines[0].endswith("]"):
            if current_lines and current_meta:
                docs.append(Document(
                    page_content="\n".join(current_lines),
                    metadata=current_meta,
                ))
            current_meta = {"title": lines[0][1:-1]}
            current_lines = [lines[0]]
            for line in lines[1:]:
                if ":" in line:
                    key, val = line.split(":", 1)
                    current_meta[key.strip()] = val.strip()
                current_lines.append(line)
        else:
            current_lines.extend(lines)

    if current_lines and current_meta:
        docs.append(Document(
            page_content="\n".join(current_lines),
            metadata=current_meta,
        ))

    return docs


def get_db_strategies() -> Chroma:
    global _db_strategies
    if _db_strategies is not None:
        return _db_strategies
    docs = _load_docs("data/strategies.txt")
    _db_strategies = Chroma.from_documents(
        documents=docs, embedding=_embeddings,
        persist_directory=settings.CHROMA_PATH,
        collection_name="strategies",
    )
    print(f"  [vector_store] Indexed {len(docs)} strategy docs.")
    return _db_strategies


def get_db_risk() -> Chroma:
    global _db_risk
    if _db_risk is not None:
        return _db_risk
    docs = _load_docs("data/risk_rules.txt")
    _db_risk = Chroma.from_documents(
        documents=docs, embedding=_embeddings,
        persist_directory=settings.CHROMA_PATH,
        collection_name="risk_rules",
    )
    print(f"  [vector_store] Indexed {len(docs)} risk rule docs.")
    return _db_risk


def _search(db: Chroma, query: str, k: int) -> list[dict]:
    try:
        results = db.similarity_search_with_score(query, k=k)
        return [
            {
                "title": doc.metadata.get("title", ""),
                "content": doc.page_content,
                "applicable_when": doc.metadata.get("applicable_when", ""),
                "risk_level": doc.metadata.get("risk_level", ""),
                "similarity_score": round(1 - float(score), 3),
            }
            for doc, score in results
        ]
    except Exception as e:
        print(f"  [vector_store] Search failed: {e}")
        return []


def search_strategies(query: str, k: int = 2) -> list[dict]:
    return _search(get_db_strategies(), query, k)


def search_risk_rules(query: str, k: int = 2) -> list[dict]:
    return _search(get_db_risk(), query, k)