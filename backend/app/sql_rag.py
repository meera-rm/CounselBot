"""Phase 4: SQL RAG over a matter-scoped in-memory copy of the SQLite database.

Each request gets a fresh copy holding only the rows the user may see. The LLM sees that
copy's schema only. Its SQL must be one SELECT that touches in-scope tables, and it runs
under an authorizer that allows reads and nothing else.

The table scope is inferred from allowed_matters: ["*"] (general_counsel) gets both tables,
any explicit list (corporate_counsel) gets contracts_register only. The route must still
send only SQL-eligible roles here.
"""

import logging
import os
import re
import sqlite3
from pathlib import Path

import sqlglot
from dotenv import load_dotenv
from openai import OpenAI
from sqlglot import exp
from sqlglot.errors import ParseError

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).resolve().parents[2] / "veridian_legal_dataset" / "veridian_legal.db"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODEL = "openai/gpt-oss-20b"
ROLE_RESTRICTED = "role_restricted"

GENERAL_TABLES = ["contracts_register", "litigation_cases"]
CORPORATE_TABLES = ["contracts_register"]
ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}

GEN_INSTRUCTIONS = (
    "You write one SQLite SELECT statement that answers the question using only the schema given. "
    "Reply with the SQL only, no explanation. Money columns are in INR lakh (1 crore = 100 lakh). "
    "A matter is identified by the matter_id column, never by contract_id or case_id. "
    "If the question needs a table or column that is not in the schema, reply with exactly OUT_OF_SCOPE."
)
ANSWER_INSTRUCTIONS = (
    "Answer the question using only the SQL result given. Money values are in INR lakh (₹ lakh). "
    "Convert to crore (1 crore = 100 lakh) only when the user asks for crore. "
    "If the result is empty, say no matching records were found."
)


class UnsafeSQL(Exception):
    pass


class OutOfScope(Exception):
    pass


def scope_for(allowed_matters: list[str]) -> list[str]:
    """Tables visible to this user: all tables for ["*"], contracts only for an explicit list."""
    return GENERAL_TABLES if "*" in allowed_matters else CORPORATE_TABLES


def clean_sql(raw: str) -> str:
    """Strip markdown fences and any preamble, leaving only the SQL statement."""
    raw = re.sub(r"```(?:sql)?", "", raw).strip("`").strip()
    if "SQLQuery:" in raw:
        raw = raw.split("SQLQuery:")[-1].strip()
    return raw


def build_scoped_db(allowed_matters: list[str]) -> sqlite3.Connection:
    """Fresh in-memory copy holding only the rows this user may see."""
    all_matters = "*" in allowed_matters
    matters = ["NONE", *sorted(set(allowed_matters))]
    where = "" if all_matters else f" WHERE matter_id IN ({', '.join('?' for _ in matters)})"
    params = [] if all_matters else matters

    source = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    scoped = sqlite3.connect(":memory:")
    try:
        for table in scope_for(allowed_matters):
            (ddl,) = source.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
            ).fetchone()
            scoped.execute(ddl)
            cols = [row[1] for row in source.execute(f"PRAGMA table_info({table})")]
            rows = source.execute(f"SELECT {', '.join(cols)} FROM {table}{where}", params).fetchall()
            scoped.executemany(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})",
                rows,
            )
        scoped.commit()
    finally:
        source.close()
    return scoped


def validate_select(sql: str, scope: set[str]) -> str:
    """Accept exactly one SELECT that touches only tables in scope."""
    try:
        parsed = sqlglot.parse(sql, read="sqlite")
    except ParseError as e:
        raise UnsafeSQL("could not parse the query") from e
    if len(parsed) != 1 or not isinstance(parsed[0], exp.Select):
        raise UnsafeSQL("only a single SELECT is allowed")
    select = parsed[0]
    cte_names = {cte.alias for cte in select.find_all(exp.CTE)}
    tables = {t.name for t in select.find_all(exp.Table)} - cte_names
    if not tables <= scope:
        raise OutOfScope(sorted(tables - scope))
    return select.sql(dialect="sqlite")


def _authorizer(action, arg1, arg2, dbname, source):
    return sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


def ask(instructions: str, text: str) -> str:
    client = OpenAI(api_key=os.getenv("GROQ_API_KEY"), base_url=GROQ_BASE_URL)
    return client.responses.create(model=MODEL, instructions=instructions, input=text).output_text


def sql_rag_chain(question: str, allowed_matters: list[str]) -> str:
    """Answer a question from the user's scoped data. Returns text, or 'role_restricted'."""
    conn = build_scoped_db(allowed_matters)
    try:
        schema = "\n".join(sql for (sql,) in conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table'"
        ))
        raw = ask(GEN_INSTRUCTIONS, f"Schema:\n{schema}\n\nQuestion: {question}").strip()
        if raw == "OUT_OF_SCOPE":
            return ROLE_RESTRICTED
        sql = validate_select(clean_sql(raw), set(scope_for(allowed_matters)))

        conn.set_authorizer(_authorizer)
        try:
            cursor = conn.execute(sql)
            columns = [d[0] for d in cursor.description]
            rows = cursor.fetchmany(200)
        except sqlite3.Error as e:
            logger.info("sql failed reason=%s", e)
            return "I could not answer that from the data available to you."

        result = {"columns": columns, "rows": rows}
        return ask(ANSWER_INSTRUCTIONS, f"Question: {question}\nSQL: {sql}\nResult: {result}")
    except OutOfScope:
        return ROLE_RESTRICTED
    except UnsafeSQL as e:
        logger.info("sql rejected reason=%s", e)
        return "I could not answer that safely from the data available to you."
    finally:
        conn.close()
