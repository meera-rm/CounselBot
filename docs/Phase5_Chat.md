# Phase 5: The /chat Endpoint and Backend Routes

## What this phase does

`POST /chat` is the single entry point for questions. It decides how to answer, enforces access, and returns the answer with its sources. This phase also covers the other backend routes: login, `/me`, `/collections/{role}`, `/health` and `/ready`.

The caller's role and matters come only from the verified JWT. The request body accepts only `question`. Any other field, including `role` or `matters`, returns HTTP 422.

## Request and response

Request body (`ChatRequest`, `extra="forbid"`):

- `question`: string

Response body (`ChatResponse`):

- `answer`: string
- `sources`: list of `{source_document, section_title, collection}`
- `retrieval_type`: `hybrid_rag` or `sql_rag`
- `role`: the caller's role from the token
- `access_status`: `ok`, `role_restricted`, or `no_accessible_results`

## Routing

The route checks the question in this order:

1. **Numeric question and role in `SQL_ROLES`** (`general_counsel`, `corporate_counsel`): the question goes to `sql_rag_chain(question, allowed_matters)`. If the chain returns `ROLE_RESTRICTED`, the response is `role_restricted` with `retrieval_type = sql_rag`.
2. **Numeric question, any other role**: `role_restricted` with `retrieval_type = sql_rag`. No SQL runs.
3. **Question names a collection the role cannot read** (for example, "litigation" for a paralegal): `role_restricted` with `retrieval_type = hybrid_rag`. No retrieval runs.
4. **Otherwise**: `search(user, question)` runs the hybrid retrieval from Phase 3.
   - `no_accessible_results`: the neutral message, with no sources.
   - `answered`: the top chunks go to the LLM with the document instructions. See "Source citations" below.

Numeric terms: "how many", "total", "sum", "count", "average", "lakh", "crore".

Collection terms: "contract", "litigation", "compliance", "patent", "intellectual property".

## Messages

Each message has one exact wording. The frontend shows whatever the backend returns.

| Case | Message |
|---|---|
| Blocked by collection | As a paralegal, you don't have access to litigation documents. I can only answer questions from the contracts and general collections. |
| Numeric question, role without SQL | As a paralegal, you don't have access to database figures. I can only answer questions from the contracts and general collections. |
| SQL returns role restricted (for example, a corporate counsel asking about litigation figures) | As a corporate counsel, you don't have access to the database records this question needs. I can only answer questions from the contracts collection. |
| Nothing relevant to show (search empty, all chunks below the cut-off, or the model replies with the neutral sentence) | I couldn't find anything relevant in the documents you are authorised to access. |

The blocked messages name the role, the blocked collection, and the collections the role can read. They never name a matter.

The neutral message is the same for a matter wall and for a topic that doesn't exist, so the response doesn't reveal that a restricted matter exists.

## Source citations

The document prompt asks the model to end its reply with a line starting `Sections used:`. The route removes that line from the answer, so the user never sees it.

The sources are the retrieved sections whose text shares at least three meaningful words with the answer (`MIN_SHARED_WORDS`). Common words such as "terms", "section" and "policy" are ignored (`STOPWORDS`). The `Sections used:` line is not used to choose sources, because the model's list varied between runs.

If the model replies with the neutral sentence, the route returns `no_accessible_results` with no sources, whatever chunks the model was shown.

The model sometimes writes the line in bold, as `**Sections used:**`. `split_answer` strips `*`, `_` and spaces from the answer text, so the bold markup doesn't leak into the answer.

Earlier versions cited only the sections the model listed. That was inconsistent: the same question could return different sources on different runs, and a section the model left out could drop a correct citation. Before the word-overlap rule, the sources listed every chunk that reached the prompt, including unrelated ones. For the Falcon question as `adv.rao`, the Contract Review Playbook and the Vendor MSA template were cited even though they don't support the answer.

## Security rules this phase enforces

- Role and matters are never read from the request body.
- A matter the caller cannot see gets the same response as "no results". The response never names the matter.
- Restricted chunks never reach the application. The filters from Phase 3 apply inside the search itself.
- The LLM receives only the chunks the caller can see, or the SQL copy built for the caller (Phase 4).

## Other routes

- `POST /login`: checks the username and password, returns a JWT that carries `sub`, `role`, `matters`, `exp` and `jti`. HS256, signed with `JWT_SECRET`.
- `POST /logout`: revokes the token's `jti` in Redis until the token would expire.
- `GET /me`: returns `username`, `role`, `matters` and `collections`. Requires a valid token.
- `GET /collections/{role}`: returns the collections for `{role}`. Returns 403 unless `{role}` is the caller's own role, so a user can only see their own role's collections.
- `GET /health`: liveness only. Returns `{"status": "ok"}` whenever the API process is running.
- `GET /ready`: readiness. Pings Redis and checks that the Qdrant collection `counselbot_documents` exists. Returns 200 when both are OK, or 503 naming the service that failed.

## CORS

`main.py` allows requests from `http://localhost:3000` (the Next.js dev server) with the `Authorization` and `Content-Type` headers, and the `GET` and `POST` methods.

## Token transport

The token is returned in the `/login` response body and sent as a `Bearer` header. Storing it in an `HttpOnly` cookie was considered and deferred. The frontend keeps the token in memory only (see the Phase 6 doc).

## Files

- `backend/app/routes/chat.py`: the route, routing helpers, messages, and source filtering.
- `backend/app/routes/users.py`: `/me` and `/collections/{role}`.
- `backend/app/routes/auth.py`: `/login` and `/logout`.
- `backend/app/schemas.py`: `ChatRequest`, `ChatResponse`, `Source`.
- `backend/app/main.py`: health and readiness routes, CORS, router wiring.
- `backend/tests/test_chat.py`: 10 tests.
- `backend/tests/test_ready.py`: 5 tests.

## Testing approach

The LLM, SQL and retrieval calls are mocked in `test_chat.py`, so these tests make no API calls and cost nothing.

The revocation check in `get_current_user` calls Redis. The chat tests check routing and validation, not logout, so an autouse fixture (`no_redis`) replaces `is_revoked` with a function that returns `False`. The logout test in `test_auth_routes.py` still uses the real Redis.

The readiness tests stub Redis and Qdrant, so they run without either service running.

## Test results

| File | Tests | Result |
|---|---|---|
| `test_chat.py` | 10 | Passed |
| `test_ready.py` | 5 | Passed |
| `test_sql_rag.py` | 12 | Passed |
| `test_retrieval.py` | 34 | Passed |
| `test_auth_routes.py` | 11 | Passed |
| `test_access_controls.py` | 11 | Passed |

Live checks:
- `/ready` returned 200 with Redis and Qdrant running, and 503 with `"redis":"down"` after Redis was stopped.
- `/health` returned 200 throughout.
- Falcon terms as `adv.rao`: the six terms, with only the memo's "1. Transaction Overview" cited.
- Falcon terms as `adv.nair`: the neutral message, with no sources.

## Problems met and how they were fixed

- **Tests failed with `Timeout reading from localhost:6379`.** A Redis server was not responding. Fix: start Redis for the auth tests, and stub the revocation check for the chat tests.
- **`/ready` kept returning 200 with the Docker Redis container stopped.** A Homebrew Redis was listening on port 6379. Fix: `brew services stop redis`, then the check returned 503 as expected.
- **The Falcon question returned the model's own refusal, with unrelated sources, as an answer.** The relevance floor was first set at -5.0, which dropped the chunk that answers the question. Fix: the floor is now -10.0 (Phase 3), the model's neutral reply maps to `no_accessible_results`, and sources are limited to the sections the model names.
- **Two chat tests failed after the signature change.** Their mocks still took three arguments. Fix: the mocks take two.
- **The Falcon answer for `adv.rao` had no citation.** The model wrote `**Sections used:**` in bold, so the first title came out as `** 1. Transaction Overview` and matched nothing. Fix: `split_answer` strips markdown characters from the answer and the titles. The debug logging used to find this was removed.

## Commands used

Check and restart Redis (on the Mac):

```
redis-cli ping
docker ps -a | grep redis
docker restart redis
docker stop redis
docker start redis
brew services stop redis
```

Run the backend tests (from the project root):

```
uv run pytest backend/tests/test_chat.py -v
uv run pytest backend/tests/test_ready.py -v
uv run pytest backend/tests/test_auth_routes.py backend/tests/test_access_controls.py backend/tests/test_retrieval.py backend/tests/test_sql_rag.py backend/tests/test_chat.py -q
```

Start the API (from `backend/`):

```
uv run uvicorn app.main:app --reload --port 8000
```

Check the endpoints:

```
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

## Open items

- Live `/chat` check with a real token, once the Groq key and rate limit allow.
- Token storage: move to an `HttpOnly` cookie later, if required (see the Phase 6 doc).
