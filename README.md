# Pocket Media Manager

A mobile-friendly local web app for rediscovering your media collection,
playing clips in VLC on your phone or mpv on your PC, and remembering feedback.
The Windows PC stores your data and serves the app over your home network.

## Windows setup

Use Windows PowerShell 5.1+ and Python 3.11+. From ordinary PowerShell in the
repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-windows.ps1
```

Edit the root `.env`, using [.env.example](.env.example) as the reference:

```text
POCKET_MEDIA_MANAGER_MEDIA_ROOT=E:\Hobby Disk
POCKET_MEDIA_MANAGER_PUBLIC_BASE_URL=http://192.168.1.50:8787
POCKET_MEDIA_MANAGER_MPV_PATH=mpv
```

The media directory must already exist and use an absolute path outside this
repository. Use the PC's LAN address for phone playback. Set the full mpv
executable path if it is not on PATH. Real environment variables override `.env`;
Windows backslashes are read literally. To stream from more folders or drives, see
[Stream folders](docs/usage.md#stream-folders).

Install automatic startup from ordinary PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-startup-task.ps1
```

The **Pocket Media Manager** task starts immediately, then starts at your user
logon with normal privileges and no terminal window. It runs in your desktop
session so mpv can appear. The PC must stay signed in and awake. Open
`http://localhost:8787/` on the PC or `http://<PC_LAN_IP>:8787/` on your phone.

For first-time phone access or a changed port, run this once from **PowerShell
as Administrator under the same Windows account**:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-startup-task.ps1 -ConfigureFirewall
```

This configures only the Private-network TCP rule for the local subnet.
Ordinary installation leaves firewall rules unchanged.

After updating code or `.env`, double-click **`restart-server.cmd`**. Run
`bootstrap-windows.ps1` first when requirements change. The restart script stops
and waits for the exact scheduled task, starts it, checks readiness, and shows
the result. It requests UAC only if Windows denies task access. Finish active
operations first, then reload your browser and take control again.

To remove startup:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\remove-startup-task.ps1
# Optional from elevated PowerShell: also remove this app's firewall rule.
powershell -ExecutionPolicy Bypass -File .\scripts\remove-startup-task.ps1 -RemoveFirewall
```

Removal retains media, database, and feedback. Foreground troubleshooting uses
`scripts\run-server.ps1`; development uses `scripts\run-dev.ps1`, optionally
with `-Reload`. Stop the scheduled server first. A lifetime guard rejects
another server using the same data folder, including on a different port.

## Everyday use

On first use, choose **Refresh Library**; startup does not scan. Then use
**Recommend**, **Recommend with Selections**, **Explore**, or **Stream**, and
answer the feedback screen before choosing the next clip. One page controls the
app at a time; another tab or device shows **Take Control**.

The [usage guide](docs/usage.md) explains every screen, what each feedback
choice does, and how to back up or restore. [Design](docs/design.md) covers the
code layout, stored data, and configuration.

## Data, logs, and checks

The database and its latest seven backups live in this repository's `data\`
folder, which Git ignores. Nothing is written to your media directory. Deleting
the checkout or running `git clean -x` **permanently deletes your favorites,
history, and backups**; copy `data\` elsewhere first.
[Backup and restore](docs/usage.md#storage-and-backups).

Startup and runtime logs are in `logs\server.log`, rotated at 5 MiB with three
previous files. `/health` reports readiness.

Run the maintained tests from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m black --check pocket_media_manager scripts tests
```

The JavaScript checks need Node.js or macOS JavaScriptCore and are skipped
otherwise. The PowerShell scripts have no automated tests: after changing one,
run it on the PC and check quiet logon startup, stop/start,
`restart-server.cmd`, and that UAC appears only when needed. Real VLC/mpv
playback and iPhone behavior also need a manual check.
