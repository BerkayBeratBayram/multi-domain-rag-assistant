from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List

@dataclass
class Turn:
    user: str
    assistant: str

class MemoryStore:
    """
    In-memory chat history.
    - Separate history per (session_id, domain)
    - Keeps last `max_turns` turns
    """
    def __init__(self, max_turns: int = 6):
        self.max_turns = max_turns
        self._store: Dict[str, Dict[str, List[Turn]]] = {}  # session_id -> domain -> turns

    def get_history_text(self, session_id: str, domain: str) -> str:
        turns = self._store.get(session_id, {}).get(domain, [])
        if not turns:
            return "None"
        lines = []
        for t in turns[-self.max_turns:]:
            lines.append(f"User: {t.user}")
            lines.append(f"Assistant: {t.assistant}")
        return "\n".join(lines)

    def get_all_history_text(self, session_id: str) -> str:
        """Return combined recent history across all domains for routing."""
        domains = self._store.get(session_id, {})
        all_turns: list[tuple[str, Turn]] = []
        for domain, turns in domains.items():
            for t in turns[-3:]:
                all_turns.append((domain, t))
        if not all_turns:
            return "None"
        lines = []
        for domain, t in all_turns[-6:]:
            lines.append(f"[{domain}] User: {t.user}")
            lines.append(f"[{domain}] Assistant: {t.assistant[:120]}")
        return "\n".join(lines)

    def get_last_domain(self, session_id: str) -> str | None:
        """Return the domain of the most recent turn, or None."""
        domains = self._store.get(session_id, {})
        if not domains:
            return None
        # find the domain with the most recent activity
        latest: tuple[str, Turn] | None = None
        for domain, turns in domains.items():
            if turns:
                candidate = (domain, turns[-1])
                if latest is None:
                    latest = candidate
                # since we only have one list, just pick the last domain that has turns
                latest = candidate
        return latest[0] if latest else None

    def add_turn(self, session_id: str, domain: str, user_msg: str, assistant_msg: str) -> None:
        self._store.setdefault(session_id, {}).setdefault(domain, [])
        self._store[session_id][domain].append(Turn(user=user_msg, assistant=assistant_msg))
        # trim
        if len(self._store[session_id][domain]) > self.max_turns:
            self._store[session_id][domain] = self._store[session_id][domain][-self.max_turns:]
