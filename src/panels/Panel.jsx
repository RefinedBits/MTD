import { useEffect } from 'react'
import { motion } from 'framer-motion'

const BOX = {
  width: '100%',
  height: '100%',
  background: '#141414',
  border: '1px solid #2a2a2a',
  borderRadius: 12,
  boxShadow: '0 24px 64px rgba(0,0,0,0.7)',
  color: '#d0d0d0',
  fontFamily: 'Segoe UI, system-ui, sans-serif',
  fontSize: 13,
  display: 'flex',
  flexDirection: 'column',
  overflow: 'hidden',
  WebkitAppRegion: 'no-drag',
}

const HEADER_DRAG = { WebkitAppRegion: 'drag' }

export default function Panel({ children, title }) {
  // Esc closes
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') window.mtd.closeSelf() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.94, y: 8 }}
      animate={{ opacity: 1, scale: 1,    y: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 30 }}
      style={BOX}
    >
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '12px 16px 10px',
        borderBottom: '1px solid #222',
        ...HEADER_DRAG,
      }}>
        <span style={{ fontWeight: 600, fontSize: 13, color: '#e0e0e0' }}>{title}</span>
        <button
          onClick={() => window.mtd.closeSelf()}
          style={{
            background: 'none', border: 'none', color: '#777',
            fontSize: 18, cursor: 'pointer', lineHeight: 1, padding: '0 4px',
            WebkitAppRegion: 'no-drag',
          }}
        >×</button>
      </div>
      {children}
    </motion.div>
  )
}

export function Btn({ children, onClick, primary, style = {} }) {
  return (
    <button onClick={onClick} style={{
      background: primary ? '#3a3a3a' : '#1f1f1f',
      border: '1px solid #333',
      color: primary ? '#fff' : '#aaa',
      borderRadius: 6, padding: '6px 14px',
      fontSize: 12, cursor: 'pointer',
      ...style,
    }}>
      {children}
    </button>
  )
}
