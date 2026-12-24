import asyncio
from html import escape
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

STEPS = ("Profile", "Resume", "Interview", "Results")
STEP_INDEX = {"profile": 0, "resume": 1, "setup": 2, "interview": 2, "results": 3}


def inject_styles():
    st.markdown(
        """
        <style>
        :root { font-family: Inter, ui-sans-serif, system-ui, sans-serif; color: #172033; }
        [data-testid="stAppViewContainer"], [data-testid="stMain"] { background: #f4f6fa; }
        [data-testid="stHeader"] { background: transparent; }
        [data-testid="stMainBlockContainer"] { max-width: 1120px; padding-top: 2.5rem; }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
            background: #111827;
        }
        [data-testid="stSidebar"] { min-width: 250px; width: 250px; }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] { color: #fff; }
        .brand { display:flex; align-items:center; gap:11px; font-weight:750; color:#fff; }
        .brand-mark { width:38px; height:38px; border-radius:12px; display:grid;
            place-items:center; background:linear-gradient(135deg,#7c5cff,#9b87ff); font-size:13px; }
        .progress-nav { margin-top:60px; display:flex; flex-direction:column; gap:22px; }
        .progress-step { display:flex; align-items:center; gap:12px; color:#78839a; font-size:14px; }
        .step-number { width:32px; height:32px; border:1px solid #4b5567; border-radius:50%;
            display:grid; place-items:center; }
        .progress-step.active { color:#fff; font-weight:700; }
        .progress-step.active .step-number { background:#7457df; border-color:#7457df; }
        .progress-step.done { color:#aeb6c6; }
        .progress-step.done .step-number { background:#263248; border-color:#263248; }
        .sidebar-footer { margin-top:70px; display:flex; align-items:center; gap:10px;
            border-top:1px solid #293244; padding-top:18px; color:#fff; }
        .sidebar-footer strong, .sidebar-footer small { display:block; }
        .sidebar-footer strong { font-size:13px; }
        .sidebar-footer small { color:#929db1; margin-top:2px; }
        .mini-avatar { width:36px; height:36px; border-radius:50%; background:#7457df;
            display:grid; place-items:center; font-size:11px; }
        .eyebrow { color:#7457df; font-size:11px; font-weight:800; letter-spacing:1.8px;
            margin-bottom:12px; text-transform:uppercase; }
        h1 { margin:0 0 12px !important; color:#172033; font-size:clamp(2rem,4vw,2.7rem) !important;
            line-height:1.12 !important; letter-spacing:-1.5px !important; }
        .subtitle { color:#737d91; margin:10px 0 28px; line-height:1.6; }
        .st-key-profile-card, .st-key-resume-card, .st-key-mode-card, .st-key-results-card {
            max-width:760px; margin-left:auto; margin-right:auto; }
        .st-key-profile-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-resume-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-mode-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-results-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-chat-card [data-testid="stVerticalBlockBorderWrapper"] {
            background:#fff; border:1px solid #e8eaf0; border-radius:18px;
            box-shadow:0 16px 45px rgba(24,35,66,.08); }
        .st-key-text-mode-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-video-mode-card [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-feedback-strengths [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-feedback-improvements [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-feedback-topics [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-feedback-suggestions [data-testid="stVerticalBlockBorderWrapper"],
        .st-key-transcript-card [data-testid="stVerticalBlockBorderWrapper"] {
            background:#fff; border:1px solid #e7eaf0; border-radius:12px; }
        [data-testid="stTextInput"] input { height:48px; border:1px solid #dde1ea;
            border-radius:9px; color:#172033; background:#fff; }
        [data-testid="stTextInput"] input:focus { border-color:#7457df;
            box-shadow:0 0 0 3px rgba(116,87,223,.1); }
        [data-testid="stFileUploaderDropzone"] { border:1.5px dashed #cfd5e2;
            border-radius:12px; background:#fbfcfe; }
        .stButton button, [data-testid="stFormSubmitButton"] button {
            min-height:46px; border-radius:9px; font-weight:700; }
        .stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {
            background:#7457df; border-color:#7457df; color:#fff;
            box-shadow:0 8px 18px rgba(116,87,223,.2); }
        .stButton button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
            background:#6548ce; border-color:#6548ce; color:#fff; }
        [data-testid="stChatMessage"] { border-radius:12px; }
        [data-testid="stChatInput"] textarea { border-radius:9px; }
        [data-testid="stAlert"] { border-radius:9px; }
        @media (max-width: 700px) {
            [data-testid="stSidebar"] { min-width:unset; width:unset; }
            [data-testid="stMainBlockContainer"] { padding:1.25rem 1rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar():
    active_step = STEP_INDEX[st.session_state.step]
    parts = [
        '<div class="brand"><div class="brand-mark">AI</div><span>Interview Lab</span></div>',
        '<div class="progress-nav">',
    ]
    for index, title in enumerate(STEPS):
        state = "active" if index == active_step else "done" if index < active_step else ""
        number = "✓" if index < active_step else str(index + 1)
        parts.append(
            f'<div class="progress-step {state}"><div class="step-number">{number}</div>'
            f"<span>{title}</span></div>"
        )
    parts.extend(
        (
            "</div>",
            '<div class="sidebar-footer"><div class="mini-avatar">AI</div>'
            "<div><strong>AI Interviewer</strong><small>Practice session</small></div></div>",
        )
    )
    st.sidebar.markdown("".join(parts), unsafe_allow_html=True)


def render_heading(eyebrow, title, subtitle):
    st.markdown(
        f'<div class="eyebrow">{escape(eyebrow)}</div><h1>{title}</h1>'
        f'<p class="subtitle">{escape(subtitle)}</p>',
        unsafe_allow_html=True,
    )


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
    with st.container(border=True, key="profile-card"):
        render_heading(
            "Get started",
            "Let's prepare your<br>interview",
            "Tell us a little about the role you're practising for.",
        )
        with st.form("profile_form"):
            name_col, role_col = st.columns(2)
            with name_col:
                name = st.text_input(
                    "Your name", value=st.session_state.name, placeholder="e.g. Alex Morgan"
                )
            with role_col:
                role = st.text_input(
                    "Target job role",
                    value=st.session_state.role,
                    placeholder="e.g. Python Developer",
                )
            submitted = st.form_submit_button("Continue  →", type="primary")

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
    with st.container(border=True, key="resume-card"):
        render_heading(
            "Your resume",
            "Help the interviewer<br>know your background",
            "Upload your PDF so questions can focus on your actual experience.",
        )
        st.caption(f"Preparing an interview for {st.session_state.role}")
        uploaded_file = st.file_uploader(
            "Resume file", type=["pdf"], help="PDF format · Maximum 10 MB"
        )
        if uploaded_file:
            st.caption(f"Selected: {uploaded_file.name} · {uploaded_file.size / 1024:.0f} KB")
        if st.session_state.resume:
            skills = st.session_state.resume.get("skills", [])
            st.success("Resume analyzed")
            if skills:
                st.caption(" · ".join(skills[:5]))
        back_col, action_col = st.columns([1, 1])
        with back_col:
            if st.button("Back", type="secondary"):
                st.session_state.step = "profile"
                st.rerun()
        with action_col:
            analyze = st.button(
                "Analyze resume  →", type="primary", disabled=uploaded_file is None
            )
        if analyze and uploaded_file:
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
    with st.container(border=True, key="mode-card"):
        render_heading(
            "Choose interview mode",
            "How would you like<br>to practise?",
            "Both modes use the same resume-aware questions.",
        )
        text_col, video_col = st.columns(2)
        with text_col:
            with st.container(border=True, key="text-mode-card"):
                st.markdown("### Aa")
                st.markdown("**Text interview**")
                st.caption("Chat-style answers at your own pace")
                if st.button(
                    "Selected" if st.session_state.mode == "text" else "Choose text",
                    type="primary" if st.session_state.mode == "text" else "secondary",
                    key="select-text-mode",
                    use_container_width=True,
                ):
                    st.session_state.mode = "text"
                    st.rerun()
        with video_col:
            with st.container(border=True, key="video-mode-card"):
                st.markdown("### ●")
                st.markdown("**Video interview**")
                st.caption("Talk face-to-face with your Beyond Presence agent")
                if st.button(
                    "Selected" if st.session_state.mode == "video" else "Choose video",
                    type="primary" if st.session_state.mode == "video" else "secondary",
                    key="select-video-mode",
                    use_container_width=True,
                ):
                    st.session_state.mode = "video"
                    st.rerun()

    mode = st.session_state.mode
    agents = []
    if mode == "video":
        try:
            agents = api.list_bey_agents()
        except HTTPException as error:
            show_api_error(error)
        if agents:
            st.session_state.agent_id = st.selectbox(
                "Choose your video interviewer",
                options=[agent["id"] for agent in agents],
                format_func=lambda agent_id: next(
                    agent["name"] for agent in agents if agent["id"] == agent_id
                ),
            )
            st.success("End the Beyond Presence call in the player to include its transcript in your feedback.")
        else:
            st.warning("Configure BEY_API_KEY in Streamlit Cloud secrets to use video interviews.")

    can_start = mode == "text" or bool(agents)
    if st.button("Start interview  →", type="primary", disabled=not can_start):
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
    interviewer_questions = sum(
        message["role"] == "interviewer" for message in st.session_state.messages
    )
    with st.container(border=True, key="chat-card"):
        status_col, detail_col, end_col = st.columns([2, 5, 1.5])
        with status_col:
            st.markdown("**🟢 AI Interviewer**")
        with detail_col:
            detail = (
                f"{st.session_state.role} · Video interview"
                if st.session_state.mode == "video"
                else f"Question {interviewer_questions} of 8 · {st.session_state.role} · Text"
            )
            st.caption(detail)
        with end_col:
            if st.button("End interview", key="end-interview"):
                if finish_interview():
                    st.rerun()

        if st.session_state.mode == "video":
            st.components.v1.iframe(st.session_state.video_url, height=580, scrolling=False)
            st.caption("End the call in the video player, then select End interview.")
            return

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
    feedback = st.session_state.feedback or {}
    with st.container(border=True, key="results-card"):
        render_heading("Interview complete", "Here's how you did", feedback.get("summary", "Interview complete."))
    sections = (
        ("strengths", "What you did well", "feedback-strengths"),
        ("improvements", "Areas to improve", "feedback-improvements"),
        ("technical_topics", "Topics to study", "feedback-topics"),
        ("suggestions", "Stronger answer tips", "feedback-suggestions"),
    )
    first_row = st.columns(2)
    second_row = st.columns(2)
    for index, (key, title, card_key) in enumerate(sections):
        values = feedback.get(key, [])
        if values:
            with (first_row if index < 2 else second_row)[index % 2]:
                with st.container(border=True, key=card_key):
                    st.subheader(title)
                    for value in values:
                        st.markdown(f"- {value}")

    if st.session_state.mode == "video":
        status = st.session_state.video_sync_status
        with st.container(border=True, key="transcript-card"):
            st.subheader("Beyond Presence transcript")
            if status != "synced":
                st.warning(f"Transcript status: {status or 'not synced'}")
                if st.button("Retry transcript sync"):
                    if finish_interview():
                        st.rerun()
            else:
                st.success("Transcript synced and included in your feedback.")
            for message in st.session_state.video_transcript:
                label = "Interviewer" if message["role"] == "interviewer" else "You"
                st.markdown(f"**{label}:** {message['content']}")

    if st.button("Practise again  →", type="primary"):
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
inject_styles()
render_sidebar()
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
