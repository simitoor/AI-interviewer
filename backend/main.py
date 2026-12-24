import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

import pymupdf as fitz
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

try:
    from groq import Groq
except ImportError:
    Groq = None


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "interviews.db")))
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
BEY_API_KEY = os.getenv("BEY_API_KEY", "").strip()
BEY_AGENT_ID = os.getenv("BEY_AGENT_ID", "").strip()
MAX_QUESTIONS = 8

app = FastAPI(title="AI Interviewer", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            role TEXT NOT NULL,
            mode TEXT DEFAULT 'text',
            resume_text TEXT,
            resume_analysis TEXT,
            messages TEXT DEFAULT '[]',
            feedback TEXT,
            bey_agent_id TEXT,
            bey_known_conversation_ids TEXT,
            bey_started_at TEXT,
            bey_transcript TEXT,
            bey_sync_status TEXT,
            status TEXT DEFAULT 'setup',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    existing_columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)")}
    for column in (
        "bey_agent_id",
        "bey_known_conversation_ids",
        "bey_started_at",
        "bey_transcript",
        "bey_sync_status",
    ):
        if column not in existing_columns:
            conn.execute(f"ALTER TABLE sessions ADD COLUMN {column} TEXT")
    conn.commit()
    conn.close()


init_db()


class StartRequest(BaseModel):
    name: str
    role: str


class InterviewStartRequest(BaseModel):
    session_id: str
    mode: str = "text"
    agent_id: Optional[str] = None


class AnswerRequest(BaseModel):
    session_id: str
    answer: str


class EndRequest(BaseModel):
    session_id: str


def groq_json(prompt: str, system: str):
    if not GROQ_API_KEY or Groq is None:
        return None
    try:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            response_format={"type": "json_object"},
        )
        return json.loads(response.choices[0].message.content)
    except Exception as exc:
        print(f"Groq request failed: {exc}")
        return None


def groq_text(prompt: str, system: str):
    if not GROQ_API_KEY or Groq is None:
        return None
    try:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as exc:
        print(f"Groq request failed: {exc}")
        return None


FALLBACK_QUESTIONS = [
    "What was the most challenging part of your approach, and how did you address it?",
    "How did you decide which solution to use?",
    "What measurable result came from your work?",
    "What alternatives did you consider before choosing that approach?",
    "How did you validate that your solution worked?",
    "What would you improve if you revisited the project today?",
    "How did you collaborate with others while solving this?",
    "What did you learn from the outcome?",
    "Which technical decision had the biggest impact on the result?",
    "What constraint shaped your choices the most?",
    "How did you handle unexpected issues along the way?",
    "Which part of this experience best prepares you for the role?",
]


def normalize_question(question: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", question.casefold()).strip()


def count_interviewer_questions(messages: list[dict]) -> int:
    return sum(message["role"] == "interviewer" for message in messages)


def bey_api_get(path: str):
    if not BEY_API_KEY:
        raise HTTPException(503, "Set BEY_API_KEY in backend/.env to access Beyond Presence.")
    request = Request(
        f"https://api.bey.dev{path}",
        headers={"x-api-key": BEY_API_KEY, "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            return json.loads(response.read())
    except HTTPError as exc:
        raise HTTPException(
            502,
            f"Beyond Presence API request failed (HTTP {exc.code}); verify the API key and account access.",
        ) from exc
    except (URLError, TimeoutError) as exc:
        raise HTTPException(502, "Could not reach the Beyond Presence API.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise HTTPException(502, "Beyond Presence returned invalid JSON.") from exc


def list_bey_agents() -> list[dict]:
    if not BEY_API_KEY:
        raise HTTPException(503, "Set BEY_API_KEY in backend/.env to load your Beyond Presence agents.")

    if BEY_AGENT_ID:
        agent = bey_api_get(f"/v1/agents/{quote(BEY_AGENT_ID, safe='')}")
        if not isinstance(agent, dict) or not isinstance(agent.get("id"), str) or not isinstance(agent.get("name"), str):
            raise HTTPException(502, "Beyond Presence returned an invalid agent.")
        return [{"id": agent["id"], "name": agent["name"]}]

    agents = []
    cursor = None
    seen_cursors = set()
    while True:
        params = {"limit": 50}
        if cursor:
            params["cursor"] = cursor
        page = bey_api_get(f"/v1/agents?{urlencode(params)}")
        page_agents = page.get("data") if isinstance(page, dict) else None
        if not isinstance(page_agents, list):
            raise HTTPException(502, "Beyond Presence returned an invalid agent list.")
        agents.extend(
            {"id": agent["id"], "name": agent["name"]}
            for agent in page_agents
            if isinstance(agent, dict)
            and isinstance(agent.get("id"), str)
            and isinstance(agent.get("name"), str)
        )
        if not page.get("has_more"):
            return agents
        cursor = page.get("next_cursor")
        if not isinstance(cursor, str) or cursor in seen_cursors:
            raise HTTPException(502, "Beyond Presence returned an invalid pagination cursor.")
        seen_cursors.add(cursor)


def list_bey_conversations(agent_id: str) -> list[dict]:
    page = bey_api_get("/v1/conversations?limit=50")
    conversations = page.get("data") if isinstance(page, dict) else None
    if not isinstance(conversations, list):
        raise HTTPException(502, "Beyond Presence returned an invalid conversation list.")
    return [
        conversation
        for conversation in conversations
        if isinstance(conversation, dict) and conversation.get("agent_id") == agent_id
    ]


def fetch_bey_transcript(row) -> tuple[list[dict], str]:
    if row["mode"] != "video":
        return [], "not_applicable"
    if not row["bey_agent_id"] or not row["bey_started_at"]:
        return [], "not_tracked"

    known_ids = set(json.loads(row["bey_known_conversation_ids"] or "[]"))
    session_started_at = datetime.fromisoformat(
        row["bey_started_at"].replace("Z", "+00:00")
    ).astimezone(timezone.utc)
    candidates = []
    for conversation in list_bey_conversations(row["bey_agent_id"]):
        status = conversation.get("status") or {}
        started_at = status.get("started_at") if isinstance(status, dict) else None
        if isinstance(started_at, str):
            try:
                conversation_started_at = datetime.fromisoformat(
                    started_at.replace("Z", "+00:00")
                ).astimezone(timezone.utc)
            except ValueError:
                continue
        else:
            continue
        if (
            conversation.get("id") not in known_ids
            and conversation_started_at >= session_started_at
        ):
            candidates.append(conversation)

    if not candidates:
        return [], "not_found"
    if len(candidates) > 1:
        return [], "ambiguous"

    conversation_id = candidates[0].get("id")
    if not isinstance(conversation_id, str):
        return [], "not_found"
    raw_messages = bey_api_get(
        f"/v1/conversations/{quote(conversation_id, safe='')}/messages"
    )
    if not isinstance(raw_messages, list):
        raise HTTPException(502, "Beyond Presence returned an invalid transcript.")
    transcript = [
        {
            "role": "interviewer" if message.get("sender") == "ai" else "candidate",
            "content": message["message"],
        }
        for message in raw_messages
        if isinstance(message, dict)
        and message.get("sender") in {"ai", "user"}
        and isinstance(message.get("message"), str)
    ]
    status = candidates[0].get("status") or {}
    if not transcript:
        return transcript, "empty"
    return transcript, "synced" if status.get("type") == "completed" else "in_progress"


def generate_next_question(messages: list[dict], role: str, resume_text: str) -> str:
    prior_questions = [
        message["content"]
        for message in messages
        if message["role"] == "interviewer"
    ]
    prior_normalized = {normalize_question(question) for question in prior_questions}
    prompt = (
        f"Role: {role}.\nResume: {resume_text[:6000]}.\n"
        f"Interview so far:\n{json.dumps(messages)}\n"
        "Ask exactly one relevant follow-up question. Avoid repeating earlier questions."
    )
    system = (
        "You are a professional but encouraging interview coach. Ask one clear question "
        "at a time and use the candidate's previous answer."
    )
    question = groq_text(prompt, system)
    if question and normalize_question(question) in prior_normalized:
        question = groq_text(
            prompt + f"\nDo not repeat any of these questions: {json.dumps(prior_questions)}",
            system + " Your next question must be new and distinct from every prior question.",
        )
    if question and normalize_question(question) not in prior_normalized:
        return question
    for fallback in FALLBACK_QUESTIONS:
        if normalize_question(fallback) not in prior_normalized:
            return fallback
    return (
        f"Which additional skill or experience would you like to highlight for the {role} role?"
    )


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "groq_configured": bool(GROQ_API_KEY),
        "beyond_presence_configured": bool(BEY_API_KEY),
    }


@app.get("/")
def root():
    index_path = FRONTEND_DIST / "index.html"
    if index_path.is_file():
        return FileResponse(index_path)
    return {
        "service": "AI Interviewer API",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/video/config")
def video_config():
    if not BEY_API_KEY:
        return {"configured": False, "agents": []}
    return {"configured": True, "agents": list_bey_agents()}


def generate_feedback(
    name: str,
    role: str,
    messages: list[dict],
    video_transcript: Optional[list[dict]] = None,
) -> dict:
    prompt = (
        f"Candidate: {name}. Role: {role}.\n"
        f"Interview transcript:\n{json.dumps(messages)}\n"
        f"Beyond Presence video transcript:\n{json.dumps(video_transcript or [])}"
    )
    feedback = groq_json(
        prompt,
        "Return JSON only with keys: summary, strengths, improvements, technical_topics, "
        "suggestions. Arrays for strengths, improvements, technical_topics, suggestions.",
    )
    if feedback is None:
        feedback = {
            "summary": "You completed a useful practice interview and demonstrated engagement with the role.",
            "strengths": ["Clearly describing your experience", "Connecting answers to practical examples"],
            "improvements": ["Use more specific metrics", "Structure longer answers clearly"],
            "technical_topics": ["Core concepts for the role", "System design", "Project trade-offs"],
            "suggestions": ["Use the STAR method", "Add measurable results", "Explain technical decisions"],
        }
    return feedback


def finalize_interview(conn, row, messages: list[dict]) -> dict:
    try:
        video_transcript, sync_status = fetch_bey_transcript(row)
        feedback = generate_feedback(
            row["name"],
            row["role"],
            messages if row["mode"] != "video" else [],
            video_transcript,
        )
        conn.execute(
            """
            UPDATE sessions
            SET messages = ?, feedback = ?, bey_transcript = ?,
                bey_sync_status = ?, status = 'complete'
            WHERE id = ?
            """,
            (
                json.dumps(messages),
                json.dumps(feedback),
                json.dumps(video_transcript),
                sync_status,
                row["id"],
            ),
        )
        conn.commit()
        return {
            "feedback": feedback,
            "video_transcript": video_transcript,
            "video_sync_status": sync_status,
        }
    finally:
        conn.close()


@app.post("/api/start")
def start(payload: StartRequest):
    name = payload.name.strip()
    role = payload.role.strip()
    if not name or not role:
        raise HTTPException(400, "Name and job role are required")
    session_id = str(uuid.uuid4())
    conn = db()
    conn.execute(
        "INSERT INTO sessions (id, name, role) VALUES (?, ?, ?)",
        (session_id, name, role),
    )
    conn.commit()
    conn.close()
    return {"session_id": session_id, "name": name, "role": role}


@app.post("/api/resume/upload")
async def upload_resume(session_id: str, file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF resumes are supported")
    pdf_bytes = await file.read()
    if len(pdf_bytes) > 10 * 1024 * 1024:
        raise HTTPException(400, "Resume must be smaller than 10 MB")
    try:
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
        resume_text = "\n".join(page.get_text() for page in document)
        document.close()
    except Exception:
        raise HTTPException(400, "Unable to read this PDF")
    if len(resume_text.strip()) < 20:
        raise HTTPException(400, "No readable text found in this PDF")

    prompt = f"Analyse this resume for an interview for a software role. Resume:\n{resume_text[:12000]}"
    analysis = groq_json(
        prompt,
        "Extract JSON only. Keys: skills, experience, education, projects, summary.",
    )
    if analysis is None:
        analysis = {
            "skills": ["Python", "Communication", "Problem solving"],
            "experience": "Experience details found in the resume.",
            "education": "Education details found in the resume.",
            "projects": ["Projects listed in the resume"],
            "summary": "A candidate profile based on the uploaded resume.",
        }

    conn = db()
    updated = conn.execute(
        "UPDATE sessions SET resume_text = ?, resume_analysis = ? WHERE id = ?",
        (resume_text, json.dumps(analysis), session_id),
    )
    if updated.rowcount == 0:
        conn.close()
        raise HTTPException(404, "Session not found")
    conn.commit()
    conn.close()
    return {"session_id": session_id, "resume": analysis, "text_preview": resume_text[:500]}


@app.get("/api/resume/{session_id}")
def get_resume(session_id: str):
    conn = db()
    row = conn.execute("SELECT resume_analysis FROM sessions WHERE id = ?", (session_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(404, "Session not found")
    if not row["resume_analysis"]:
        raise HTTPException(404, "Resume not uploaded")
    return json.loads(row["resume_analysis"])


@app.post("/api/interview/start")
def start_interview(payload: InterviewStartRequest):
    if payload.mode not in {"text", "video"}:
        raise HTTPException(400, "Mode must be text or video")
    conn = db()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (payload.session_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(404, "Session not found")
    if not row["resume_text"]:
        conn.close()
        raise HTTPException(400, "Upload a resume before starting")
    conn.close()

    selected_agent_id = None
    known_conversation_ids = []
    video_started_at = None
    if payload.mode == "video":
        agents = list_bey_agents()
        selected_agent = next(
            (agent for agent in agents if agent["id"] == payload.agent_id),
            agents[0] if len(agents) == 1 and not payload.agent_id else None,
        )
        if selected_agent is None:
            raise HTTPException(400, "Select a Beyond Presence agent before starting video.")
        selected_agent_id = selected_agent["id"]
        known_conversation_ids = [
            conversation["id"]
            for conversation in list_bey_conversations(selected_agent_id)
            if isinstance(conversation.get("id"), str)
        ]
        video_started_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    conn = db()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (payload.session_id,)).fetchone()

    question = None
    if payload.mode == "text":
        analysis = json.loads(row["resume_analysis"] or "{}")
        prompt = (
            f"Candidate: {row['name']}. Role: {row['role']}.\n"
            f"Resume analysis: {json.dumps(analysis)}\n"
            f"Resume excerpt: {row['resume_text'][:6000]}"
        )
        question = groq_text(
            prompt,
            "Start a realistic practice interview. Ask exactly one focused first question "
            "based on the role and resume. Do not include preamble or multiple questions.",
        )
        if question is None:
            question = (
                f"To begin, tell me about a project from your resume that best demonstrates "
                f"the skills you would use as a {row['role']}."
            )
        messages = [{"role": "interviewer", "content": question}]
    else:
        messages = []
    conn.execute(
        """
        UPDATE sessions
        SET mode = ?, messages = ?, status = 'active', bey_agent_id = ?,
            bey_known_conversation_ids = ?, bey_started_at = ?,
            bey_transcript = NULL, bey_sync_status = NULL
        WHERE id = ?
        """,
        (
            payload.mode,
            json.dumps(messages),
            selected_agent_id,
            json.dumps(known_conversation_ids),
            video_started_at,
            payload.session_id,
        ),
    )
    conn.commit()
    conn.close()
    return {
        "session_id": payload.session_id,
        "question": question,
        "messages": messages,
        "max_questions": MAX_QUESTIONS if payload.mode == "text" else None,
        "video_avatar_url": f"https://bey.chat/{selected_agent_id}" if selected_agent_id else None,
    }


@app.post("/api/interview/answer")
def submit_answer(payload: AnswerRequest):
    answer = payload.answer.strip()
    if not answer:
        raise HTTPException(400, "Answer cannot be empty")
    conn = db()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (payload.session_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(404, "Session not found")
    if row["status"] == "complete":
        conn.close()
        raise HTTPException(400, "This interview is already complete")
    if row["mode"] == "video":
        conn.close()
        raise HTTPException(400, "Submit spoken answers through the Beyond Presence video call.")
    messages = json.loads(row["messages"] or "[]")
    messages.append({"role": "candidate", "content": answer})
    if count_interviewer_questions(messages) >= MAX_QUESTIONS:
        result = finalize_interview(conn, row, messages)
        return {
            "messages": messages,
            "finished": True,
            **result,
        }
    question = generate_next_question(messages, row["role"], row["resume_text"] or "")
    messages.append({"role": "interviewer", "content": question})
    conn.execute(
        "UPDATE sessions SET messages = ?, status = 'active' WHERE id = ?",
        (json.dumps(messages), payload.session_id),
    )
    conn.commit()
    conn.close()
    return {
        "question": question,
        "messages": messages,
        "finished": False,
        "question_count": count_interviewer_questions(messages),
    }


@app.post("/api/interview/end")
def end_interview(payload: EndRequest):
    conn = db()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (payload.session_id,)).fetchone()
    if row is None:
        conn.close()
        raise HTTPException(404, "Session not found")
    messages = json.loads(row["messages"] or "[]")
    result = finalize_interview(conn, row, messages)
    return {"session_id": payload.session_id, **result}


@app.get("/api/interview/feedback/{session_id}")
def get_feedback(session_id: str):
    conn = db()
    row = conn.execute("SELECT feedback FROM sessions WHERE id = ?", (session_id,)).fetchone()
    conn.close()
    if row is None:
        raise HTTPException(404, "Session not found")
    if not row["feedback"]:
        raise HTTPException(404, "Feedback not generated")
    return json.loads(row["feedback"])


if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
