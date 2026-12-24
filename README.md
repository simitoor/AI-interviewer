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
