import React from 'react'

export default function MessageBubble({ text, from = 'bot', typing = false }) {
  const isUser = from === 'user'
  const baseClass = `message-bubble ${isUser ? 'from-user' : 'from-bot'}`

  if (typing) {
    return (
      <div className={baseClass} aria-live="polite">
        <div className="typing-indicator">
          <span className="typing-dot" />
          <span className="typing-dot" />
          <span className="typing-dot" />
        </div>
      </div>
    )
  }

  return (
    <div className={baseClass}>
      <div>{text}</div>
    </div>
  )
}
