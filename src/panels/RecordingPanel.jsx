import { useEffect, useState } from 'react'
import Panel, { Btn } from './Panel'

function formatSize(bytes) {
  if (!bytes) return ''
  if (bytes < 1024)        return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export default function RecordingPanel({ filepath }) {
  const [info,   setInfo]   = useState(null)
  const [gone,   setGone]   = useState(false)

  useEffect(() => {
    if (filepath) window.mtd.fileInfo(filepath).then(setInfo)
  }, [filepath])

  const onDelete = async () => {
    const ok = await window.mtd.deleteFile(filepath)
    if (ok) setGone(true)
  }

  return (
    <Panel title={gone ? 'Recording deleted' : 'Recording saved'}>
      <div style={{ flex: 1, padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 14,
          padding: 14, background: '#0e0e0e', borderRadius: 8,
          border: '1px solid #222',
        }}>
          <div style={{
            width: 56, height: 56, borderRadius: 8,
            background: gone ? '#222' : 'linear-gradient(135deg,#3a3a3a,#1a1a1a)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            flexShrink: 0,
          }}>
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
              {gone ? (
                <path d="M6 6l12 12M18 6L6 18" stroke="#666" strokeWidth="2" strokeLinecap="round"/>
              ) : (
                <path d="M8 5v14l11-7z" fill="#e4e4e4"/>
              )}
            </svg>
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{
              color: gone ? '#666' : '#e0e0e0', fontSize: 13, fontWeight: 500,
              textDecoration: gone ? 'line-through' : 'none',
              overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
            }}>
              {info?.name ?? '…'}
            </div>
            <div style={{ color: '#666', fontSize: 11, marginTop: 4 }}>
              {gone ? 'File removed' : (info?.size != null ? formatSize(info.size) : 'Reading…')}
            </div>
          </div>
        </div>

        <div style={{ color: '#555', fontSize: 11, wordBreak: 'break-all' }}>
          {filepath}
        </div>
      </div>

      <div style={{
        padding: '12px 16px',
        display: 'flex', gap: 8, justifyContent: 'flex-end',
        borderTop: '1px solid #222',
      }}>
        {!gone && (
          <>
            <Btn onClick={() => window.mtd.openFile(filepath)}>Play</Btn>
            <Btn onClick={() => window.mtd.openFolder(filepath)}>Open folder</Btn>
            <Btn onClick={onDelete} style={{ color: '#d66', borderColor: '#3a2222' }}>Delete</Btn>
          </>
        )}
        <Btn onClick={() => window.mtd.closeSelf()} primary>Close</Btn>
      </div>
    </Panel>
  )
}
