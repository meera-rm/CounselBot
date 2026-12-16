# Access Control (superseded)

This file is superseded. The access model, the sweep table, and the reasoning now live in `Phase1_Identity_and_Access.md` under "Access rule" and "Access rule data structures". The code is in `backend/app/access_control.py`.


**Deliberately left out of Phase 1**
- Organizations, registration, logout, and refresh tokens (not in the brief).
- Redis rate limiting (Phase 5, if we use it).
- CORS (Phase 6, when the Next.js frontend needs it).
- TrustedHost middleware (only matters once the app is deployed).
- Custom exception classes. The routes use `HTTPException`.
