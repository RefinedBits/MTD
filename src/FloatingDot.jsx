import { useState, useRef, useEffect, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'

const DOT_R    = 26
const NODE_R   = 22
const ORBIT_R  = 88
const WIN_SIZE = 420
const CENTER   = WIN_SIZE / 2

const ITEMS = [
  { id: 'screenshot', icon: '⊙', label: 'Shot'   },
  { id: 'record',     icon: '●', label: 'Record' },
  { id: 'notes',      icon: '≡', label: 'Notes'  },
  { id: 'settings',   icon: '⚙', label: 'Config' },
  { id: 'quit',       icon: '×', label: 'Quit'   },
]

// Edge-aware: scan all 360° to find the longest contiguous arc where the
// node would still fit on-screen, then distribute nodes evenly within it.
// Coordinates are in the virtual desktop space (multi-monitor safe).
function computeAngles(wx, wy, screenX, screenY, screenW, screenH) {
  const cx = wx + CENTER
  const cy = wy + CENTER
  const margin = NODE_R + 12

  const valid = new Array(360)
  for (let d = 0; d < 360; d++) {
    const r  = (d * Math.PI) / 180
    const nx = cx + ORBIT_R * Math.cos(r)
    const ny = cy + ORBIT_R * Math.sin(r)
    valid[d] = nx >= screenX + margin && nx <= screenX + screenW - margin
            && ny >= screenY + margin && ny <= screenY + screenH - margin
  }

  // Find longest contiguous run of `true` (with circular wrap).
  let bestStart = 0, bestLen = 0
  let curStart = -1, curLen = 0
  const N = 720 // double the array so wrap-around runs are captured
  for (let i = 0; i < N; i++) {
    if (valid[i % 360]) {
      if (curStart === -1) curStart = i
      curLen++
      if (curLen > bestLen && curLen <= 360) {
        bestLen = curLen
        bestStart = curStart
      }
    } else {
      curStart = -1
      curLen = 0
    }
  }

  // Cap arc width for visual consistency
  const arcLen = Math.min(bestLen, 170)
  const start  = bestStart + (bestLen - arcLen) / 2
  const step   = arcLen / (ITEMS.length - 1)
  return ITEMS.map((_, i) => start + i * step)
}

const polar = (deg, r = ORBIT_R) => {
  const rad = (deg * Math.PI) / 180
  return { x: Math.cos(rad) * r, y: Math.sin(rad) * r }
}

// ── Single node ───────────────────────────────────────────────────────────────
function Node({ item, angle, expanded, onAction, hovered, onHover, onLeave, index }) {
  const { x: tx, y: ty } = polar(angle)

  const expandT = {
    type: 'spring', stiffness: 520, damping: 18, mass: 0.7,
    delay: index * 0.045,
  }
  const collapseT = {
    type: 'spring', stiffness: 600, damping: 28, mass: 0.5,
    delay: (ITEMS.length - 1 - index) * 0.025,
  }

  return (
    <motion.div
      initial={false}
      animate={{
        x: expanded ? tx : 0,
        y: expanded ? ty : 0,
        scale:   expanded ? 1 : 0,
        opacity: expanded ? 1 : 0,
      }}
      transition={expanded ? expandT : collapseT}
      style={{
        position: 'absolute',
        left: CENTER - NODE_R, top: CENTER - NODE_R,
        width: NODE_R * 2, height: NODE_R * 2,
        cursor: 'pointer', userSelect: 'none',
      }}
      onMouseEnter={onHover}
      onMouseLeave={onLeave}
      onMouseDown={(e) => e.stopPropagation()}
      onClick={(e) => { e.stopPropagation(); onAction(item.id) }}
    >
      <motion.div
        animate={{
          background: hovered
            ? 'radial-gradient(circle, #ffffff 0%, #d8d8d8 100%)'
            : 'radial-gradient(circle, #e4e4e4 0%, #b0b0b0 100%)',
          boxShadow: hovered
            ? '0 0 22px rgba(255,255,255,0.55), 0 4px 14px rgba(0,0,0,0.45)'
            : '0 0 10px rgba(255,255,255,0.12), 0 2px 8px rgba(0,0,0,0.38)',
        }}
        transition={{ duration: 0.15 }}
        style={{
          width: '100%', height: '100%', borderRadius: '50%',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 15, color: '#1a1a1a', fontWeight: 600,
        }}
      >
        {item.icon}
      </motion.div>

      <AnimatePresence>
        {hovered && (
          <motion.div
            initial={{ opacity: 0, y: 5 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{    opacity: 0, y: 5 }}
            transition={{ duration: 0.1 }}
            style={{
              position: 'absolute', top: NODE_R * 2 + 6, left: '50%',
              transform: 'translateX(-50%)',
              background: 'rgba(15,15,15,0.92)', color: '#ddd',
              fontSize: 10, padding: '2px 8px', borderRadius: 4,
              whiteSpace: 'nowrap', pointerEvents: 'none',
              letterSpacing: 0.3,
            }}
          >
            {item.label}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  )
}

// ── FloatingDot ────────────────────────────────────────────────────────────────
export default function FloatingDot() {
  const [expanded,    setExpanded]    = useState(false)
  const [hoveredNode, setHoveredNode] = useState(null)
  const [recording,   setRecording]   = useState(false)
  const [recTime,     setRecTime]     = useState(0)
  const [angles,      setAngles]      = useState(() => ITEMS.map((_, i) => -160 + i * 40))
  const [centerIcon,  setCenterIcon]  = useState('menu')

  const dragRef     = useRef({})
  const recTimerRef = useRef(null)
  const recorderRef = useRef(null)
  const chunksRef   = useRef([])
  const flashRef    = useRef(null)

  const refreshAngles = useCallback(async () => {
    const p = await window.mtd.getWindowPos()
    setAngles(computeAngles(p.x, p.y, p.screenX, p.screenY, p.screenW, p.screenH))
  }, [])

  useEffect(() => { refreshAngles() }, [refreshAngles])

  // ── Mouse passthrough: only capture clicks over dot/expanded nodes ─────────
  const expandedRef = useRef(expanded)
  const anglesRef   = useRef(angles)
  useEffect(() => { expandedRef.current = expanded }, [expanded])
  useEffect(() => { anglesRef.current   = angles   }, [angles])

  useEffect(() => {
    const passing = { current: true }
    const onMove = (e) => {
      if (dragRef.current.dragging) return
      const x = e.clientX, y = e.clientY

      const inDot = Math.hypot(x - CENTER, y - CENTER) <= DOT_R + 5

      let inNode = false
      if (expandedRef.current) {
        for (let i = 0; i < ITEMS.length; i++) {
          const a  = (anglesRef.current[i] * Math.PI) / 180
          const nx = CENTER + ORBIT_R * Math.cos(a)
          const ny = CENTER + ORBIT_R * Math.sin(a)
          if (Math.hypot(x - nx, y - ny) <= NODE_R + 5) { inNode = true; break }
        }
      }

      const shouldPass = !(inDot || inNode)
      if (shouldPass !== passing.current) {
        passing.current = shouldPass
        window.mtd.setMousePassthrough(shouldPass)
      }
    }
    window.addEventListener('mousemove', onMove)
    return () => window.removeEventListener('mousemove', onMove)
  }, [])

  const flash = useCallback((icon, ms = 700) => {
    setCenterIcon(icon)
    clearTimeout(flashRef.current)
    flashRef.current = setTimeout(() => setCenterIcon('menu'), ms)
  }, [])

  // ── Drag (window-level mousemove/up so it doesn't lose events) ─────────────
  const onDotMouseDown = useCallback(async (e) => {
    if (e.button !== 0) return
    e.preventDefault()
    const { x, y } = await window.mtd.getWindowPos()
    dragRef.current = { dragging: false, sx: e.screenX, sy: e.screenY, wx: x, wy: y }

    const onMove = (ev) => {
      const d = dragRef.current
      if (d.sx === undefined) return
      const dx = ev.screenX - d.sx
      const dy = ev.screenY - d.sy
      if (!d.dragging && (Math.abs(dx) > 3 || Math.abs(dy) > 3)) d.dragging = true
      if (!d.dragging) return
      window.mtd.moveWindow({ x: d.wx + dx, y: d.wy + dy })
    }
    const onUp = async (ev) => {
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup',   onUp)
      const d = dragRef.current
      dragRef.current = {}
      if (d.dragging) {
        await refreshAngles()
      } else if (ev.button === 0) {
        setExpanded(prev => !prev)
      }
    }
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup',   onUp)
  }, [refreshAngles])

  // ── Actions ────────────────────────────────────────────────────────────────
  const handleAction = useCallback(async (id) => {
    setExpanded(false)

    if (id === 'quit')     return window.mtd.quit()
    if (id === 'notes')    return window.mtd.openPanel('notes')
    if (id === 'settings') return window.mtd.openPanel('settings')

    if (id === 'screenshot') {
      flash('camera')
      const settings = await window.mtd.loadSettings()
      const r = await window.mtd.takeScreenshot({
        savePath: settings.savePath,
        autoSave: settings.autoSave,
        autoCopy: settings.autoCopy,
      })
      if (r.ok && r.filepath) window.mtd.openPanel('preview', { filepath: r.filepath })
      return
    }

    if (id === 'record') {
      if (!recording) startRecording()
      else            stopRecording()
    }
  }, [recording, flash])

  // ── Recording ──────────────────────────────────────────────────────────────
  const startRecording = useCallback(async () => {
    try {
      const sourceId = await window.mtd.getScreenSourceId()
      const stream   = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: {
          mandatory: {
            chromeMediaSource: 'desktop',
            chromeMediaSourceId: sourceId,
          },
        },
      })
      chunksRef.current = []
      const mr = new MediaRecorder(stream, { mimeType: 'video/webm;codecs=vp9' })
      mr.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data) }
      mr.start(200)
      recorderRef.current = { mr, stream }

      setRecording(true)
      setRecTime(0)
      setCenterIcon('record')
      recTimerRef.current = setInterval(() => setRecTime(t => t + 1), 1000)
    } catch (err) {
      console.error('Recording failed:', err)
    }
  }, [])

  const stopRecording = useCallback(async () => {
    clearInterval(recTimerRef.current)
    setRecording(false)
    setCenterIcon('menu')

    const { mr, stream } = recorderRef.current ?? {}
    if (!mr) return

    mr.onstop = async () => {
      const blob     = new Blob(chunksRef.current, { type: 'video/webm' })
      const buffer   = new Uint8Array(await blob.arrayBuffer())
      const settings = await window.mtd.loadSettings()
      const filepath = await window.mtd.saveRecording(settings.savePath, buffer)
      if (filepath) window.mtd.openPanel('recording', { filepath })
    }
    mr.stop()
    stream.getTracks().forEach(t => t.stop())
    recorderRef.current = null
  }, [])

  // ── Render ─────────────────────────────────────────────────────────────────
  const dotScale = expanded ? 0.88 : 1
  const dotGlow  = recording
    ? '0 0 24px rgba(220,50,50,0.7), 0 0 8px rgba(220,50,50,0.4)'
    : expanded
    ? '0 0 28px rgba(255,255,255,0.25), 0 4px 16px rgba(0,0,0,0.5)'
    : '0 0 18px rgba(255,255,255,0.15), 0 2px 10px rgba(0,0,0,0.45)'

  return (
    <div style={{ width: WIN_SIZE, height: WIN_SIZE, position: 'relative' }}>
      {ITEMS.map((item, i) => (
        <Node
          key={item.id}
          item={item}
          angle={angles[i]}
          index={i}
          expanded={expanded}
          onAction={handleAction}
          hovered={hoveredNode === item.id}
          onHover={() => setHoveredNode(item.id)}
          onLeave={() => setHoveredNode(null)}
        />
      ))}

      <motion.div
        onMouseDown={onDotMouseDown}
        animate={{ scale: dotScale }}
        transition={{ type: 'spring', stiffness: 400, damping: 25 }}
        style={{
          position: 'absolute',
          left: CENTER - DOT_R, top: CENTER - DOT_R,
          width: DOT_R * 2, height: DOT_R * 2,
          borderRadius: '50%',
          background: recording
            ? 'radial-gradient(circle, #ff6666 0%, #cc2222 100%)'
            : 'radial-gradient(circle, #f0f0f0 0%, #c0c0c0 100%)',
          boxShadow: dotGlow,
          cursor: 'grab',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 13, color: '#1a1a1a', fontWeight: 700,
          userSelect: 'none', zIndex: 10,
        }}
      >
        {centerIcon === 'menu'   && <MenuIcon />}
        {centerIcon === 'camera' && '◎'}
        {centerIcon === 'record' && <RecordIcon pulse={recording} />}
      </motion.div>

      <AnimatePresence>
        {recording && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{    opacity: 0, y: -4 }}
            style={{
              position: 'absolute', left: '50%', top: CENTER + DOT_R + 10,
              transform: 'translateX(-50%)',
              fontSize: 11, color: '#aaa', letterSpacing: 1,
              fontFamily: 'monospace', pointerEvents: 'none',
            }}
          >
            {String(Math.floor(recTime / 60)).padStart(2, '0')}:{String(recTime % 60).padStart(2, '0')}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

function MenuIcon() {
  return (
    <svg width="14" height="10" viewBox="0 0 14 10" fill="none">
      <rect y="0" width="14" height="1.8" rx="0.9" fill="#1a1a1a"/>
      <rect y="4" width="14" height="1.8" rx="0.9" fill="#1a1a1a"/>
      <rect y="8" width="14" height="1.8" rx="0.9" fill="#1a1a1a"/>
    </svg>
  )
}

function RecordIcon({ pulse }) {
  return (
    <motion.div
      animate={{ opacity: pulse ? [1, 0.3, 1] : 1 }}
      transition={{ duration: 0.9, repeat: Infinity, ease: 'easeInOut' }}
      style={{ width: 10, height: 10, borderRadius: '50%', background: '#fff' }}
    />
  )
}
