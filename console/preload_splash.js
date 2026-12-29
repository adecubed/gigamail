// The startup window: when GigaMail is ready, and the button that opens it.
const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('startAPI', {
  ready: () => ipcRenderer.invoke('start-notes-ready'),
  open:  () => ipcRenderer.send('start-notes-open'),
});
