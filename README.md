# AI Interviewer

## Run locally

1. Copy `backend\.env.example` to `backend\.env`.
2. Set `GROQ_API_KEY` in `backend\.env` for resume analysis and text interview responses. The default Groq model is `openai/gpt-oss-20b`; override it with `GROQ_MODEL` if needed.
3. Install backend packages with `py -m pip install -r backend\requirements.txt`.
4. Install frontend packages with `cd frontend; npm.cmd install`.
5. Run `.\start.ps1` from PowerShell.

The app runs at `http://localhost:5173`, with the FastAPI service at `http://localhost:8001`.
Text interviews ask up to eight questions, then automatically generate feedback. Video interview questions and answers come from the Beyond Presence agent.

## Enable the Beyond Presence video avatar

1. Create a Managed Agent in [Beyond Presence Studio](https://bey.studio/agents).
2. Create an API key in [Beyond Presence Studio settings](https://bey.studio/settings/api-keys).
3. Set `BEY_API_KEY` in `backend\.env`. Optionally set `BEY_AGENT_ID` to verify and select one specific agent; otherwise the app lists agents available to the API key.
4. Select **Video interview**, choose an agent if prompted, and start. The API key remains on the backend; the app embeds the selected Beyond Presence call player.

When a video interview ends, the backend looks up the new Beyond Presence conversation, imports its transcript, and includes it in the Groq feedback. End the call in the embedded player before ending the interview; if the transcript is still processing, use **Retry transcript sync** on the results screen.

## Deploy to Streamlit Community Cloud

The repository includes `streamlit_app.py`, a Streamlit UI that reuses the FastAPI interview logic. In Streamlit Community Cloud, deploy this repository and set the app's **Main file path** to `streamlit_app.py`. Do not select `backend/main.py`; it is an API module, not a Streamlit app.

In the app's **Settings → Secrets**, add:

```toml
GROQ_API_KEY = "your-groq-api-key"
BEY_API_KEY = "your-beyond-presence-api-key"
BEY_AGENT_ID = "your-agent-id"
```

`BEY_AGENT_ID` is optional. Streamlit Community Cloud's local SQLite storage is not durable across all app restarts, so this deployment is best for demos and practice sessions rather than permanent interview records.

## Deploy the React UI with Docker

To keep the original React interface, use a Docker-capable host (for example, Render or Railway) and deploy the repository's `Dockerfile`. It builds the React frontend and serves it from FastAPI alongside the API. Configure `/api/health` as the health check and set `GROQ_API_KEY` and `BEY_API_KEY` in the hosting provider; add `BEY_AGENT_ID` optionally. Attach persistent storage and set `DATABASE_PATH` to its path if interview data must survive service replacements.
