from fastapi import FastAPI
from pydantic import BaseModel
import uuid

from app.router import route_domain
from app.chains.health import answer_health
from app.chains.law import answer_law
from app.memory_store import MemoryStore
from app.profile_store import ProfileStore
from app.profile_extract import extract_profile_updates

app = FastAPI(title="Multi-Domain Assistant")
memory = MemoryStore(max_turns=6)
profiles = ProfileStore()

class AskRequest(BaseModel):
    message: str
    session_id: str | None = None

@app.post("/ask")
def ask(req: AskRequest):
    session_id = req.session_id or "default"

    # Profile: her istekte güncelle (domain ne olursa olsun)
    p = profiles.get(session_id)
    extract_profile_updates(req.message, p)
    profile_text = profiles.to_text(p)

    router_history = memory.get_all_history_text(session_id)
    domain = route_domain(req.message, history=router_history)

    # Fallback: if router says 'other' but there's recent session history,
    # treat it as a follow-up to the last active domain.
    if domain == "other":
        last = memory.get_last_domain(session_id)
        if last:
            domain = last

    if domain == "health":
        history = memory.get_history_text(session_id, "health")
        result = answer_health(req.message, history=history, profile=profile_text, k=3)
        memory.add_turn(session_id, "health", req.message, result["answer"])
        return result

    if domain == "law":
        history = memory.get_history_text(session_id, "law")
        result = answer_law(req.message, history=history, profile=profile_text, k=3)
        memory.add_turn(session_id, "law", req.message, result["answer"])
        return result

    return {
        "domain": "other",
        "answer": "The message could not be classified as health or law. Please clarify your question.",
        "risk_level": "low",
        "next_steps": [],
        "sources": []
    }
