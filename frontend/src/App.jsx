import { useEffect, useRef, useState } from 'react'
import './App.css'

const steps = ['Profile', 'Resume', 'Interview', 'Results']

function App() {
  const [step, setStep] = useState(0)
  const [name, setName] = useState('')
  const [role, setRole] = useState('')
  const [file, setFile] = useState(null)
  const [sessionId, setSessionId] = useState('')
  const [resume, setResume] = useState(null)
  const [mode, setMode] = useState('text')
  const [interviewStarted, setInterviewStarted] = useState(false)
  const [messages, setMessages] = useState([])
  const [videoConfig, setVideoConfig] = useState(null)
  const [videoUrl, setVideoUrl] = useState('')
  const [selectedAgentId, setSelectedAgentId] = useState('')
  const [maxQuestions, setMaxQuestions] = useState(8)
  const [videoTranscript, setVideoTranscript] = useState([])
  const [videoSyncStatus, setVideoSyncStatus] = useState('')
  const [answer, setAnswer] = useState('')
  const [feedback, setFeedback] = useState(null)
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')
  const chatEnd = useRef(null)

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    fetch('/api/video/config')
      .then(async (response) => {
        if (!response.ok) throw new Error('Unable to check Beyond Presence configuration.')
        const config = await response.json()
        setVideoConfig(config)
        setSelectedAgentId(config.agents?.length === 1 ? config.agents[0].id : '')
      })
      .catch(() => setVideoConfig({ configured: false, unavailable: true }))
  }, [])

  async function createProfile() {
    if (!name.trim() || !role.trim()) {
      setError('Please enter your name and target job role.')
      return
    }
    setLoading('profile')
    setError('')
    try {
      const response = await fetch('/api/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, role }),
      })
      if (!response.ok) throw new Error((await response.json()).detail)
      const data = await response.json()
      setSessionId(data.session_id)
      setStep(1)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  async function uploadResume() {
    if (!file) {
      setError('Please select a PDF resume.')
      return
    }
    setLoading('resume')
    setError('')
    const form = new FormData()
    form.append('file', file)
    try {
      const response = await fetch(`/api/resume/upload?session_id=${sessionId}`, {
        method: 'POST',
        body: form,
      })
      if (!response.ok) throw new Error((await response.json()).detail)
      const data = await response.json()
      setResume(data.resume)
      setStep(2)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  async function startInterview() {
    setLoading('interview')
    setError('')
    try {
      const response = await fetch('/api/interview/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          mode,
          agent_id: mode === 'video' ? selectedAgentId : undefined,
        }),
      })
      if (!response.ok) throw new Error((await response.json()).detail)
      const data = await response.json()
      setMessages(data.messages)
      setVideoUrl(data.video_avatar_url || '')
      setMaxQuestions(data.max_questions || 8)
      setVideoTranscript([])
      setVideoSyncStatus('')
      setInterviewStarted(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  async function submitAnswer(event) {
    event?.preventDefault()
    if (!answer.trim()) return
    setLoading('answer')
    setError('')
    try {
      const response = await fetch('/api/interview/answer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, answer }),
      })
      if (!response.ok) throw new Error((await response.json()).detail)
      const data = await response.json()
      setMessages(data.messages)
      setAnswer('')
      if (data.finished) {
        setFeedback(data.feedback)
        setVideoTranscript(data.video_transcript || [])
        setVideoSyncStatus(data.video_sync_status || '')
        setStep(3)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  async function endInterview() {
    setLoading('feedback')
    setError('')
    try {
      const response = await fetch('/api/interview/end', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId }),
      })
      if (!response.ok) throw new Error((await response.json()).detail)
      const data = await response.json()
      setFeedback(data.feedback)
      setVideoTranscript(data.video_transcript || [])
      setVideoSyncStatus(data.video_sync_status || '')
      setStep(3)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <span>Interview Lab</span>
        </div>
        <nav className="progress-nav">
          {steps.map((item, index) => (
            <div className={`progress-step ${index === step ? 'active' : ''} ${index < step ? 'done' : ''}`} key={item}>
              <div className="step-number">{index < step ? '✓' : index + 1}</div>
              <span>{item}</span>
            </div>
          ))}
        </nav>
        <div className="sidebar-footer">
          <div className="mini-avatar">AI</div>
          <div><strong>AI Interviewer</strong><small>Practice session</small></div>
        </div>
      </aside>

      <section className="workspace">
        {step === 0 && (
          <div className="card setup-card">
            <div className="eyebrow">GET STARTED</div>
            <h1>Let’s prepare your<br />interview</h1>
            <p className="subtitle">Tell us a little about the role you’re practising for.</p>
            <div className="form-grid">
              <label>
                <span>Your name</span>
                <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Alex Morgan" />
              </label>
              <label>
                <span>Target job role</span>
                <input value={role} onChange={(e) => setRole(e.target.value)} placeholder="e.g. Python Developer" />
              </label>
            </div>
            {error && <div className="error">{error}</div>}
            <button className="primary" onClick={createProfile} disabled={loading === 'profile'}>
              Continue <span>→</span>
            </button>
          </div>
        )}

        {step === 1 && (
          <div className="card upload-card">
            <div className="eyebrow">YOUR RESUME</div>
            <h1>Help the interviewer<br />know your background</h1>
            <p className="subtitle">Upload your PDF so questions can focus on your actual experience.</p>
            <label className={`dropzone ${file ? 'has-file' : ''}`}>
              <input type="file" accept=".pdf,application/pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} />
              <div className="upload-icon">PDF</div>
              {file ? (
                <><strong>{file.name}</strong><small>{(file.size / 1024).toFixed(0)} KB • Click to replace</small></>
              ) : (
                <><strong>Drop your resume here or browse</strong><small>PDF format • Maximum 10 MB</small></>
              )}
            </label>
            {resume && (
              <div className="resume-summary">
                <span>✓ Resume analysed</span>
                <small>{resume.skills?.slice(0, 5).join(' · ')}</small>
              </div>
            )}
            {error && <div className="error">{error}</div>}
            <div className="actions">
              <button className="secondary" onClick={() => setStep(0)}>Back</button>
              <button className="primary" onClick={uploadResume} disabled={loading === 'resume'}>
                Analyse resume <span>→</span>
              </button>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="interview-page">
            {!interviewStarted ? (
              <div className="card mode-card">
                <div className="eyebrow">CHOOSE INTERVIEW MODE</div>
                <h1>How would you like<br />to practise?</h1>
                <p className="subtitle">Both modes use the same resume-aware questions.</p>
                <div className="mode-grid">
                  <button className={`mode-option ${mode === 'text' ? 'selected' : ''}`} onClick={() => setMode('text')}>
                    <div className="mode-icon text-icon">Aa</div>
                    <strong>Text interview</strong>
                    <span>Chat-style answers at your own pace</span>
                  </button>
                  <button className={`mode-option ${mode === 'video' ? 'selected' : ''}`} onClick={() => setMode('video')}>
                    <div className="mode-icon video-icon">●</div>
                    <strong>Video interview</strong>
                    <span>Talk face-to-face with your Beyond Presence agent</span>
                  </button>
                </div>
                {mode === 'video' && (
                  <div className={`video-setup ${videoConfig?.configured ? 'ready' : ''}`}>
                    {videoConfig?.configured && videoConfig.agents?.length > 0 ? (
                    <>End the Beyond Presence call in the player to include its transcript in your interview feedback.</>
                    ) : videoConfig?.configured ? (
                      <>No agents were found for this Beyond Presence account. Create one in <a href="https://bey.studio/agents" target="_blank" rel="noreferrer">Beyond Presence Studio</a>.</>
                    ) : videoConfig?.unavailable ? (
                      <>Could not check avatar setup. Make sure the backend is running, then try again.</>
                    ) : (
                      <>To enable video, add your Beyond Presence API key as <code>BEY_API_KEY</code> in <code>backend/.env</code>.</>
                    )}
                  </div>
                )}
                {mode === 'video' && videoConfig?.agents?.length > 1 && (
                  <label className="agent-picker">
                    <span>Choose your video interviewer</span>
                    <select value={selectedAgentId} onChange={(event) => setSelectedAgentId(event.target.value)}>
                      <option value="">Select an agent</option>
                      {videoConfig.agents.map((agent) => (
                        <option value={agent.id} key={agent.id}>{agent.name}</option>
                      ))}
                    </select>
                  </label>
                )}
                {error && <div className="error">{error}</div>}
                <button
                  className="primary wide"
                  onClick={startInterview}
                  disabled={loading === 'interview' || (mode === 'video' && (!videoConfig?.configured || !selectedAgentId))}
                >
                  Start interview <span>→</span>
                </button>
              </div>
            ) : (
              <div className={`chat-layout ${mode === 'video' ? 'video-chat-layout' : ''}`}>
                <div className="chat-header">
                  <div><div className="status-dot"></div><strong>AI Interviewer</strong></div>
                  <span>{mode === 'video' ? `${role} • Video interview` : `Question ${messages.filter((message) => message.role === 'interviewer').length} of ${maxQuestions} • ${role} • Text`}</span>
                  <button onClick={endInterview} disabled={loading === 'feedback'}>End interview</button>
                </div>
                <div className={`chat-body ${mode === 'video' ? 'video-body' : ''}`}>
                  {mode === 'video' && (
                    <div className="avatar-panel">
                      <iframe
                        title="Beyond Presence video interviewer"
                        src={videoUrl}
                        allow="camera; microphone; fullscreen; autoplay"
                        allowFullScreen
                      />
                      <small>Video interview by Beyond Presence</small>
                    </div>
                  )}
                  {mode === 'text' && (
                    <div className="messages">
                      {messages.map((message, index) => (
                        <div className={`message ${message.role}`} key={index}>
                          {message.role === 'interviewer' && <div className="message-avatar">AI</div>}
                          <div className="bubble">{message.content}</div>
                        </div>
                      ))}
                      <div ref={chatEnd}></div>
                    </div>
                  )}
                </div>
                {mode === 'text' && (
                  <form className="answer-bar" onSubmit={submitAnswer}>
                    <input value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type your answer" />
                    <button className="send" type="submit" disabled={loading === 'answer' || !answer.trim()}>➤</button>
                  </form>
                )}
              </div>
            )}
          </div>
        )}

        {step === 3 && feedback && (
          <div className="feedback-page">
            <div className="feedback-heading">
              <div className="eyebrow">INTERVIEW COMPLETE</div>
              <h1>Here’s how you did</h1>
              <p>{feedback.summary}</p>
            </div>
            <div className="feedback-grid">
              <FeedbackSection title="What you did well" items={feedback.strengths} tone="green" />
              <FeedbackSection title="Areas to improve" items={feedback.improvements} tone="orange" />
              <FeedbackSection title="Topics to study" items={feedback.technical_topics} tone="purple" />
              <FeedbackSection title="Stronger answer tips" items={feedback.suggestions} tone="blue" />
            </div>
            {mode === 'video' && (
              <section className="video-transcript-card">
                <h3>Beyond Presence transcript</h3>
                {videoSyncStatus === 'synced' ? (
                  <>
                    <p className="sync-success">Transcript synced and included in your feedback.</p>
                    <div className="video-transcript">
                      {videoTranscript.map((message, index) => (
                        <p key={index}><strong>{message.role === 'interviewer' ? 'Interviewer' : 'You'}:</strong> {message.content}</p>
                      ))}
                    </div>
                  </>
                ) : (
                  <>
                    <p className="sync-warning">
                      {videoSyncStatus === 'in_progress'
                        ? 'A partial transcript was imported while the Beyond Presence call was still active.'
                        : videoSyncStatus === 'ambiguous'
                        ? 'Multiple new calls matched this session, so no transcript was imported. Start a new interview with only one Beyond Presence call open.'
                        : videoSyncStatus === 'empty'
                          ? 'The matching call has no transcript messages yet.'
                          : 'No matching Beyond Presence transcript was found for this session.'}
                      {' '}End the call in the player, then retry the sync.
                    </p>
                    <button className="secondary" onClick={endInterview} disabled={loading === 'feedback'}>
                      {loading === 'feedback' ? 'Syncing…' : 'Retry transcript sync'}
                    </button>
                  </>
                )}
              </section>
            )}
            <button className="primary" onClick={() => window.location.reload()}>Practise again <span>→</span></button>
          </div>
        )}
      </section>
    </main>
  )
}

function FeedbackSection({ title, items = [], tone }) {
  return (
    <section className={`feedback-card ${tone}`}>
      <h3>{title}</h3>
      <ul>{items.map((item, index) => <li key={index}>{item}</li>)}</ul>
    </section>
  )
}

export default App
