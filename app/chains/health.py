from pathlib import Path
import re
from langchain_ollama import OllamaLLM
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from app.chains.rewrite import rewrite_query

PROMPT_TEXT = Path("app/prompts/health_rag.txt").read_text(encoding="utf-8")
llm = OllamaLLM(model="llama3.2", temperature=0)

emb = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
db = Chroma(
    persist_directory="chroma_health",
    embedding_function=emb,
    collection_name="docs",
)

def answer_health(message: str, history: str, profile: str = "None", k: int = 3) -> dict:
    retrieval_query = rewrite_query(message)
    # Fallback: rewrite çöp ürettiyse orijinal mesajı kullan
    if not retrieval_query or len(retrieval_query) < 8:
        retrieval_query = message
    results = db.similarity_search_with_score(retrieval_query, k=k)
    THRESHOLD = 1.5
    docs = [doc for doc, score in results if score <= THRESHOLD]
    if docs:
        sources_blob = " ".join(d.page_content.lower() for d in docs)
        keywords = [
            w for w in re.findall(r"[a-zA-Z]+", message.lower())
            if len(w) >= 5
        ]
        if keywords and not any(kw in sources_blob for kw in keywords):
            docs = []
    # Fallback: rewrite sonucu boş döndüyse orijinal mesajla dene
    if not docs:
        results = db.similarity_search_with_score(message, k=k)
        docs = [doc for doc, score in results if score <= THRESHOLD]
        if docs:
            sources_blob = " ".join(d.page_content.lower() for d in docs)
            keywords = [
                w for w in re.findall(r"[a-zA-Z]+", message.lower())
                if len(w) >= 5
            ]
            if keywords and not any(kw in sources_blob for kw in keywords):
                docs = []
    if not docs:
        return {
            "domain": "health",
            "answer": "I don't have enough source material to answer this question.",
            "retrieval_query": retrieval_query,
            "risk_level": "high",
            "next_steps": [],
            "sources": []
        }

    context = "\n\n".join(
        [f"SOURCE: {d.metadata.get('source_file','unknown')}\nCONTENT: {d.page_content}" for d in docs]
    )
    filled = PROMPT_TEXT.format(
        message=message.strip(),
        context=context,
        history=history,
        profile=profile,
    )
    out = llm.invoke(filled).strip()

    sources = []
    for i, d in enumerate(docs):
        preview = d.page_content[:220].replace("\n", " ")
        sources.append({
            "source": d.metadata.get("source_file", "unknown"),
            "page": d.metadata.get("page", None),
            "chunk_id": str(i + 1),
            "preview": preview,
        })

    return {
        "domain": "health",
        "answer": out,
        "retrieval_query": retrieval_query,
        "risk_level": "medium",
        "next_steps": [],
        "sources": sources,
    }
