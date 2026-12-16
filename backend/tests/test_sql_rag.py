"""Phase 4 checks that do not call the LLM."""

import json
import sqlite3

import pytest

from app import sql_rag
from app.core.config import USERS_PATH
from app.sql_rag import OutOfScope, UnsafeSQL, build_scoped_db, clean_sql, validate_select


def count(conn, table):
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


@pytest.mark.parametrize("matters, contracts, litigation", [
    (["*"], 65, 47),
    (["MTR-017"], 62, None),   # adv.rao, corporate scope
    (["MTR-031"], 59, None),   # adv.nair, corporate scope
    ([], 58, None),            # NONE only, corporate scope
])
def test_scoped_copy_holds_only_visible_rows(matters, contracts, litigation):
    conn = build_scoped_db(matters)
    assert count(conn, "contracts_register") == contracts
    if litigation is None:
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("SELECT 1 FROM litigation_cases")
    else:
        assert count(conn, "litigation_cases") == litigation


def test_scoped_copy_excludes_other_matters():
    conn = build_scoped_db(["MTR-017"])
    assert conn.execute(
        "SELECT COUNT(*) FROM contracts_register WHERE matter_id NOT IN ('NONE', 'MTR-017')"
    ).fetchone()[0] == 0


def test_accepts_single_select():
    assert validate_select("SELECT COUNT(*) FROM contracts_register", {"contracts_register"})


@pytest.mark.parametrize("sql", [
    "DELETE FROM contracts_register",
    "SELECT 1; DROP TABLE contracts_register",
    "UPDATE contracts_register SET status = 'x'",
])
def test_rejects_anything_but_one_select(sql):
    with pytest.raises(UnsafeSQL):
        validate_select(sql, {"contracts_register"})


def test_rejects_table_outside_scope():
    with pytest.raises(OutOfScope):
        validate_select("SELECT * FROM litigation_cases", {"contracts_register"})


def test_authorizer_blocks_writes_on_scoped_copy():
    conn = build_scoped_db(["MTR-017"])
    conn.set_authorizer(sql_rag._authorizer)
    with pytest.raises(sqlite3.Error):
        conn.execute("DELETE FROM contracts_register")


def test_clean_sql_strips_fences_and_preamble():
    raw = "SQLQuery: ```sql\nSELECT * FROM contracts_register\n```"
    assert clean_sql(raw) == "SELECT * FROM contracts_register"

