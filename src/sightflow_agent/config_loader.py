import os
import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.sightflow_agent.config import load_contacts, load_roles
from src.sightflow_agent.storage.history_store import normalize_text, ocr_fingerprint


def merge_config(contact_name: str) -> Optional[dict]:
    contacts = load_contacts()
    roles = load_roles()

    contact = contacts.get(contact_name)
    if not contact or not contact.get("enabled"):
        return None

    role_name = contact.get("role")
    role = roles.get(role_name, {})
    if not role:
        return None

    return {
        "name": role.get("name", contact_name),
        "system_prompt": contact.get("system_prompt") or role.get("system_prompt", ""),
        "temperature": contact.get("temperature") or role.get("temperature", 0.7),
        "min_delay": contact.get("min_delay", role.get("min_delay", 1.0)),
        "max_delay": contact.get("max_delay") or role.get("max_delay", 5.0),
    }


def should_skip(contact_name: str, ocr_text: str, store) -> bool:
    current_hash = ocr_fingerprint(ocr_text)
    last_hash = store.get_ocr_hash(contact_name)
    if current_hash == last_hash:
        return True
    store.save_ocr_hash(contact_name, current_hash)
    return False