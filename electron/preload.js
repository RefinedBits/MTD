const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('mtd', {
  // window
  moveWindow:        (pos)            => ipcRenderer.send('move-window', pos),
  getWindowPos:      ()               => ipcRenderer.invoke('get-window-pos'),

  // panels
  openPanel:         (name, props)    => ipcRenderer.send('open-panel', name, props),
  closeSelf:         ()               => ipcRenderer.send('close-self'),

  // mouse passthrough (transparent areas click through)
  setMousePassthrough: (pass)         => ipcRenderer.send('set-mouse-passthrough', pass),

  // capture
  takeScreenshot:    (opts)           => ipcRenderer.invoke('take-screenshot', opts),
  getScreenSourceId: ()               => ipcRenderer.invoke('get-screen-source-id'),
  saveRecording:     (path, buf)      => ipcRenderer.invoke('save-recording', path, buf),

  // data
  loadNotes:         ()               => ipcRenderer.invoke('load-notes'),
  saveNotes:         (text)           => ipcRenderer.invoke('save-notes', text),
  loadSettings:      ()               => ipcRenderer.invoke('load-settings'),
  saveSettings:      (s)              => ipcRenderer.invoke('save-settings', s),
  pickFolder:        ()               => ipcRenderer.invoke('pick-folder'),

  // files
  openFile:          (p)              => ipcRenderer.send('open-file', p),
  openFolder:        (p)              => ipcRenderer.send('open-folder', p),
  readImage:         (p)              => ipcRenderer.invoke('read-image', p),
  fileInfo:          (p)              => ipcRenderer.invoke('file-info', p),
  deleteFile:        (p)              => ipcRenderer.invoke('delete-file', p),

  quit:              ()               => ipcRenderer.send('quit'),
})
