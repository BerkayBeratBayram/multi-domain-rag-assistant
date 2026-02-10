from langchain_ollama import OllamaLLM
from pathlib import Path

ROUTER_PROMPT = Path("app/prompts/router.txt").read_text(encoding="utf-8")
llm_router = OllamaLLM(model="llama3.2", temperature=0)

def route_domain(message: str, history: str = "None") -> str:
    prompt = ROUTER_PROMPT.format(message=message.strip(), history=history)
    raw = llm_router.invoke(prompt)
    label = raw.strip().lower()

    # Robust normalization (handles accidental extra text)
    if "health" in label:
        return "health"
    if "law" in label:
        return "law"
    if "other" in label:
        return "other"
    return "other"
