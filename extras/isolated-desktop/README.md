# Isolated desktop backup — November 16, 2026

This branch preserves the working isolated desktop configuration from the local
Resolve 21.2 installation, including the November 16 auto-close crash fix.
It is a source/configuration snapshot, with no change to the repository's normal
installer or launchers. `snapshot-sha256.json` records the original file hashes.
The five saved `davinci-resolve-*` scripts matched the installed scripts at capture.

The snapshot includes GPU Weston/Xwayland display setup, Openbox, the TigerVNC
viewer, viewer resize tracking, desktop entry, host/isolated launcher profiles,
MCP launcher, automatic shutdown, earlier launcher copies, and validation notes.
It does not contain Resolve, container images, project libraries, media, logs,
runtime VNC passwords, or Xauthority credentials. Runtime credentials regenerate.

## Current-machine restore

Close Resolve normally before replacing installed helpers. The scripts are an
exact machine-specific backup, retaining `/home/dist`, UID1000, container
`davincibox-docker`, and the project-SSD paths. They are not a portable installer.
The existing container needs Weston, Xwayland, Openbox, x11vnc, TigerVNC,
GL diagnostics and its existing GPU/audio setup. Follow the snapshot's README
for behavior and limitations; copying the files does not recreate a container.

From this directory, on the same configured machine:

```bash
mkdir -p '/media/dist/2TB-SSD/CTC MCP/maintenance/resolve-isolated-display'
cp -a snapshot/. '/media/dist/2TB-SSD/CTC MCP/maintenance/resolve-isolated-display/'
mkdir -p /home/dist/.local/bin /home/dist/.local/share/applications
for helper in davinci-resolve-desktop davinci-resolve-isolated davinci-resolve-view davinci-resolve-docker davinci-resolve-mcp; do
  install -m 755 "snapshot/$helper" "/home/dist/.local/bin/$helper"
done
install -m 644 snapshot/com.blackmagicdesign.resolve-isolated.desktop /home/dist/.local/share/applications/
mkdir -p /home/dist/.config/davinci-resolve
install -m 644 display-profile /home/dist/.config/davinci-resolve/display-profile
```

Launch **DaVinci Resolve (Isolated Desktop)** from the application menu. Open
Resolve before connecting MCP. Closing only the viewer leaves Resolve running;
closing Resolve also cleans up the private display and container.

## Verification and known boundary

The November 16 fix detects the executable with `docker top -eo pid,args`.
Resolve changes its process name to `GUI Thread`; the earlier whitespace parsing
of `pid,comm,args` missed it and stopped live sessions after the startup lease.
Seven regression checks passed, and the corrected watcher recognized the real
running editor after its launch lease expired and refused idle cleanup.
An actual GUI close/reopen was not performed during this fix or backup.

Safe regression command from this directory:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 snapshot/lifecycle/test_process_detection.py
```

`verify_runtime.py` is an integration test that starts/stops the real container;
run it only with Resolve closed and the runtime initially stopped. The backed-up
evidence documents previous tests; it does not claim a fresh container restore.
Private display/input separation does not harden Docker privileges or mounts.
