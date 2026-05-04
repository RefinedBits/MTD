import { useEffect, useState } from 'react'
import Panel, { Btn } from './Panel'

export default function PreviewPanel({ filepath }) {
  const [src, setSrc] = useState('')

  useEffect(() => {
    if (filepath) window.mtd.readImage(filepath).then(setSrc)
  }, [filepath])

  return (
    <Panel title="Screenshot saved">
      <div style={{ flex: 1, padding: '14px 18px', display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        <div style={{
          flex: 1, minHeight: 0,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          background: '#0a0a0a', borderRadius: 6, overflow: 'hidden',
        }}>
          {src && (
            <img
              src={src}
              alt="screenshot"
              style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain' }}
            />
          )}
        </div>
        <div style={{ color: '#555', fontSize: 11, marginTop: 8, wordBreak: 'break-all' }}>
          {filepath}
        </div>
      </div>
      <div style={{
        padding: '10px 16px',
        display: 'flex', gap: 8, justifyContent: 'flex-end',
        borderTop: '1px solid #222',
      }}>
        <Btn onClick={() => window.mtd.openFile(filepath)}>Open file</Btn>
        <Btn onClick={() => window.mtd.openFolder(filepath)}>Open folder</Btn>
        <Btn onClick={() => window.mtd.closeSelf()} primary>Close</Btn>
      </div>
    </Panel>
  )
}
