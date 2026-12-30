# niri-sess

A Python session manager for the [niri](https://github.com/YaLTeR/niri) Wayland compositor. Zero external dependencies, only Python's standard library.

Saves and restores open windows, workspaces, column positions, and column widths, with support for named presets, background auto-saving and quick closing actions.

## Features

- **Save and restore** window layouts
- **Named presets** stored in `~/.config/niri/sessions/<name>.json`
- **Strict cleanup** - closes extra windows that are not part of the restored session 
- **Watch mode** - saves automatically in the background whenever the window layout changes
- **Quick close actions** - close the current column, current workspace or all windows 
- **App overrides** for apps whose `/proc/<pid>/cmdline` does not relaunch cleanly 

## Requirements
- Linux with `niri`
- Python 3 

## Usage 

```bash
# Save and restore the default session 
python3 niri_sess.py save
python3 niri_sess.py restore

# Use named presets
python3 niri_sess.py save work 
python3 niri_sess.py restore work 

# Autosave
python3 niri_sess.py watch
python3 niri_sess.py watch work

# Close windows quickly 
python3 niri_sess.py close-column
python3 niri_sess.py close-workspace
python3 niri_sess.py close-all
```

## Integration with niri 

### Auto-restore on startup
Remove regular apps managed by niri-sess from `spawn-at-startup` to avoid duplicates, keep system  components (like your shell/bar), and launch `restore` with a short delay:

```kdl
spawn-at-startup "noctalia"
spawn-at-startup "sh" "-c" "sleep 3 && python3 '/path/to/niri_sess.py' restore"
```

### Keybindings

```kdl
binds {
    Mod+Shift+S hotkey-overlay-title="Session: Save" { spawn "python3" "/path/to/niri_sess.py" "save"; }
    Mod+Alt+R   hotkey-overlay-title="Session: Restore" { spawn "python3" "/path/to/niri_sess.py" "restore"; }
    Mod+Shift+W hotkey-overlay-title="Session: Close workspace" { spawn "python3" "/path/to/niri_sess.py" "close-workspace"; }
    Mod+Shift+C hotkey-overlay-title="Session: Close column" { spawn "python3" "/path/to/niri_sess.py" "close-column"; }
}
```

## Configuration 

For apps that do not relaunch properly from their `/proc/<pid>/cmdline`, add an entry to `APP_OVERRIDES` in `niri_sess.py`:

```python
APP_OVERRIDES = {
    "WhatsApp Desktop": ["/opt/whatsapp-linux-desktop/whatsapp-linux-desktop"],
    "md.obsidian.Obsidian": ["obsidian"],
}
```

## Limitations

- niri does not expose internal app state, so things like open browser tabs or terminal contents are not tracked directly.
- xwayland-satellite processes are skipped during launch.
- Very slow startups after a reboot may occasionally need a second restore pass if an app takes longer than 30 seconds to open.
