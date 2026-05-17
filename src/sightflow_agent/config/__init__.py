import json
import os
from pathlib import Path
from typing import Optional

CONFIG_DIR = Path(__file__).parent
CONTACTS_FILE = CONFIG_DIR / "contacts.json"
ROLES_FILE = CONFIG_DIR / "roles.json"


def load_contacts() -> dict:
    if not CONTACTS_FILE.exists():
        return {}
    with open(CONTACTS_FILE) as f:
        return json.load(f).get("contacts", {})


def load_roles() -> dict:
    if not ROLES_FILE.exists():
        return {}
    with open(ROLES_FILE) as f:
        return json.load(f).get("roles", {})


__all__ = ["load_contacts", "load_roles", "CONTACTS_FILE", "ROLES_FILE"]