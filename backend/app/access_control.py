import json
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path

COLLECTION_ROLES = {
    "general": {"general_counsel", "corporate_counsel", "litigation_counsel",
                "compliance_officer", "paralegal"},
    "contracts": {"corporate_counsel", "paralegal", "general_counsel"},
    "litigation": {"litigation_counsel", "general_counsel"},
    "compliance": {"compliance_officer", "general_counsel"},
    "ip": {"corporate_counsel", "litigation_counsel", "general_counsel"},
}


@dataclass(frozen=True)
class User:
    username: str
    role: str
    matters: frozenset[str]


def load_users(path: str | Path) -> dict[str, User]:
    with open(path) as f:
        return {u["username"]: User(u["username"], u["role"], frozenset(u["matters"]))
                for u in json.load(f)}


def is_visible(user: User, collection: str, access_roles: Collection[str], matter_id: str) -> bool:
    # Path 1: Matter assignment grants access (overrides collection-level role restrictions)
    # BUT role must still be in the chunk's access_roles (AND, not OR)
    if matter_id != "NONE" and (matter_id in user.matters or "*" in user.matters) and user.role in access_roles:
        return True

    # Path 2: Collection + role check for general (matter_id == "NONE") chunks only
    if matter_id == "NONE":
        import logging
        log = logging.getLogger(__name__)
        in_coll = user.role in COLLECTION_ROLES.get(collection, set())
        in_access = user.role in access_roles
        result = in_coll and in_access
        if not result:
            log.info(f"{user.username} blocked: {collection}/{matter_id} (in_coll={in_coll}, in_access={in_access})")
        return result

    return False