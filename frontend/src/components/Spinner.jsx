import React from 'react'

export default function Spinner({ size = 24 }) {
  const s = size
  return (
    <div style={{ width: s, height: s, display: 'inline-block' }} aria-hidden="true">
      <svg width={s} height={s} viewBox="0 0 50 50">
        <circle cx="25" cy="25" r="20" fill="none" stroke="#9fb7ff" strokeWidth="4" strokeLinecap="round" strokeDasharray="31.4 31.4">
          <animateTransform attributeName="transform" type="rotate" from="0 25 25" to="360 25 25" dur="0.9s" repeatCount="indefinite" />
        </circle>
      </svg>
    </div>
  )
}
