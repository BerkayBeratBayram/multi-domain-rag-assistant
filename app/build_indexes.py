from pathlib import Path

from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma

DATA_HEALTH = Path("data/health")
DATA_LAW = Path("data/law")

DB_HEALTH_DIR = "chroma_health"
DB_LAW_DIR = "chroma_law"

def load_txt_dir(folder: Path, domain: str):
    docs = []
    for p in folder.glob("*.txt"):
        loaded = TextLoader(str(p), encoding="utf-8").load()
        for d in loaded:
            d.metadata["domain"] = domain
            d.metadata["source_file"] = p.name
        docs.extend(loaded)
    return docs

def build_index(docs, persist_dir: str):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=400,
        chunk_overlap=80,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)

    emb = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

    # Fresh build: clear old directory to avoid duplicates
    Path(persist_dir).mkdir(parents=True, exist_ok=True)

    db = Chroma.from_documents(
        documents=chunks,
        embedding=emb,
        persist_directory=persist_dir,
        collection_name="docs",
    )
    print(f"Built index at: {persist_dir} | chunks: {len(chunks)}")

def main():
    health_docs = load_txt_dir(DATA_HEALTH, "health")
    law_docs = load_txt_dir(DATA_LAW, "law")

    if not health_docs:
        raise RuntimeError("No health .txt files found in data/health")
    if not law_docs:
        raise RuntimeError("No law .txt files found in data/law")

    build_index(health_docs, DB_HEALTH_DIR)
    build_index(law_docs, DB_LAW_DIR)

if __name__ == "__main__":
    main()
