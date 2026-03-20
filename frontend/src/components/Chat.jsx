import React, {useState, useRef, useEffect} from 'react'
import MessageBubble from './MessageBubble'
import Spinner from './Spinner'
import '../styles/chat.css'
import useAsk from '../hooks/useAsk'

export default function Chat(){
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const { ask, loading, error } = useAsk()
  const containerRef = useRef(null)

  useEffect(()=>{
    // auto-scroll to bottom when messages change
    if(containerRef.current){
      containerRef.current.scrollTop = containerRef.current.scrollHeight
    }
  }, [messages])

  async function send(){
    const text = input.trim()
    if(!text) return
    if (text.length < 5) {
      const userMsg = {id: Date.now()+':u', from:'user', text}
      const botMsg = {id: Date.now()+':b', from:'bot', text: 'Error: Question should have at least 5 characters.'}
      setMessages(m=>[...m, userMsg, botMsg])
      setInput('')
      return
    }
    // append user message
    const userMsg = {id: Date.now()+':u', from:'user', text}
    setMessages(m=>[...m, userMsg])
    setInput('')
    try{
      const res = await ask(text)
      const botText = res?.answer || 'No answer'
      const botMsg = {id: Date.now()+':b', from:'bot', text: botText, sources: res?.sources||[]}
      setMessages(m=>[...m, botMsg])
    }catch(err){
      const botMsg = {id: Date.now()+':b', from:'bot', text: 'Error: ' + (err.message || 'Request failed')}
      setMessages(m=>[...m, botMsg])
    }finally{
    }
  }

  function onKey(e){
    if(e.key === 'Enter' && (e.ctrlKey || e.metaKey) ){
      // allow newline with ctrl+enter
      return
    }
    if(e.key === 'Enter'){
      e.preventDefault()
      send()
    }
  }

  return (
    <div className="card chat-card">
      <div className="chat-container" ref={containerRef} aria-live="polite">
        {messages.length===0 && <div className="chat-empty">Ask a question to start the conversation.</div>}
        {messages.map(m => (
          <div key={m.id}>
            <MessageBubble text={m.text} from={m.from} />
            {m.sources && m.sources.length>0 && (
              <div className="sources">
                Sources: {[...new Set(m.sources.filter(Boolean))].map((s,i)=>(<a key={i} href={s} target="_blank" rel="noreferrer">{s}</a>))}
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div key="typing" style={{marginTop:6}}>
            <MessageBubble typing={true} from={'bot'} />
          </div>
        )}
      </div>

      <form className="chat-input" onSubmit={e=>{e.preventDefault(); send()}}>
        <textarea
          placeholder="Type your question and press Enter..."
          value={input}
          onChange={e=>setInput(e.target.value)}
          onKeyDown={onKey}
          aria-label="Question"
          disabled={loading}
        />
        <div className="chat-actions">
          {loading ? <Spinner size={20} /> : null}
          <button className="btn" type="submit" disabled={!input.trim() || loading}>Send</button>
        </div>
      </form>

        {error && <div className="error">{error?.message || String(error)}</div>}
    </div>
  )
}
