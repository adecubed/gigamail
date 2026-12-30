// The startup window: when GigaMail is ready, the button that opens it, and
// a new mail to us.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('startAPI', {
  ready: () => ipcRenderer.invoke('start-notes-ready'),
  open:  () => ipcRenderer.send('start-notes-open'),
  write: () => ipcRenderer.send('start-notes-write'),
});
