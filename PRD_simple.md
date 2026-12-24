# AI Interviewer --- Simple PRD

**Version:** 1.0\
**Backend:** Python + FastAPI\
**LLM:** Groq\
**Video Avatar:** Beyond Presence

------------------------------------------------------------------------

## 1. Project Overview

AI Interviewer is a web app that helps users practise job interviews
with an AI interviewer.

The user enters their name, selects the job role they are preparing for,
uploads their resume as a PDF, and chooses either a text interview or a
video interview with an AI avatar.

The AI reads the resume, understands the user's skills and projects, and
asks questions based on the resume and selected role. At the end, the
user receives feedback and suggestions for improvement.

## 2. Main User Flow

1.  User opens the application.
2.  User enters their name.
3.  User enters the job role they are applying for.
4.  User uploads their resume in PDF format.
5.  The application reads and analyses the resume.
6.  User chooses an interview type:
    -   Text interview
    -   Video interview with an AI avatar
7.  The AI starts asking questions.
8.  User answers the questions.
9.  The AI asks follow-up questions when needed.
10. The interview ends and the user receives feedback.

## 3. Main Features

### Feature 1: User Details

Collect: - Name - Job role

Example: Alex, Python Developer.

### Feature 2: Resume Upload

-   User uploads a PDF resume.
-   Python extracts text from the PDF using PyMuPDF.
-   Groq analyses the extracted text.
-   The application identifies skills, experience, education, and
    projects.
-   This information personalises the interview.

### Feature 3: Interview Mode

**Text interview** - AI asks a question in a chat window. - User types
an answer. - AI reads the answer and asks the next question. - The
conversation continues until the interview ends.

**Video interview** - User starts a video interview. - A Beyond Presence
avatar appears as the interviewer. - AI asks questions through the
avatar. - User answers using their microphone. - The AI processes the
answer and responds through the avatar.

Video mode also needs speech-to-text to understand the user's voice and
text-to-speech to generate the interviewer's voice. These services
connect the conversation to the Beyond Presence avatar.

### Feature 4: AI Interviewer

The AI should: - Ask questions based on the selected job role. - Ask
questions about the user's resume, skills, and projects. - Ask technical
and behavioural questions where relevant. - Ask follow-up questions
based on the user's answers. - Ask one question at a time. - Remember
the conversation. - Avoid repeating questions unnecessarily.

### Feature 5: Interview Feedback

After the interview, show: - Overall interview summary. - What the user
answered well. - Areas that need improvement. - Technical topics to
study. - Suggestions for better answers.

Feedback is for practice and should not be presented as a real hiring
score.

## 4. Technology Stack

  Technology         Purpose
  ------------------ --------------------------------------
  Python             Main programming language
  FastAPI            Backend API
  Groq API           Resume analysis and AI interviewer
  Beyond Presence    Video interviewer avatar
  PyMuPDF            Read text from PDF resumes
  Pydantic           Validate data and AI responses
  SQLite initially   Store interview sessions and results
  React              Frontend for the web application

The backend and AI logic will be written in Python. React is used for
the browser interface, especially video and microphone support.

## 5. Basic Application Architecture

``` text
                 USER
                   |
                   v
             React Frontend
                   |
                   v
             Python FastAPI
                   |
          ---------------------
          |         |         |
          v         v         v
       Resume    Interview   Session
       Reader     Logic      Storage
          |         |
          v         v
       Groq API   Groq API
                    |
             ----------------
             |              |
             v              v
          Text Mode      Video Mode
                            |
                            v
                     Speech-to-Text
                            |
                            v
                           Groq
                            |
                            v
                      Text-to-Speech
                            |
                            v
                    Beyond Presence
                            |
                            v
                       AI Avatar
```

## 6. Basic API Endpoints

  Method   Endpoint                         Purpose
  -------- -------------------------------- ----------------------------------
  POST     `/api/start`                     Save user name and job role
  POST     `/api/resume/upload`             Upload PDF resume
  GET      `/api/resume/{id}`               Get extracted resume information
  POST     `/api/interview/start`           Start a text or video interview
  POST     `/api/interview/answer`          Submit the user's answer
  POST     `/api/interview/end`             End the interview
  GET      `/api/interview/feedback/{id}`   Get interview feedback

These are initial endpoint names. Request and response formats can be
finalised during implementation.

## 7. How Groq Will Be Used

Groq will perform the main AI tasks:

1.  **Resume analysis:** Understand the user's skills, experience, and
    projects.
2.  **Question generation:** Generate questions based on the job role
    and resume.
3.  **Interview conversation:** Understand answers and generate the next
    question.
4.  **Follow-up questions:** Ask deeper questions based on previous
    answers.
5.  **Feedback:** Review the interview and suggest improvements.

Keep the Groq API key on the backend in an environment variable. Never
expose it in the frontend.

## 8. How Beyond Presence Will Be Used

Beyond Presence will provide the visual AI interviewer.

For video mode, the basic flow is:

1.  User speaks into the microphone.
2.  Speech-to-text converts the user's speech into text.
3.  Python sends the text and conversation history to Groq.
4.  Groq generates the interviewer's response.
5.  Text-to-speech converts the response into audio.
6.  The generated audio is sent to Beyond Presence.
7.  The avatar speaks the response on screen.

The exact Beyond Presence integration method, audio format, and session
setup must be checked in its current developer documentation before
coding.

## 9. Development Plan

### Phase 1: Basic Python Backend

-   Create a Python project.
-   Set up FastAPI.
-   Create the user details API.
-   Test APIs using Swagger UI or Postman.

### Phase 2: Resume Processing

-   Add PDF upload.
-   Extract text using PyMuPDF.
-   Send extracted text to Groq.
-   Get skills, projects, and experience from the resume.

### Phase 3: Text Interview

-   Generate interview questions using Groq.
-   Display questions in a chat interface.
-   Accept answers from the user.
-   Maintain conversation history.
-   Generate follow-up questions.

### Phase 4: Feedback

-   Save interview questions and answers.
-   Send the interview conversation to Groq.
-   Generate strengths, weaknesses, and improvement suggestions.
-   Display the final report.

### Phase 5: Video Interview

-   Set up Beyond Presence.
-   Add microphone access.
-   Add speech-to-text.
-   Connect Groq responses to text-to-speech.
-   Send generated speech audio to the avatar.
-   Display the avatar in the interview screen.

### Phase 6: Final Testing

-   Test resume uploads.
-   Test different job roles.
-   Test text interviews.
-   Test video interviews.
-   Test API failures and internet disconnections.
-   Fix bugs and improve the interface.

## 10. MVP --- First Version

Do not build everything at once. The first working version should
include only:

-   [ ] User enters name.
-   [ ] User enters job role.
-   [ ] User uploads a PDF resume.
-   [ ] Python extracts resume text.
-   [ ] Groq analyses the resume.
-   [ ] User starts a text interview.
-   [ ] Groq asks questions and follow-ups.
-   [ ] User submits answers.
-   [ ] Groq generates interview feedback.

After the text version works properly, add Beyond Presence video mode.

## 11. Expected Final Result

The completed application should allow a user to upload a resume and
practise an interview for their selected job role.

The user can choose between: - **Text Interview:** Chat with the AI
interviewer. - **Video Interview:** Speak with an AI interviewer
represented by a Beyond Presence avatar.

Both modes should use the same resume information and interview logic.
At the end, both should provide interview feedback.

## 12. Useful Documentation

-   [Python](https://docs.python.org/3/)
-   [FastAPI](https://fastapi.tiangolo.com/)
-   [Groq API Documentation](https://console.groq.com/docs)
-   [Beyond Presence Documentation](https://docs.bey.dev/get-started)
-   [PyMuPDF](https://pymupdf.readthedocs.io/)
-   [Pydantic](https://docs.pydantic.dev/)
-   [React](https://react.dev/)

**Recommended starting point:** Complete Phases 1--4 first. This gives
you a working Python-based AI text interviewer. Then add video mode as a
separate feature.
