# Remote Drive Mounter

A Windows GUI application for mounting SFTP and FTP connections as local drive letters. Browse remote files in Windows Explorer, open them in any application, and work with them as if they were on a local disk.

Powered by [rclone](https://rclone.org) and [WinFsp](https://winfsp.dev).

---

## Features

- **SFTP & FTP support** — connect to any SFTP or FTP server
- **Drive letter mounting** — appears as a real drive in Windows Explorer
- **Multiple profiles** — save and manage unlimited connection profiles
- **Test before mount** — verify connectivity before committing to a mount
- **SSH key authentication** — use private key files for SFTP connections
- **No Python dependencies** — runs on the standard library alone
- **Auto-reconnect detection** — monitors mount health and reports disconnections
- **Bundled binaries** — rclone and WinFsp installer are embedded in the standalone `.exe`
- **Background daemon** — keep mounts alive after closing the GUI
- **Auto-start on boot** — optionally launch the daemon when Windows starts
- **Auto-mount profiles** — flag profiles to mount automatically when the daemon starts

## Prerequisites

### When running from source

Two external tools must be installed:

1. **rclone** — https://rclone.org/install/
2. **WinFsp** — https://winfsp.dev/install/

> WinFsp provides the FUSE-like layer that lets rclone create virtual drives on Windows.

### When running the standalone `.exe`

**No dependencies needed.** rclone is bundled inside the executable. If WinFsp is not installed, the app will offer to install it from the bundled installer (requires admin privileges).

## Quick Start

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
python main.py
```

## Installation

### Option A — Run from source

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
python main.py
```

### Option B — Install as a package

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
pip install .
```

Then launch from anywhere:

```
remote-drive-mount
```

### Option C — Build a standalone executable (recommended)

```bash
pip install pyinstaller
python build.py
```

The build script will:
1. Download **rclone.exe** and the **WinFsp installer** into `bin/`
2. Bundle everything into a single `dist/RemoteDriveMounter.exe`

The resulting `.exe` is fully self-contained:
- Python runtime + tkinter embedded
- rclone.exe embedded (extracted to temp at runtime)
- WinFsp installer embedded (offered on first run if WinFsp is missing)

No Python installation needed on the target machine.

## Usage

### GUI mode

1. **Launch** the application.
2. Click **+ New** to create a connection profile:
   - Choose a protocol (SFTP or FTP)
   - Enter host, port, username, and password (or SSH key file for SFTP)
   - Optionally specify a remote path (e.g. `/home/user/documents`)
   - Pick a drive letter
   - Check **Auto-mount on startup (daemon)** if you want this profile to mount automatically
3. Click **Test Connection** to verify the server is reachable.
4. Click **OK** to save the profile.
5. Select the profile in the list and click **Mount**.
6. The remote filesystem now appears as a drive in Windows Explorer.
7. Click **Unmount** when done.

### Background daemon

When you close the GUI with active mounts, you have three options:
- **Yes** — Keep mounts running in a background daemon, exit the GUI only
- **No** — Unmount everything and exit
- **Cancel** — Stay in the GUI

You can also run the daemon directly:

```
RemoteDriveMounter.exe --daemon
```

The daemon will:
- Mount all profiles flagged with **Auto-mount on startup**
- Monitor mounts and automatically restart them if they disconnect (after a 10s delay)
- Run silently in the background (no window)

### Auto-start on boot

Enable **File > Start with Windows (daemon)** in the GUI. This registers the daemon in the Windows registry (`HKCU\Software\Microsoft\Windows\Current\Run`) so it launches automatically on boot.

## Configuration

Connection profiles are stored in:

```
%APPDATA%\RemoteDriveMounter\profiles.json
```

Application logs are written to:

```
%APPDATA%\RemoteDriveMounter\rdm.log
```

Daemon PID file:

```
%APPDATA%\RemoteDriveMounter\daemon.pid
```

## Project Structure

```
remote-drive-mount/
├── main.py              # Entry point (GUI or --daemon mode)
├── build.py             # Build script (downloads rclone + WinFsp, runs PyInstaller)
├── setup.py             # pip packaging
├── requirements.txt    # (no Python deps)
├── rdm/
│   ├── __init__.py      # Package metadata
│   ├── models.py        # Profile data model
│   ├── config.py        # Profile persistence (JSON)
│   ├── mount.py         # rclone wrapper (config, test, mount, bundled binary support)
│   ├── daemon.py        # Background daemon (auto-mount, auto-restart)
│   ├── startup.py       # Windows auto-start registration (registry)
│   └── app.py           # Tkinter GUI
├── bin/                 # Downloaded by build.py (gitignored)
│   ├── rclone.exe
│   └── winfsp-installer.msi
├── LICENSE
├── README.md
└── .gitignore
```

## How It Works

1. The GUI collects connection details from the user.
2. Profiles are saved to a JSON file for persistence between sessions.
3. When mounting, the app generates a temporary rclone config file with the connection parameters.
4. It launches `rclone mount <remote> <drive>: --network-mode --vfs-cache-mode full` as a background process.
5. rclone communicates with the remote server (SFTP/FTP) and presents the filesystem to WinFsp.
6. WinFsp exposes it to Windows as a network drive with the chosen drive letter.
7. All file operations (read, write, list, etc.) are proxied through rclone to the remote server.

### Daemon mode

When launched with `--daemon`, the app runs headless:
- It reads all profiles flagged with `auto_mount` from `profiles.json`
- Mounts each one using rclone in the background
- Checks every 15 seconds if mounts are still alive
- If a mount process dies, it waits 10 seconds and restarts it automatically
- A PID file prevents duplicate daemon instances

When bundled as a standalone `.exe`:
- `rclone.exe` is extracted from the PyInstaller archive to a temp directory at startup.
- The WinFsp MSI installer is also bundled; if WinFsp is not detected, the app offers to install it with admin elevation.

## Troubleshooting

| Problem | Solution |
|---|---|
| "rclone not found" | Run `build.py` to create the standalone exe, or install rclone separately |
| "WinFsp not found" | Use the bundled installer (offered automatically), or install from https://winfsp.dev |
| Mount fails immediately | Check credentials, host, port, and that the drive letter is free |
| Drive doesn't appear in Explorer | Restart Explorer (`taskkill /f /im explorer.exe && start explorer.exe`) |
| Slow performance | `--vfs-cache-mode full` is already enabled; check your network latency |
| Files are read-only | Ensure your user has write permissions on the remote server |
| Daemon not starting on boot | Check registry: `HKCU\Software\Microsoft\Windows\Current\Run\RemoteDriveMounter` |
| Multiple daemon instances | The PID file prevents this; delete `%APPDATA%\RemoteDriveMounter\daemon.pid` if stuck |

## License

[MIT](LICENSE)
