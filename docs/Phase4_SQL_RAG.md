# Phase 4: SQL RAG

## Goal

Answer questions about the structured data (contracts and litigation cases) with SQL, using only the rows the user may see. The LLM never touches the raw database.

## Pipeline

```
question + allowed_matters
  → build_scoped_db(allowed_matters)        fresh in-memory SQLite copy, filled with a parameterised query; tables chosen by scope_for()
  → schema of the scoped copy sent to the LLM  (gpt-oss-20b via Groq)
  → LLM writes one SELECT, or replies OUT_OF_SCOPE
  → clean_sql()                                strips fences and preamble
  → validate_select()                          one SELECT (sqlglot), tables inside scope
  → authorizer                                 reads only (SELECT, READ, FUNCTION)
  → execute on the scoped copy, first 200 rows
  → LLM phrases the answer from the result
```

## Decisions

- **Scoped copy, not views on the raw file.** Each request builds an in-memory SQLite copy holding only the rows the user may see. The source file is opened read-only, and the copy is never shared between requests. The brief allows views or a pre-filtered CTE; a copy is the simpler of the two options it names.
- **Matter filter.** Rows are kept when `matter_id` is `NONE` or in `allowed_matters`. A user with `*` gets every row.
- **Role limits.** Only `general_counsel` and `corporate_counsel` may use SQL RAG. `general_counsel` sees both tables. `corporate_counsel` sees `contracts_register` only. The route returns `role_restricted` for any other role before SQL runs.
- **Two-argument signature.** The function is `sql_rag_chain(question, allowed_matters)`, matching the brief. The table scope is inferred from `allowed_matters`: `["*"]` (general_counsel) gets both tables, and any explicit list gets `contracts_register` only. The route must still send only SQL-eligible roles here, which it does.
- **Out-of-scope questions.** The prompt tells the model to reply `OUT_OF_SCOPE` when the schema lacks the data. A reply of `OUT_OF_SCOPE` returns `role_restricted`. Any query that names a table outside the scope is also blocked and returns `role_restricted`.
- **Validation without a second parser for the statement text.** `sqlglot` parses the query and confirms exactly one `SELECT`. The SQLite authorizer then allows only reads on the copy. The source connection is opened read-only.
- **Money in lakh.** The prompt tells the model the values are in INR lakh. It converts to crore (1 crore = 100 lakh) only when the user asks for crore.
- **LLM provider: Groq, `openai/gpt-oss-20b`.** The OpenAI account had no credit (HTTP 429), so the model was switched. The client uses `https://api.groq.com/openai/v1` with `GROQ_API_KEY` from `backend/.env`. The model is called through the Responses API.

## Prompt fix found during testing

The first live run produced two wrong queries:

| Question | Problem | Fix |
|---|---|---|
| Total contract value for MTR-017 | The model filtered `contract_id = 'MTR-017'`, which matches no rows | The prompt now says a matter is identified by `matter_id`, never by `contract_id` or `case_id` |
| Litigation claims for `corporate_counsel` | The model guessed `status = 'Litigation'` on the contracts table, which passed validation | The prompt now asks for `OUT_OF_SCOPE` when the schema lacks the data, and that reply returns `role_restricted` |

## Code

- `backend/app/sql_rag.py`: `scope_for`, `build_scoped_db`, `validate_select`, `clean_sql`, `sql_rag_chain`.
- `backend/tests/test_sql_rag.py`: 12 tests. None of them call the LLM.

## Verification

### Unit tests (no LLM)

```bash
cd CounselBot_assignment
uv run pytest backend/tests/test_sql_rag.py -v
```

Result: 12 passed.

| Test | Result |
|---|---|
| Scoped copy row counts: general (65 contracts, 47 litigation), `adv.rao` MTR-017 (62), `adv.nair` MTR-031 (59), NONE only (58) | Pass |
| Scoped copy excludes other matters | Pass |
| Accepts a single `SELECT` | Pass |
| Rejects `DELETE`, `UPDATE`, and `SELECT 1; DROP TABLE` | Pass |
| Rejects a table outside scope | Pass |
| Authorizer blocks writes on the copy | Pass |
| `clean_sql` strips fences and preamble | Pass |

The role check moved to the route, so the old test for an unlisted role was removed. Its coverage is in `test_chat.py`.

### Live LLM checks

```bash
cd backend
uv run python -c "
from app.sql_rag import sql_rag_chain
print(sql_rag_chain('How many contracts are there by risk tier?', ['*']))
print('---')
print(sql_rag_chain('What is the total contract value for MTR-017?', ['MTR-017']))
print('---')
print(sql_rag_chain('What is the total claim amount in litigation cases?', ['MTR-031']))
"
```

| Question | Expected (from the database) | Result |
|---|---|---|
| Contracts by risk tier, `general_counsel` | High 30, Medium 20, Low 15 | Matches |
| Total contract value for MTR-017, `corporate_counsel` | 3,930 lakh across 4 contracts | ₹3,930 lakh |
| Litigation claims, `corporate_counsel` (`['MTR-031']`) | `role_restricted` | `role_restricted` |

### Database reference values

- `contracts_register` by risk tier: High 30, Medium 20, Low 15 (65 total).
- MTR-017 contract value: 3,930 lakh across 4 contracts.
- MTR-031 litigation claim: 14,200 lakh across 1 case. (Not used in the live run, since `corporate_counsel` cannot query litigation.)

## Known issues

- **dotenv warnings.** `backend/.env` has two lines (18 and 19) with spaces in their names. python-dotenv skips them. They don't affect the Groq key.
- **`.env` holds unrelated keys.** It also contains keys for other projects. Move them out of this project's `.env`.
- **Union queries are rejected.** Only a single `SELECT` is accepted, so `UNION` queries fail validation.

## Next: Phase 5

Wire `sql_rag_chain` and `search` into the `/chat` route. The route gets the role and matters from the token, never from the request body.
