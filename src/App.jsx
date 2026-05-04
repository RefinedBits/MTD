import FloatingDot     from './FloatingDot'
import NotesPanel      from './panels/NotesPanel'
import SettingsPanel   from './panels/SettingsPanel'
import PreviewPanel    from './panels/PreviewPanel'
import RecordingPanel  from './panels/RecordingPanel'

const params = new URLSearchParams(window.location.search)
const panel  = params.get('panel')

export default function App() {
  if (panel === 'notes')     return <NotesPanel />
  if (panel === 'settings')  return <SettingsPanel />
  if (panel === 'preview')   return <PreviewPanel   filepath={params.get('filepath')} />
  if (panel === 'recording') return <RecordingPanel filepath={params.get('filepath')} />
  return <FloatingDot />
}
