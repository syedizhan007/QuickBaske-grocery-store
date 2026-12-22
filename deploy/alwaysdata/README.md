# Phase 2 backend on alwaysdata Free

The backend uses one persistent local SQLite database and one local Qdrant folder. Use an alwaysdata **User program** site and Python 3.12. Its command is `sh deploy/alwaysdata/start.sh`; set the site's working directory to the repository root. The app listens on alwaysdata's `$IP` and `$PORT`.

1. Clone the repository into the account's home directory. Select Python 3.12 in Environment > Python.
2. Set `GOOGLE_API_KEY`, `MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `REQUESTS_PER_MINUTE`, `STORE_TODAY`, `QDRANT_COLLECTION`, `MIN_SCORE`, and `MAX_MESSAGES_PER_10_MIN` as private site environment variables. Keep `QDRANT_URL` empty to use the local index. Never commit keys.
3. Run `sh deploy/alwaysdata/setup.sh` from the repository root in an SSH console. It installs locked Python dependencies and builds the help index. It needs the Gemini key in the shell environment for the indexing command.
4. Create the User program site and set its command above. Test `https://<account>.alwaysdata.net/api/health` before changing the frontend.
5. In Vercel, set `QUICKBASKET_BACKEND_URL=https://<account>.alwaysdata.net` for the Next.js project and deploy. The browser uses same-origin `/api/*` routes.

The free plan is for a class demo and has a small CPU/RAM quota. Keep a backup of `db/` and `qdrant_data/`. Sessions and the rate-limit windows are in process memory and reset on backend restart.
