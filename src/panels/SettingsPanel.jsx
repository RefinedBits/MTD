import { useEffect, useState } from 'react'
import Panel, { Btn } from './Panel'

const ROW   = { display: 'flex', alignItems: 'center', padding: '10px 18px', gap: 12 }
const LBL   = { flex: 1, color: '#aaa', fontSize: 12 }
const INPUT = {
  background: '#1e1e1e', border: '1px solid #333', borderRadius: 5,
  color: '#d0d0d0', padding: '6px 10px', fontSize: 12, outline: 'none',
  flex: 1, minWidth: 0,
}

function Toggle({ checked, onChange }) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      style={{
        width: 38, height: 22, borderRadius: 11,
        background: checked ? '#5a8dd6' : '#2a2a2a',
        border: '1px solid #444',
        position: 'relative', cursor: 'pointer',
        transition: 'background 0.15s',
        padding: 0,
      }}
    >
      <div style={{
        position: 'absolute', top: 2,
        left: checked ? 18 : 2,
        width: 16, height: 16, borderRadius: '50%',
        background: '#f0f0f0',
        transition: 'left 0.18s ease-out',
      }} />
    </button>
  )
}

export default function SettingsPanel() {
  const [s, setS] = useState(null)

  useEffect(() => { window.mtd.loadSettings().then(setS) }, [])

  if (!s) return <Panel title="Settings"><div style={{ flex: 1 }} /></Panel>

  const set = (k, v) => setS(p => ({ ...p, [k]: v }))

  const browse = async () => {
    const folder = await window.mtd.pickFolder()
    if (folder) set('savePath', folder)
  }

  const save = async () => {
    await window.mtd.saveSettings(s)
    window.mtd.closeSelf()
  }

  return (
    <Panel title="Settings">
      <div style={{ flex: 1, paddingTop: 6 }}>
        <div style={ROW}>
          <span style={{ ...LBL, flex: 'none', width: 90 }}>Save path</span>
          <input
            value={s.savePath}
            onChange={(e) => set('savePath', e.target.value)}
            style={INPUT}
          />
          <Btn onClick={browse} style={{ padding: '5px 10px' }}>Browse</Btn>
        </div>

        <div style={{ height: 1, background: '#1e1e1e', margin: '6px 18px' }} />

        {[
          ['Auto save to disk',      'autoSave'],
          ['Auto copy to clipboard', 'autoCopy'],
          ['Open after screenshot',  'openAfterScreenshot'],
        ].map(([label, key]) => (
          <div key={key} style={ROW}>
            <span style={LBL}>{label}</span>
            <Toggle checked={!!s[key]} onChange={(v) => set(key, v)} />
          </div>
        ))}
      </div>

      <div style={{
        padding: '12px 16px',
        display: 'flex', alignItems: 'center', gap: 8,
        borderTop: '1px solid #222',
      }}>
        <span style={{ flex: 1, color: '#555', fontSize: 11 }}>
          Ctrl+Shift+M to hide/show the dot
        </span>
        <Btn onClick={() => window.mtd.closeSelf()}>Cancel</Btn>
        <Btn onClick={save} primary>Save</Btn>
      </div>
    </Panel>
  )
}
