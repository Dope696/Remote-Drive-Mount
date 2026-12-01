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

## Prerequisites

Two external tools must be installed and available on your system `PATH`:

### 1. rclone

Download and install from **https://rclone.org/install/**

### 2. WinFsp

Download and install from **https://winfsp.dev/install/**

> WinFsp provides the FUSE-like layer that lets rclone create virtual drives on Windows.

## Quick Start

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
python main.py
```

## Installation

### Option A — Install as a package

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
pip install .
```

Then launch from anywhere:

```
remote-drive-mount
```

### Option B — Run directly

```bash
git clone https://github.com/yourusername/remote-drive-mount.git
cd remote-drive-mount
python main.py
```

### Option C — Build a standalone executable

```bash
pip install pyinstaller
pyinstaller --noconsole --onefile --name "RemoteDriveMounter" main.py
```

The executable will be in `dist/RemoteDriveMounter.exe`.

> The `.exe` is a single standalone file (~9 MB) with the Python runtime and tkinter embedded. No Python installation is needed on the target machine — only rclone and WinFsp.

## Usage

1. **Launch** the application.
2. Click **+ New** to create a connection profile:
   - Choose a protocol (SFTP or FTP)
   - Enter host, port, username, and password (or SSH key file for SFTP)
   - Optionally specify a remote path (e.g. `/home/user/documents`)
   - Pick a drive letter
3. Click **Test Connection** to verify the server is reachable.
4. Click **OK** to save the profile.
5. Select the profile in the list and click **Mount**.
6. The remote filesystem now appears as a drive in Windows Explorer.
7. Click **Unmount** when done.

## Configuration

Connection profiles are stored in:

```
%APPDATA%\RemoteDriveMounter\profiles.json
```

Application logs are written to:

```
%APPDATA%\RemoteDriveMounter\rdm.log
```

## Project Structure

```
remote-drive-mount/
├── main.py              # Entry point
├── setup.py             # Packaging
├── requirements.txt    # (no Python deps)
├── rdm/
│   ├── __init__.py      # Package metadata
│   ├── models.py        # Profile data model
│   ├── config.py        # Profile persistence (JSON)
│   ├── mount.py         # rclone wrapper (config, test, mount)
│   └── app.py           # Tkinter GUI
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

## Troubleshooting

| Problem | Solution |
|---|---|
| "rclone not found" | Install rclone and ensure it's on your PATH |
| "WinFsp not found" | Install WinFsp from https://winfsp.dev |
| Mount fails immediately | Check credentials, host, port, and that the drive letter is free |
| Drive doesn't appear in Explorer | Restart Explorer (`taskkill /f /im explorer.exe && start explorer.exe`) |
| Slow performance | Try `--vfs-cache-mode full` is already enabled; check your network latency |
| Files are read-only | Ensure your user has write permissions on the remote server |

## License

[MIT](LICENSE)
