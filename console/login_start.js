// login_start.js — the watcher starts when the user logs in to the computer.
//
// The watcher is the process that reads the mail, applies the rules and
// fills the local archive. It used to start only when the console was
// opened: a computer switched on in the morning answered nothing until
// someone opened GigaMail. Now the operating system starts the app at
// login with ARG; with ARG the app opens no window: it asks the backend
// code to start the watcher if one is due (rules or archive active, and
// not stopped by the user: `gigamail watch-ensure`) and quits.
//
// How each system is told:
//   Windows  the app's login item (the per-user Run key), with ARG
//   macOS    a LaunchAgent in ~/Library/LaunchAgents (a login item there
//            cannot carry arguments and would open the window)
//   Linux    a .desktop file in ~/.config/autostart
//
// On by default; the switch is in Automations, next to the watcher. The
// choice lives in <dataRoot>/login_start.json. Everything here takes what
// it touches as arguments: tests/login_start.test.js.
'use strict';

const path = require('path');

const ARG = '--watch-at-login';
const MAC_LABEL = 'com.adecubed.gigamail.watch';
const LINUX_FILE = 'gigamail-watch.desktop';

/** True when this process was started at login to start the watcher. */
function isLoginStart(argv) {
  return Array.isArray(argv) && argv.includes(ARG);
}

function settingsFile(dataRoot) {
  return path.join(dataRoot, 'login_start.json');
}

/** { enabled, noticed }: on unless the user switched it off; noticed once
 *  the console has told the user about it. A missing or broken file is
 *  the default, never an error. */
function readSettings(fs, dataRoot) {
  try {
    const saved = JSON.parse(fs.readFileSync(settingsFile(dataRoot), 'utf-8'));
    return { enabled: saved.enabled !== false, noticed: saved.noticed === true };
  } catch (_) {
    return { enabled: true, noticed: false };
  }
}

function writeSettings(fs, dataRoot, settings) {
  const clean = { enabled: settings.enabled !== false, noticed: settings.noticed === true };
  fs.mkdirSync(dataRoot, { recursive: true });
  fs.writeFileSync(settingsFile(dataRoot), JSON.stringify(clean), { mode: 0o600 });
  return clean;
}

function macPlistPath(home) {
  return path.join(home, 'Library', 'LaunchAgents', `${MAC_LABEL}.plist`);
}

function xml(text) {
  return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function macPlist(exe) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${MAC_LABEL}</string>
  <key>ProgramArguments</key>
  <array><string>${xml(exe)}</string><string>${ARG}</string></array>
  <key>RunAtLoad</key><true/>
  <key>ProcessType</key><string>Background</string>
</dict>
</plist>
`;
}

function linuxDesktopPath(home, env = {}) {
  const config = env.XDG_CONFIG_HOME || path.join(home, '.config');
  return path.join(config, 'autostart', LINUX_FILE);
}

/** One argument of a .desktop Exec line: quoted, with the characters the
 *  specification reserves inside quotes escaped, and % doubled. */
function desktopArg(text) {
  return `"${String(text).replace(/(["`$\\])/g, '\\$1').replace(/%/g, '%%')}"`;
}

function linuxDesktop(exe) {
  return `[Desktop Entry]
Type=Application
Name=GigaMail watcher
Comment=Starts the GigaMail watcher at login; opens no window
Exec=${desktopArg(exe)} ${ARG}
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true
`;
}

/** Tell the operating system to start (or to stop starting) the app at
 *  login with ARG. exe is what to start: the installed app, or on Linux
 *  the AppImage file. Returns { ok, how } or { ok: false, error }: never
 *  throws, the console opens whether or not this worked. */
function apply({ enabled, platform, app, fs, home, env = {}, exe }) {
  try {
    if (platform === 'win32') {
      app.setLoginItemSettings({ openAtLogin: !!enabled, args: [ARG] });
      return { ok: true, how: 'login item' };
    }
    const file = platform === 'darwin' ? macPlistPath(home)
      : platform === 'linux' ? linuxDesktopPath(home, env) : null;
    if (!file) return { ok: false, error: `not supported on ${platform}` };
    if (!enabled) {
      if (fs.existsSync(file)) fs.unlinkSync(file);
      return { ok: true, how: file };
    }
    const text = platform === 'darwin' ? macPlist(exe) : linuxDesktop(exe);
    let current = null;
    try { current = fs.readFileSync(file, 'utf-8'); } catch (_) { /* not there yet */ }
    if (current !== text) {
      fs.mkdirSync(path.dirname(file), { recursive: true });
      fs.writeFileSync(file, text);
    }
    return { ok: true, how: file };
  } catch (e) {
    return { ok: false, error: e.message };
  }
}

module.exports = {
  ARG, MAC_LABEL, isLoginStart, readSettings, writeSettings, settingsFile,
  macPlistPath, macPlist, linuxDesktopPath, linuxDesktop, desktopArg, apply,
};
