"""Reproducible Phase 0 dataset audit.

Reads manifest.json, users_seed.json and veridian_legal.db (read-only) and
prints the counts recorded in docs/Dataset_Exploration.md. Re-run it after
any dataset change to see whether the numbers have drifted.

Usage (from the backend folder):
    uv run python scripts/audit_dataset.py
"""

import json
import sqlite3
from collections import Counter
from pathlib import Path

DATASET = Path(__file__).resolve().parents[2] / "veridian_legal_dataset"
MANIFEST = DATASET / "manifest.json"
USERS = DATASET / "users_seed.json"
DB = DATASET / "veridian_legal.db"

TABLES = ["contracts_register", "litigation_cases"]

# Collections each role may read (from the brief). Used for DB tables,
# which have no per-row access_roles.
ROLE_COLLECTIONS = {
    "general_counsel": {"general", "contracts", "litigation", "compliance", "ip"},
    "corporate_counsel": {"contracts", "ip", "general"},
    "litigation_counsel": {"litigation", "ip", "general"},
    "compliance_officer": {"compliance", "general"},
    "paralegal": {"contracts", "general"},
}


def audit_manifest() -> None:
    manifest = json.loads(MANIFEST.read_text())
    docs = manifest if isinstance(manifest, list) else manifest["documents"]
    print(f"\n== Manifest: {len(docs)} documents")
    print("  per collection:", dict(Counter(d["collection"] for d in docs)))
    tagged = [d for d in docs if d["matter_id"] != "NONE"]
    print(f"  matter_id NONE: {len(docs) - len(tagged)}")
    for d in tagged:
        print(f"  {d['matter_id']}  {d['collection']:<12} {d['source_document']}  roles={d['access_roles']}")


def audit_users() -> list[dict]:
    users = json.loads(USERS.read_text())
    print(f"\n== Users: {len(users)}")
    for u in users:
        print(f"  {u['username']:<16} {u['role']:<20} matters={u['matters']}")
    return users


def audit_db(users: list[dict]) -> None:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for table in TABLES:
        total = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        counts = con.execute(
            f"SELECT matter_id, COUNT(*) FROM {table} GROUP BY matter_id ORDER BY matter_id"
        ).fetchall()
        print(f"\n== {table}: {total} rows")
        print("  matter_id counts:", dict(counts))

    print("\n== Visible contracts per user (role gate AND matter rule)")
    rows = con.execute("SELECT matter_id FROM contracts_register").fetchall()
    for u in users:
        matters = u["matters"]
        if "contracts" not in ROLE_COLLECTIONS[u["role"]]:
            visible = 0
        else:
            visible = sum(1 for (m,) in rows if m == "NONE" or "*" in matters or m in matters)
        print(f"  {u['username']:<16} {u['role']:<20} {visible}")
    con.close()


if __name__ == "__main__":
    audit_manifest()
    users = audit_users()
    audit_db(users)
