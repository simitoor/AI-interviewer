import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import main
from main import FALLBACK_QUESTIONS, generate_next_question


class GenerateNextQuestionTests(unittest.TestCase):
    def test_beyond_presence_agents_are_loaded_with_backend_api_key(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(
                    {"data": [{"id": "agent-1", "name": "Practice Coach"}], "has_more": False}
                ).encode()

        with patch.object(main, "BEY_API_KEY", "test-api-key"), patch.object(
            main, "BEY_AGENT_ID", ""
        ), patch("main.urlopen", return_value=FakeResponse()) as urlopen_mock:
            agents = main.list_bey_agents()

        self.assertEqual(agents, [{"id": "agent-1", "name": "Practice Coach"}])
        request = urlopen_mock.call_args.args[0]
        self.assertEqual(request.get_header("X-api-key"), "test-api-key")

    def test_configured_agent_id_is_verified_with_backend_api_key(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({"id": "agent-1", "name": "Practice Coach"}).encode()

        with patch.object(main, "BEY_API_KEY", "test-api-key"), patch.object(
            main, "BEY_AGENT_ID", "agent-1"
        ), patch("main.urlopen", return_value=FakeResponse()) as urlopen_mock:
            agents = main.list_bey_agents()

        self.assertEqual(agents, [{"id": "agent-1", "name": "Practice Coach"}])
        request = urlopen_mock.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.bey.dev/v1/agents/agent-1")
        self.assertEqual(request.get_header("X-api-key"), "test-api-key")

    def test_retries_duplicate_groq_question_then_uses_new_fallback(self):
        repeated = "What trade-offs did you consider?"
        messages = [
            {"role": "interviewer", "content": repeated},
            {"role": "candidate", "content": "I compared the options."},
        ]
        with patch("main.groq_text", side_effect=[repeated, repeated]) as groq:
            question = generate_next_question(messages, "Developer", "")

        self.assertEqual(question, FALLBACK_QUESTIONS[0])
        self.assertEqual(groq.call_count, 2)

    def test_keeps_new_groq_question_without_retry(self):
        messages = [
            {"role": "interviewer", "content": "Tell me about your project."},
            {"role": "candidate", "content": "I built an API."},
        ]
        with patch("main.groq_text", return_value="How did you test the API?") as groq:
            question = generate_next_question(messages, "Developer", "")

        self.assertEqual(question, "How did you test the API?")
        groq.assert_called_once()

    def test_fallback_skips_questions_already_asked(self):
        messages = [
            {"role": "interviewer", "content": FALLBACK_QUESTIONS[0]},
            {"role": "candidate", "content": "I addressed a difficult bug."},
        ]
        with patch("main.groq_text", return_value=None):
            question = generate_next_question(messages, "Developer", "")

        self.assertEqual(question, FALLBACK_QUESTIONS[1])

    def test_video_transcript_matches_only_new_conversations_for_selected_agent(self):
        started = "2026-12-24T10:00:00+00:00"
        row = {
            "mode": "video",
            "bey_agent_id": "agent-1",
            "bey_started_at": started,
            "bey_known_conversation_ids": json.dumps(["old-conversation"]),
        }
        conversations = [
            {
                "id": "old-conversation",
                "agent_id": "agent-1",
                "status": {"type": "completed", "started_at": "2026-12-24T09:00:00Z"},
            },
            {
                "id": "new-conversation",
                "agent_id": "agent-1",
                "status": {"type": "completed", "started_at": "2026-12-24T10:05:00Z"},
            },
        ]
        raw_transcript = [
            {"sender": "ai", "message": "Tell me about your project."},
            {"sender": "user", "message": "I built an API."},
        ]
        with patch("main.list_bey_conversations", return_value=conversations), patch(
            "main.bey_api_get", return_value=raw_transcript
        ) as api_get:
            transcript, status = main.fetch_bey_transcript(row)

        self.assertEqual(status, "synced")
        self.assertEqual(
            transcript,
            [
                {"role": "interviewer", "content": "Tell me about your project."},
                {"role": "candidate", "content": "I built an API."},
            ],
        )
        api_get.assert_called_once_with("/v1/conversations/new-conversation/messages")

    def test_video_transcript_is_included_in_feedback_and_saved(self):
        messages = [{"role": "interviewer", "content": "Tell me about your project."}]
        video_transcript = [{"role": "candidate", "content": "I built a payments API."}]
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(main, "DB_PATH", Path(temp_dir) / "test.sqlite"):
                main.init_db()
                conn = sqlite3.connect(main.DB_PATH)
                conn.execute(
                    """
                    INSERT INTO sessions (
                        id, name, role, mode, messages, bey_agent_id,
                        bey_known_conversation_ids, bey_started_at, status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "video-session",
                        "Alex",
                        "Developer",
                        "video",
                        json.dumps(messages),
                        "agent-1",
                        "[]",
                        "2026-12-24T10:00:00+00:00",
                        "active",
                    ),
                )
                conn.commit()
                conn.close()
                conn = main.db()
                row = conn.execute(
                    "SELECT * FROM sessions WHERE id = ?", ("video-session",)
                ).fetchone()

                with patch(
                    "main.list_bey_conversations",
                    return_value=[
                        {
                            "id": "conversation-1",
                            "agent_id": "agent-1",
                            "status": {
                                "type": "completed",
                                "started_at": "2026-12-24T10:01:00Z",
                            },
                        }
                    ],
                ), patch(
                    "main.bey_api_get",
                    return_value=[
                        {"sender": "user", "message": "I built a payments API."}
                    ],
                ), patch("main.groq_json", return_value={"summary": "Video reviewed"}) as groq:
                    result = main.finalize_interview(conn, row, messages)

                self.assertEqual(result["video_transcript"], video_transcript)
                self.assertEqual(result["video_sync_status"], "synced")
                self.assertIn("I built a payments API.", groq.call_args.args[0])
                self.assertNotIn("Tell me about your project.", groq.call_args.args[0])

                conn = main.db()
                saved = conn.execute(
                    "SELECT bey_transcript, bey_sync_status, status FROM sessions WHERE id = ?",
                    ("video-session",),
                ).fetchone()
                conn.close()
                self.assertEqual(json.loads(saved["bey_transcript"]), video_transcript)
                self.assertEqual(saved["bey_sync_status"], "synced")
                self.assertEqual(saved["status"], "complete")

    def test_video_interview_does_not_create_a_separate_groq_question(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(main, "DB_PATH", Path(temp_dir) / "test.sqlite"):
                main.init_db()
                conn = sqlite3.connect(main.DB_PATH)
                conn.execute(
                    """
                    INSERT INTO sessions (id, name, role, resume_text, status)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    ("video-start", "Alex", "Developer", "Resume text", "setup"),
                )
                conn.commit()
                conn.close()

                with patch("main.list_bey_agents", return_value=[{"id": "agent-1", "name": "Coach"}]), patch(
                    "main.list_bey_conversations", return_value=[]
                ), patch("main.groq_text") as groq:
                    response = TestClient(main.app).post(
                        "/api/interview/start",
                        json={
                            "session_id": "video-start",
                            "mode": "video",
                            "agent_id": "agent-1",
                        },
                    )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["messages"], [])
                self.assertIsNone(response.json()["question"])
                self.assertEqual(response.json()["video_avatar_url"], "https://bey.chat/agent-1")
                groq.assert_not_called()

    def test_eighth_answer_finishes_interview_and_returns_feedback(self):
        messages = []
        for index in range(main.MAX_QUESTIONS):
            messages.append({"role": "interviewer", "content": f"Question {index + 1}?"})
            if index < main.MAX_QUESTIONS - 1:
                messages.append({"role": "candidate", "content": f"Answer {index + 1}"})

        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(main, "DB_PATH", Path(temp_dir) / "test.sqlite"):
                main.init_db()
                conn = sqlite3.connect(main.DB_PATH)
                conn.execute(
                    """
                    INSERT INTO sessions (id, name, role, resume_text, messages, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    ("session-8", "Alex", "Developer", "Resume text", json.dumps(messages), "active"),
                )
                conn.commit()
                conn.close()

                with patch.object(main, "generate_feedback", return_value={"summary": "Complete"}):
                    response = TestClient(main.app).post(
                        "/api/interview/answer",
                        json={"session_id": "session-8", "answer": "Answer 8"},
                    )

                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertTrue(data["finished"])
                self.assertEqual(data["feedback"]["summary"], "Complete")
                self.assertEqual(main.count_interviewer_questions(data["messages"]), 8)

                conn = sqlite3.connect(main.DB_PATH)
                status = conn.execute(
                    "SELECT status FROM sessions WHERE id = ?", ("session-8",)
                ).fetchone()[0]
                conn.close()
                self.assertEqual(status, "complete")


if __name__ == "__main__":
    unittest.main()
