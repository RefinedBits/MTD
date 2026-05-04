import { useEffect, useRef, useState } from 'react'
import Panel, { Btn } from './Panel'

export default function NotesPanel() {
  const [text, setText] = useState('')
  const ref = useRef()

  useEffect(() => {
    window.mtd.loadNotes().then(setText)
    setTimeout(() => ref.current?.focus(), 60)
  }, [])

  const save = () => window.mtd.saveNotes(text)

  return (
    <Panel title="Notes">
      <textarea
        ref={ref}
        value={text}
        onChange={(e) => setText(e.target.value)}
        style={{
          flex: 1,
          background: '#0e0e0e',
          border: 'none',
          outline: 'none',
          color: '#ccc',
          resize: 'none',
          padding: '14px 18px',
          fontFamily: 'Segoe UI, system-ui, sans-serif',
          fontSize: 13,
          lineHeight: 1.6,
        }}
        placeholder="Type your notes…"
      />
      <div style={{
        padding: '10px 16px',
        display: 'flex', gap: 8, justifyContent: 'flex-end',
        borderTop: '1px solid #222',
      }}>
        <Btn onClick={() => { save(); window.mtd.closeSelf() }} primary>Save & Close</Btn>
        <Btn onClick={() => setText('')}>Clear</Btn>
      </div>
    </Panel>
  )
}
