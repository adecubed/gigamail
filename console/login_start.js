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
// choice lives in <dataRoot>/login_start.json.
//
// The entry is written when the app first registers it and when the user
// flips the switch, not at every start: someone who switched it off in
// the system's own settings (Task Manager's startup apps, a desktop's
// autostart panel) or deleted it must not find it back on at the next
// opening of GigaMail. What the console shows is what the system has,
// read back (status), not what was asked for.
//
// Everything here takes what it touches as arguments:
// tests/login_start.test.js.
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

/** { enabled, noticed, registered }: enabled unless the user switched it
 *  off in the console; noticed once the console has told the user about
 *  it; registered once the entry has been written for this user (after
 *  that, its absence is the user's doing). A missing or broken file is
 *  the default, never an error. */
function readSettings(fs, dataRoot) {
  try {
    const saved = JSON.parse(fs.readFileSync(settingsFile(dataRoot), 'utf-8'));
    return { enabled: saved.enabled !== false, noticed: saved.noticed === true,
      registered: saved.registered === true };
  } catch (_) {
    return { enabled: true, noticed: false, registered: false };
  }
}

function writeSettings(fs, dataRoot, settings) {
  const clean = { enabled: settings.enabled !== false, noticed: settings.noticed === true,
    registered: settings.registered === true };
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

function entryFile({ platform, home, env = {} }) {
  return platform === 'darwin' ? macPlistPath(home)
    : platform === 'linux' ? linuxDesktopPath(home, env) : null;
}

/** A desktop's autostart panel switches an entry off by adding one of
 *  these to it, not by deleting it. */
function linuxSwitchedOff(text) {
  return /^\s*Hidden\s*=\s*true\s*$/mi.test(text)
    || /^\s*X-GNOME-Autostart-enabled\s*=\s*false\s*$/mi.test(text);
}

/** What the system has now: 'on' (it will start the app at login),
 *  'off' (no entry), 'off_by_system' (there is an entry, switched off in
 *  the system's own settings), or 'unknown' when it cannot be read.
 *  macOS: a LaunchAgent switched off in System Settings keeps its file
 *  and cannot be told from one that is on. */
function status({ platform, app, fs, home, env = {} }) {
  try {
    if (platform === 'win32') {
      const item = app.getLoginItemSettings({ args: [ARG] });
      if (!item.openAtLogin) return 'off';
      return item.executableWillLaunchAtLogin === false ? 'off_by_system' : 'on';
    }
    const file = entryFile({ platform, home, env });
    if (!file) return 'unknown';
    if (!fs.existsSync(file)) return 'off';
    if (platform === 'linux' && linuxSwitchedOff(fs.readFileSync(file, 'utf-8'))) return 'off_by_system';
    return 'on';
  } catch (_) {
    return 'unknown';
  }
}

/** At every start of the console: bring the system in line with the
 *  saved choice, without undoing what the user did in the system's own
 *  settings. Returns { settings, applied } where applied is apply()'s
 *  result, or null when nothing was written.
 *   - switched off in the console: the entry is removed if still there;
 *   - never registered: registered now (the first start after install);
 *   - registered before: left as the system has it. Only a stale path
 *     (the AppImage was replaced by a new file) is refreshed, and only
 *     in an entry that is still on. */
function sync(target, settings) {
  const now = status(target);
  if (!settings.enabled) {
    return { settings, applied: now === 'off' ? null : apply({ ...target, enabled: false }) };
  }
  if (!settings.registered) {
    const applied = apply({ ...target, enabled: true });
    return { settings: applied.ok ? { ...settings, registered: true } : settings, applied };
  }
  if (now === 'on' && target.platform !== 'win32') {
    return { settings, applied: apply({ ...target, enabled: true }) };   // rewrites only if the text differs
  }
  return { settings, applied: null };
}

/** Tell the operating system to start (or to stop starting) the app at
 *  login with ARG. An explicit act: the first registration, or the user's
 *  switch (which also lifts a switch-off made in the system's settings). exe is what to start: the installed app, or on Linux
 *  the AppImage file. Returns { ok, how } or { ok: false, error }: never
 *  throws, the console opens whether or not this worked. */
function apply({ enabled, platform, app, fs, home, env = {}, exe }) {
  try {
    if (platform === 'win32') {
      app.setLoginItemSettings({ openAtLogin: !!enabled, args: [ARG] });
      return { ok: true, how: 'login item' };
    }
    const file = entryFile({ platform, home, env });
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
  macPlistPath, macPlist, linuxDesktopPath, linuxDesktop, desktopArg, apply, status, sync,
};
