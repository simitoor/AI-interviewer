import asyncio
import importlib.util
import io
import os
import sys
from pathlib import Path

import streamlit as st
from fastapi import HTTPException
from starlette.datastructures import UploadFile
from streamlit.errors import StreamlitSecretNotFoundError


st.set_page_config(page_title="AI Interviewer", page_icon="🎙️", layout="wide")

try:
    for secret_name in ("GROQ_API_KEY", "GROQ_MODEL", "BEY_API_KEY", "BEY_AGENT_ID"):
        if secret_name in st.secrets:
            os.environ[secret_name] = str(st.secrets[secret_name])
except StreamlitSecretNotFoundError:
    pass

def load_backend():
    module_name = "ai_interviewer_backend"
    if module_name in sys.modules:
        return sys.modules[module_name]

    backend_path = Path(__file__).resolve().parent / "backend" / "main.py"
    spec = importlib.util.spec_from_file_location(module_name, backend_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load backend module from {backend_path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


api = load_backend()


def initialize_state():
    defaults = {
        "step": "profile",
        "session_id": "",
        "name": "",
        "role": "",
        "resume": None,
        "mode": "text",
        "agent_id": "",
        "video_url": "",
        "messages": [],
        "feedback": None,
        "video_transcript": [],
        "video_sync_status": "",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def show_api_error(error: HTTPException):
    detail = error.detail if isinstance(error.detail, str) else str(error.detail)
    st.error(detail)


def render_profile():
    st.title("AI Interviewer")
    st.write("Practice an interview tailored to your resume and target role.")
    with st.form("profile_form"):
        name = st.text_input("Your name", value=st.session_state.name)
        role = st.text_input("Target job role", value=st.session_state.role)
        submitted = st.form_submit_button("Continue")

    if submitted:
        try:
            profile = api.start(api.StartRequest(name=name, role=role))
        except HTTPException as error:
            show_api_error(error)
            return
        st.session_state.session_id = profile["session_id"]
        st.session_state.name = profile["name"]
        st.session_state.role = profile["role"]
        st.session_state.step = "resume"
        st.rerun()


def render_resume():
    st.title("Upload your resume")
    st.caption(f"Preparing an interview for {st.session_state.role}")
    uploaded_file = st.file_uploader("PDF resume", type=["pdf"])
    if st.button("Analyze resume", disabled=uploaded_file is None):
        upload = UploadFile(
            filename=uploaded_file.name,
            file=io.BytesIO(uploaded_file.getvalue()),
        )
        try:
            result = asyncio.run(api.upload_resume(st.session_state.session_id, upload))
        except HTTPException as error:
            show_api_error(error)
            return
        st.session_state.resume = result["resume"]
        st.session_state.step = "setup"
        st.rerun()


def render_setup():
    st.title("Choose interview mode")
    mode = st.radio(
        "Interview type",
        options=["text", "video"],
        format_func=lambda value: "Text interview" if value == "text" else "Video interview",
        horizontal=True,
        key="mode",
    )
    agents = []
    if mode == "video":
        try:
            agents = api.list_bey_agents()
        except HTTPException as error:
            show_api_error(error)
        if agents:
            st.session_state.agent_id = st.selectbox(
                "Beyond Presence agent",
                options=[agent["id"] for agent in agents],
                format_func=lambda agent_id: next(
                    agent["name"] for agent in agents if agent["id"] == agent_id
                ),
            )
        else:
            st.info("Configure BEY_API_KEY in Streamlit Cloud secrets to use video interviews.")

    can_start = mode == "text" or bool(agents)
    if st.button("Start interview", type="primary", disabled=not can_start):
        try:
            interview = api.start_interview(
                api.InterviewStartRequest(
                    session_id=st.session_state.session_id,
                    mode=mode,
                    agent_id=st.session_state.agent_id if mode == "video" else None,
                )
            )
        except HTTPException as error:
            show_api_error(error)
            return
        st.session_state.messages = interview["messages"]
        st.session_state.video_url = interview.get("video_avatar_url") or ""
        st.session_state.step = "interview"
        st.rerun()


def finish_interview():
    try:
        result = api.end_interview(api.EndRequest(session_id=st.session_state.session_id))
    except HTTPException as error:
        show_api_error(error)
        return False
    st.session_state.feedback = result["feedback"]
    st.session_state.video_transcript = result.get("video_transcript", [])
    st.session_state.video_sync_status = result.get("video_sync_status", "")
    st.session_state.step = "results"
    return True


def render_messages():
    for message in st.session_state.messages:
        role = "assistant" if message["role"] == "interviewer" else "user"
        with st.chat_message(role):
            st.markdown(message["content"])


def render_interview():
    st.title("Interview")
    if st.session_state.mode == "video":
        st.components.v1.iframe(st.session_state.video_url, height=620, scrolling=False)
        st.info("End the call in the video player, then select Finish interview.")
        if st.button("Finish interview", type="primary"):
            if finish_interview():
                st.rerun()
        return

    st.caption(f"Up to 8 questions for {st.session_state.role}")
    render_messages()
    answer = st.chat_input("Type your answer")
    if answer:
        try:
            result = api.submit_answer(
                api.AnswerRequest(session_id=st.session_state.session_id, answer=answer)
            )
        except HTTPException as error:
            show_api_error(error)
            return
        st.session_state.messages = result["messages"]
        if result["finished"]:
            st.session_state.feedback = result["feedback"]
            st.session_state.video_transcript = result.get("video_transcript", [])
            st.session_state.video_sync_status = result.get("video_sync_status", "")
            st.session_state.step = "results"
        st.rerun()


def render_results():
    st.title("Your interview feedback")
    feedback = st.session_state.feedback or {}
    st.write(feedback.get("summary", "Interview complete."))
    sections = (
        ("strengths", "Strengths"),
        ("improvements", "Areas to improve"),
        ("technical_topics", "Technical topics"),
        ("suggestions", "Suggestions"),
    )
    for key, title in sections:
        values = feedback.get(key, [])
        if values:
            st.subheader(title)
            for value in values:
                st.markdown(f"- {value}")

    if st.session_state.mode == "video":
        status = st.session_state.video_sync_status
        if status != "synced":
            st.warning(f"Video transcript status: {status or 'not synced'}")
            if st.button("Retry transcript sync"):
                if finish_interview():
                    st.rerun()
        if st.session_state.video_transcript:
            st.subheader("Video interview transcript")
            for message in st.session_state.video_transcript:
                label = "Interviewer" if message["role"] == "interviewer" else "You"
                st.markdown(f"**{label}:** {message['content']}")

    if st.button("Start another interview"):
        for key in (
            "step",
            "session_id",
            "name",
            "role",
            "resume",
            "mode",
            "agent_id",
            "video_url",
            "messages",
            "feedback",
            "video_transcript",
            "video_sync_status",
        ):
            st.session_state.pop(key, None)
        initialize_state()
        st.rerun()


initialize_state()
if st.session_state.step == "profile":
    render_profile()
elif st.session_state.step == "resume":
    render_resume()
elif st.session_state.step == "setup":
    render_setup()
elif st.session_state.step == "interview":
    render_interview()
else:
    render_results()
