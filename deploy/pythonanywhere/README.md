# Phase 2 backend on PythonAnywhere Free

PythonAnywhere's free account has persistent file storage, a 512 MiB disk quota, and one web worker. The web app expires after a month unless renewed. This is suitable for the made-up class demo, not production traffic. Its experimental ASGI website support can run this FastAPI backend with Uvicorn.

1. Sign up for a free account and select a system image with Python 3.12. Create a Bash console and clone the GitHub repository into `~/quickbasket-copilot`.
2. Put the Gemini key and the other values from `.env.example` into an ignored `.env` in that directory. Keep `QDRANT_URL` empty. Use `DB_PATH=db/quickbasket.db` and `QDRANT_PATH=qdrant_data` so both files persist in account storage. Never commit `.env`.
3. In the Bash console, run `sh deploy/pythonanywhere/setup.sh`. This installs locked dependencies and builds the help index. Check the disk quota afterward.
4. Generate the PythonAnywhere API token in the Account tab. Create the ASGI site with the `pa website create` command from [PythonAnywhere's ASGI guide](https://help.pythonanywhere.com/pages/ASGICommandLine/). Use `/home/<username>/quickbasket-copilot/.venv/bin/uvicorn --app-dir /home/<username>/quickbasket-copilot deploy.pythonanywhere.app:app --uds ${DOMAIN_SOCKET}` as the command, substituting the username. The ASGI entry point sets the working directory before creating the app.
5. Verify `https://<username>.pythonanywhere.com/api/health`, then set `QUICKBASKET_BACKEND_URL` to that URL in Vercel and deploy the existing Next.js project. Test login, chat, tickets and restart persistence on the public link.

Free account outbound traffic is allowlisted; Gemini uses `*.googleapis.com`, which PythonAnywhere currently lists. Sessions and rate-limit windows are in memory and reset on restart. Back up `db/` and `qdrant_data/` regularly.
