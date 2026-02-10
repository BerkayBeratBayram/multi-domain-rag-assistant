import re
from app.profile_store import UserProfile


def extract_profile_updates(message: str, profile: UserProfile) -> None:
    text = message.lower()

    # ---- Health conditions (simple keywords) ----
    if "diabetes" in text or "diabetic" in text:
        if "diabetes" not in profile.conditions:
            profile.conditions.append("diabetes")

    if "hypertension" in text or "high blood pressure" in text:
        if "hypertension" not in profile.conditions:
            profile.conditions.append("hypertension")

    # ---- Country / jurisdiction ----
    if re.search(r"\bi live in turkey\b|\bin turkey\b|\bi am in turkey\b", text):
        profile.country = "Turkey"

    # ---- Law role ----
    if "tenant" in text or "i rent" in text or "renter" in text:
        profile.role = "tenant"
    if "landlord" in text or "property owner" in text:
        profile.role = "landlord"
