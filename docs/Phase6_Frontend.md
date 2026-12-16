# Phase 6: Next.js Frontend

## Status

Built, not yet run end to end in the browser. The matter-wall checks for the Falcon question were run through the API, and the frontend will be checked next.

## What it does

- **Login page** (`/login`): one button for each of the eight demo accounts. adv.rao and adv.nair are both listed, since they show the matter wall. Clicking a button signs in as that user.
- **Chat page** (`/`): a question box, with each answer shown as a card containing the answer text, a label for the retrieval type (Hybrid RAG or SQL RAG), the access status, and the sources (document and section) when there are any.
- **Header**: the user's username, role, collections and matters, read from `/me`, and a sign-out button.
- **Restricted answers** are shown in a red-bordered card, so a blocked question is visually distinct.

The blocked and neutral messages come from the backend unchanged. The frontend displays them as received. See the Phase 5 doc for the wording.

## Token handling

The token is kept in memory (React state, via `lib/session.ts`), not in `localStorage`. Consequences:

- A full page reload signs the user out, and they return to `/login`.
- Client-side navigation keeps the token.
- Page scripts can't read the token from browser storage, which limits the damage from a script injection.

Storing the token in an `HttpOnly` cookie was considered and deferred. If it is adopted later, the backend sets the cookie on login, `get_current_user` reads it, and the frontend sends requests with credentials.

## Files

- `frontend/package.json`: Next.js 15, React 19, TypeScript.
- `frontend/tsconfig.json`: strict TypeScript, `@/` path alias.
- `frontend/lib/session.ts`: in-memory token store.
- `frontend/lib/api.ts`: `login`, `me`, `chat`, the API base URL (`NEXT_PUBLIC_API_URL`, default `http://localhost:8000`), and the response types.
- `frontend/app/layout.tsx`, `frontend/app/globals.css`: layout and plain CSS.
- `frontend/app/login/page.tsx`: the demo account list.
- `frontend/app/page.tsx`: the chat page.
- `frontend/.gitignore`: excludes `node_modules`, `.next` and `next-env.d.ts`.

Styling is plain CSS. Tailwind and shadcn/ui were considered and deferred, since the spec weights the frontend at 5%.

## Backend changes this phase needed

- `backend/app/main.py`: CORS for `http://localhost:3000`.
- `backend/app/routes/chat.py`: the blocked and neutral messages, and source filtering (see Phase 5).

## Commands

Install and run the frontend (from `frontend/`):

```bash
npm install
npm run dev
```

The app runs at `http://localhost:3000`. The backend must be running on port 8000 (see the Phase 5 doc).

Build check (from `frontend/`):

```bash
npm run build
```

Run the backend tests that cover the API calls the frontend makes (from the project root):

```bash
uv run pytest backend/tests/test_chat.py backend/tests/test_auth_routes.py backend/tests/test_ready.py -v
```

## Manual checks

Record each browser result before moving on.

| Check | Expected |
|---|---|
| Login as each of the eight demo accounts | Lands on the chat page with that user's role, collections and matters in the header |
| `para.sneha` asks about litigation | Blocked message naming the paralegal and the contracts and general collections |
| `adv.nair` asks the Falcon question | Neutral message, status `no_accessible_results`, no sources |
| `adv.rao` asks the Falcon question | The six terms, with only "1. Transaction Overview" cited |
| A numeric question as `general_counsel` | SQL RAG label, answer from the database |
| Reload the page | Returns to `/login` (token is in memory only) |

## Open items

- Run `npm install` and `npm run dev`, and fix any TypeScript errors on the first build.
- Complete the manual checks above.
- Decide whether to move the token to an `HttpOnly` cookie.
- README with the adversarial examples and screenshots (required by the spec).
- Styling: deferred until the required items are done.
