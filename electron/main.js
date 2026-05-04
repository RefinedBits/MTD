const { app, BrowserWindow, ipcMain, screen, desktopCapturer, clipboard, shell, dialog, globalShortcut } = require('electron')
const path = require('path')
const fs = require('fs')
const os = require('os')

const isDev = process.env.NODE_ENV === 'development' || !app.isPackaged

const DOT_SIZE = 420
let dotWin
const panelWindows = new Map() // name -> BrowserWindow

const settingsPath = path.join(os.homedir(), '.mtd_settings.json')

function readSettings() {
  try { return JSON.parse(fs.readFileSync(settingsPath, 'utf8')) } catch { return {} }
}

function writeSettings(patch) {
  const merged = { ...readSettings(), ...patch }
  fs.writeFileSync(settingsPath, JSON.stringify(merged, null, 2))
  return merged
}

// Pick an initial dot position: saved if still on a visible display, else right-middle of primary.
function initialDotPos() {
  const s = readSettings()
  if (typeof s.winX === 'number' && typeof s.winY === 'number') {
    const cx = s.winX + DOT_SIZE / 2
    const cy = s.winY + DOT_SIZE / 2
    const onScreen = screen.getAllDisplays().some((d) => {
      const a = d.workArea
      return cx >= a.x && cx < a.x + a.width && cy >= a.y && cy < a.y + a.height
    })
    if (onScreen) return { x: s.winX, y: s.winY }
  }
  const wa = screen.getPrimaryDisplay().workArea
  return {
    x: Math.round(wa.x + wa.width  - DOT_SIZE - 60),
    y: Math.round(wa.y + (wa.height - DOT_SIZE) / 2),
  }
}

// ── Floating dot window ────────────────────────────────────────────────────────
function createDotWindow() {
  const { x, y } = initialDotPos()

  dotWin = new BrowserWindow({
    width: DOT_SIZE,
    height: DOT_SIZE,
    x, y,
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    hasShadow: false,
    focusable: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  dotWin.setAlwaysOnTop(true, 'screen-saver')
  dotWin.setIgnoreMouseEvents(true, { forward: true })  // pass clicks through transparent areas

  loadRoute(dotWin, '')

  dotWin.on('close', (e) => e.preventDefault())

  dotWin.webContents.on('render-process-gone', (_e, d) =>
    console.error('[MTD] renderer crashed:', d.reason, d.exitCode))

  dotWin.webContents.on('did-fail-load', () => {
    setTimeout(() => loadRoute(dotWin, ''), 1000)
  })
}

// ── Panel windows (centered on screen) ─────────────────────────────────────────
const PANEL_SIZES = {
  settings:  { width: 460, height: 340 },
  notes:     { width: 540, height: 480 },
  preview:   { width: 600, height: 520 },
  recording: { width: 480, height: 320 },
}

// Find the display the dot is currently on (multi-monitor aware)
function dotDisplay() {
  if (!dotWin || dotWin.isDestroyed()) return screen.getPrimaryDisplay()
  return screen.getDisplayMatching(dotWin.getBounds())
}

function openPanel(name, props = {}) {
  const existing = panelWindows.get(name)
  if (existing && !existing.isDestroyed()) {
    existing.focus()
    return
  }

  const { width, height } = PANEL_SIZES[name] ?? { width: 480, height: 360 }
  const wa = dotDisplay().workArea

  const win = new BrowserWindow({
    width, height,
    x: Math.round(wa.x + (wa.width  - width)  / 2),
    y: Math.round(wa.y + (wa.height - height) / 2),
    transparent: true,
    frame: false,
    alwaysOnTop: true,
    skipTaskbar: true,
    resizable: false,
    hasShadow: false,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })

  panelWindows.set(name, win)
  loadRoute(win, name, props)

  win.once('ready-to-show', () => win.show())
  win.on('closed', () => panelWindows.delete(name))
}

function loadRoute(win, panel, props = {}) {
  const params = new URLSearchParams({ panel, ...props })
  if (isDev) {
    win.loadURL(`http://localhost:5173/?${params.toString()}`)
  } else {
    win.loadFile(path.join(__dirname, '../dist/index.html'), { search: params.toString() })
  }
}

app.whenReady().then(() => {
  createDotWindow()
  // Global hotkey: Ctrl+Shift+M to toggle dot visibility
  globalShortcut.register('CommandOrControl+Shift+M', () => {
    if (!dotWin || dotWin.isDestroyed()) return
    if (dotWin.isVisible()) dotWin.hide()
    else { dotWin.show(); dotWin.setAlwaysOnTop(true, 'screen-saver') }
  })
})
app.on('will-quit', () => globalShortcut.unregisterAll())
app.on('window-all-closed', () => { /* never auto-quit */ })

// ── Dot dragging ───────────────────────────────────────────────────────────────
let savePosTimer = null
ipcMain.on('move-window', (_e, { x, y }) => {
  // Keep the dot's CENTER inside some display — at most half the dot can leave
  const cx = x + DOT_SIZE / 2
  const cy = y + DOT_SIZE / 2
  const wa = screen.getDisplayNearestPoint({ x: cx, y: cy }).workArea

  const clampedCx = Math.max(wa.x, Math.min(wa.x + wa.width  - 1, cx))
  const clampedCy = Math.max(wa.y, Math.min(wa.y + wa.height - 1, cy))

  const finalX = Math.round(clampedCx - DOT_SIZE / 2)
  const finalY = Math.round(clampedCy - DOT_SIZE / 2)
  dotWin.setPosition(finalX, finalY)

  // Debounced persist (250ms after the last move)
  clearTimeout(savePosTimer)
  savePosTimer = setTimeout(() => writeSettings({ winX: finalX, winY: finalY }), 250)
})

ipcMain.handle('get-window-pos', () => {
  const b  = dotWin.getBounds()
  const wa = screen.getDisplayMatching(b).workArea
  return {
    x: b.x, y: b.y,
    screenX: wa.x, screenY: wa.y,
    screenW: wa.width, screenH: wa.height,
  }
})

// ── Panel control ──────────────────────────────────────────────────────────────
ipcMain.on('open-panel', (_e, name, props) => openPanel(name, props))

ipcMain.on('close-self', (e) => {
  const w = BrowserWindow.fromWebContents(e.sender)
  if (w && w !== dotWin) w.close()
})

// Renderer toggles whether the dot window captures clicks or passes them through
ipcMain.on('set-mouse-passthrough', (_e, pass) => {
  if (!dotWin || dotWin.isDestroyed()) return
  if (pass) dotWin.setIgnoreMouseEvents(true, { forward: true })
  else      dotWin.setIgnoreMouseEvents(false)
})

// ── Screenshot ─────────────────────────────────────────────────────────────────
ipcMain.handle('take-screenshot', async (_e, { savePath, autoSave, autoCopy }) => {
  dotWin.hide()
  await new Promise(r => setTimeout(r, 180))

  const sources = await desktopCapturer.getSources({
    types: ['screen'],
    thumbnailSize: screen.getPrimaryDisplay().size,
  })
  dotWin.show()

  const img = sources[0]?.thumbnail
  if (!img) return { ok: false }

  let filepath = null
  if (autoSave) {
    const dir = savePath || path.join(os.homedir(), 'Pictures', 'MTD')
    fs.mkdirSync(dir, { recursive: true })
    const ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)
    filepath = path.join(dir, `screenshot_${ts}.png`)
    fs.writeFileSync(filepath, img.toPNG())
  }

  if (autoCopy) clipboard.writeImage(img)

  return { ok: true, filepath }
})

// ── Recording ──────────────────────────────────────────────────────────────────
ipcMain.handle('get-screen-source-id', async () => {
  const sources = await desktopCapturer.getSources({ types: ['screen'] })
  return sources[0]?.id
})

ipcMain.handle('save-recording', async (_e, savePath, buffer) => {
  const dir = savePath || path.join(os.homedir(), 'Videos', 'MTD')
  fs.mkdirSync(dir, { recursive: true })
  const ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)
  const filepath = path.join(dir, `recording_${ts}.webm`)
  fs.writeFileSync(filepath, Buffer.from(buffer))
  return filepath
})

// ── Notes ──────────────────────────────────────────────────────────────────────
const notesPath = path.join(os.homedir(), '.mtd_notes.txt')
ipcMain.handle('load-notes', () => {
  try { return fs.readFileSync(notesPath, 'utf8') } catch { return '' }
})
ipcMain.handle('save-notes', (_e, text) => fs.writeFileSync(notesPath, text, 'utf8'))

// ── Settings ───────────────────────────────────────────────────────────────────
const defaultSettings = {
  savePath: path.join(os.homedir(), 'Pictures', 'MTD'),
  autoSave: true,
  autoCopy: true,
  openAfterScreenshot: false,
}

ipcMain.handle('load-settings', () => ({ ...defaultSettings, ...readSettings() }))
ipcMain.handle('save-settings', (_e, s) => { writeSettings(s) })

ipcMain.handle('pick-folder', async () => {
  const r = await dialog.showOpenDialog({ properties: ['openDirectory'] })
  return r.canceled ? null : r.filePaths[0]
})

// ── File ops ───────────────────────────────────────────────────────────────────
ipcMain.on('open-file',   (_e, p) => shell.openPath(p))
ipcMain.on('open-folder', (_e, p) => shell.openPath(path.dirname(p)))

ipcMain.handle('read-image', (_e, p) => {
  const ext = path.extname(p).slice(1).toLowerCase() || 'png'
  return `data:image/${ext};base64,${fs.readFileSync(p).toString('base64')}`
})

ipcMain.handle('file-info', (_e, p) => {
  try {
    const st = fs.statSync(p)
    return { size: st.size, name: path.basename(p), exists: true }
  } catch {
    return { exists: false }
  }
})

ipcMain.handle('delete-file', (_e, p) => {
  try { fs.unlinkSync(p); return true } catch { return false }
})

// ── Quit ───────────────────────────────────────────────────────────────────────
ipcMain.on('quit', () => {
  for (const w of panelWindows.values()) if (!w.isDestroyed()) w.destroy()
  if (dotWin) dotWin.destroy()
  app.quit()
})
