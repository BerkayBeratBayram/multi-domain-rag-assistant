from pathlib import Path
from langchain_ollama import OllamaLLM

PROMPT = Path("app/prompts/rewrite.txt").read_text(encoding="utf-8")

_llm = OllamaLLM(model="llama3.2", temperature=0)


def rewrite_query(message: str) -> str:
    raw = _llm.invoke(PROMPT.format(message=message.strip()))
    q = raw.strip().replace("\n", " ")
    # güvenlik: çok uzarsa kısalt
    return q[:250]
