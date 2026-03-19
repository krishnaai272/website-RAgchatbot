import React, {useState} from 'react'
import { askQuestion } from '../services/api'

export default function AskForm() {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [answer, setAnswer] = useState(null)
  const [sources, setSources] = useState([])
  const [error, setError] = useState(null)

  async function onSubmit(e) {
    e.preventDefault()
    setError(null)
    setAnswer(null)
    setSources([])
    setLoading(true)
    try {
      const res = await askQuestion(question)
      setAnswer(res.answer)
      setSources(res.sources || [])
    } catch (err) {
      setError(err.message || 'Request failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="card">
      <form onSubmit={onSubmit} className="form">
        <div>
          <label>Question</label>
          <textarea value={question} onChange={e => setQuestion(e.target.value)} />
        </div>
        <div style={{marginTop:8}}>
          <button className="btn" disabled={loading || !question.trim()}>{loading ? 'Asking...' : 'Ask'}</button>
        </div>
      </form>

      {error && <div className="result">Error: {error}</div>}

      {answer && (
        <div className="result">
          <h3>Answer</h3>
          <div>{answer}</div>
          {sources.length > 0 && (
            <div>
              <h4>Sources</h4>
              <ul>
                {sources.map((s,i) => <li key={i}><a href={s} target="_blank" rel="noreferrer">{s}</a></li>)}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
