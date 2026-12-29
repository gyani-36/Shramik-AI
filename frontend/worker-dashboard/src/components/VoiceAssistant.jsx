import { useRef, useState } from 'react'
import {
  Bot,
  Languages,
  Mic,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
} from 'lucide-react'

const languageOptions = ['Telugu', 'English', 'Tenglish']

function detectLanguage(text, fallback) {
  if (/[\u0C00-\u0C7F]/u.test(text)) return 'Telugu'
  if (/\b(na|naa|naku|inka|radu|r[aā]led|chey|cheyali|ela|undi|avvatledu)\b/iu.test(text)) return 'Tenglish'
  return fallback
}

export default function VoiceAssistant({ language, onLanguageChange }) {
  const [message, setMessage] = useState('')
  const [conversation, setConversation] = useState([])
  const [listening, setListening] = useState(false)
  const [voiceError, setVoiceError] = useState('')
  const recognitionRef = useRef(null)

  const startListening = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setVoiceError('Speech recognition is not available in this browser. You can type in Telugu, English, or Tenglish.')
      return
    }

    const recognition = new SpeechRecognition()
    recognition.lang = language === 'Telugu' ? 'te-IN' : 'en-IN'
    recognition.interimResults = true
    recognition.continuous = false
    recognition.onresult = (event) => {
      const transcript = Array.from(event.results).map((result) => result[0].transcript).join('')
      setMessage(transcript)
      setVoiceError('')
    }
    recognition.onend = () => setListening(false)
    recognition.onerror = () => {
      setListening(false)
      setVoiceError('We could not capture that audio. Please try again or type your question.')
    }
    recognitionRef.current = recognition
    setVoiceError('')
    setListening(true)
    recognition.start()
  }

  const sendMessage = (event) => {
    event.preventDefault()
    const text = message.trim()
    if (!text) return

    const detectedLanguage = detectLanguage(text, language)
    setConversation((items) => [...items, { text, language: detectedLanguage }])
    setMessage('')
  }

  return (
    <section className="panel assistant-panel" id="assistant">
      <div className="panel-heading assistant-heading">
        <div className="section-title">
          <div className="section-icon assistant-icon"><Sparkles size={18} /></div>
          <div>
            <h2>AI voice assistant</h2>
            <p>Ask in Telugu, English, or Tenglish</p>
          </div>
        </div>
        <span className="integration-pill integration-offline">AI service not connected</span>
      </div>

      <div className="assistant-body">
        <div className="integration-notice" role="status">
          <Bot size={17} />
          <p>
            Voice transcription can use your browser. An AI response service is not configured, so
            messages are not sent or answered.
          </p>
        </div>

        <div className="language-picker" aria-label="Assistant language">
          <Languages size={16} />
          {languageOptions.map((option) => (
            <button
              key={option}
              type="button"
              onClick={() => onLanguageChange(option)}
              className={language === option ? 'language-active' : ''}
              aria-pressed={language === option}
            >
              {option}
            </button>
          ))}
        </div>

        {conversation.length > 0 && (
          <div className="conversation" aria-live="polite">
            <div className="conversation-toolbar">
              <span>Local transcript · {conversation.length}</span>
              <button type="button" onClick={() => setConversation([])}><Trash2 size={13} /> Clear</button>
            </div>
            {conversation.map((item, index) => (
              <div className="conversation-pair" key={`${item.text}-${index}`}>
                <p className="worker-message">{item.text}<small>{item.language}</small></p>
              </div>
            ))}
            <p className="assistant-unavailable">No AI reply was generated. Transcript is held in this page only.</p>
          </div>
        )}

        <div className="voice-controls">
          <button
            type="button"
            className={`mic-button ${listening ? 'mic-listening' : ''}`}
            onClick={() => {
              if (listening) recognitionRef.current?.stop()
              else startListening()
            }}
            aria-label={listening ? 'Stop voice input' : 'Start voice input'}
          >
            {listening ? <span className="listening-bars"><i /><i /><i /><i /></span> : <Mic size={22} />}
          </button>
          <strong>{listening ? 'Listening…' : 'Tap to speak'}</strong>
          <span>{listening ? 'Your transcript will appear below' : 'Browser speech-to-text · audio replies unavailable'}</span>
          {voiceError && <p className="voice-error" role="alert">{voiceError} <button type="button" onClick={startListening}><RotateCcw size={12} /> Try again</button></p>}
        </div>

        <form className="assistant-input" onSubmit={sendMessage}>
          <input
            aria-label="Ask the assistant a question"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Type in Telugu, English, or Tenglish..."
          />
          <button type="submit" aria-label="Save local transcript" disabled={!message.trim()}><Send size={17} /></button>
        </form>
        <span className="demo-caption">Not an AI conversation · No messages leave this device</span>
      </div>
    </section>
  )
}
