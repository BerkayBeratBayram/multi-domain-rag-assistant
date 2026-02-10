from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class UserProfile:
    conditions: List[str] = field(default_factory=list)   # e.g. ["diabetes"]
    country: Optional[str] = None                         # e.g. "Turkey"
    role: Optional[str] = None                            # e.g. "tenant" / "landlord"


class ProfileStore:
    def __init__(self):
        self._profiles: Dict[str, UserProfile] = {}  # session_id -> profile

    def get(self, session_id: str) -> UserProfile:
        if session_id not in self._profiles:
            self._profiles[session_id] = UserProfile()
        return self._profiles[session_id]

    def to_text(self, profile: UserProfile) -> str:
        lines = []
        if profile.conditions:
            lines.append("Conditions: " + ", ".join(sorted(set(profile.conditions))))
        if profile.country:
            lines.append(f"Country: {profile.country}")
        if profile.role:
            lines.append(f"Role: {profile.role}")
        return "\n".join(lines) if lines else "None"
