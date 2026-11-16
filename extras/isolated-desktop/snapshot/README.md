# Resolve independent desktop — 2026-11-13

The user requested Resolve-only input, permitted container changes, asked for a resolution close to the current window, changed Resolve's UI scale themselves, and requested a launch icon.

Resolve now uses a GPU-backed Weston headless compositor and a private rootful Xwayland display `:91`, with Openbox inside it. Native MCP remains the primary control method. Any required mouse/keyboard automation must connect explicitly to `:91` using `/run/user/1000/resolve-isolated/Xauthority`; never send XTest input or activation messages to host `:0` for editing. The private display reports direct, accelerated AMD Radeon RX 7900 XT OpenGL 4.6, not llvmpipe. This changes input/display separation, **not Docker security confinement**.

Launch **DaVinci Resolve (Isolated Desktop)** from the application menu or `/home/dist/Desktop/DaVinci Resolve - Isolated Desktop.desktop`. It opens/reuses the viewer and starts Resolve only if needed. The icon uses Resolve's existing artwork. The context-menu **Open Resolve Viewer** action reconnects without launching Resolve. Closing the viewer leaves Resolve running; reopen the icon to reconnect. Close Resolve normally inside the viewer to quit/save; the isolated display, viewer/resize helpers and Resolve container now stop with it, releasing their external-drive handles. Closing only the viewer still leaves the running app intact. The desktop application entry is `/home/dist/.local/share/applications/com.blackmagicdesign.resolve-isolated.desktop`.

The desktop currently matches the viewer's 3840 × 2068 usable area. `resize-viewer.py` reads host window geometry and updates only the private X server after a short debounce. Width rounds down to a multiple of eight (at most seven pixels difference); minimum is 1280 × 800. It does not change Resolve's UI scale, source proportions, timeline resolution, or export settings. The user's UI-scale choice was preserved through restart.

`launch-desktop.py` manages per-user transient services `resolve-isolated-app`, `resolve-isolated-viewer`, and `resolve-isolated-resize`. It reuses active services. `start-display.py` starts or reuses the private compositor, Xwayland, window manager and VNC server. VNC listens only on loopback port 5909, with a private runtime password file; X11 TCP listening is disabled. The viewer has clipboard exchange disabled and explicitly forces Raw encoding with AutoSelect=0, full color and JPEG disabled. Capture uses wait5ms/defer1ms with adaptive bog-down disabled. See [playback follow-up](performance/NOTES.md) for the November13 stutter investigation; the user confirmed playback looks smooth after the update. The viewer's transport is for interaction, not a calibrated color-reference monitor.

The installed helpers are `/home/dist/.local/bin/davinci-resolve-desktop`, `davinci-resolve-isolated`, and `davinci-resolve-view`. Existing Resolve/MCP launchers gained an `isolated` display profile at `/home/dist/.config/davinci-resolve/display-profile`. MCP still invokes the installed ResolveMCP executable through Docker, with the same dedicated HOME/XDG project state; it can reconnect to Resolve on the private display. Original launchers are retained in `backups/`. A later reinstall of the upstream container setup can overwrite the installed launcher modifications; retain/reapply the profile changes when upgrading. The new desktop helper explicitly chooses the isolated launcher.

Compatibility fallback: after closing Resolve normally, launch `RESOLVE_DISPLAY_PROFILE=host /home/dist/.local/bin/davinci-resolve-docker` to use the original host display. Never launch a second process against the same project library. Restoring the launcher backups is also possible; do not delete the dedicated HOME/project library.

Validation: authenticated GLX test confirmed hardware acceleration; an isolated XTest mouse click closed the test button while host keyboard focus stayed in Codex. The user was moving their physical mouse during the tests, so the recorded host pointer coordinates differ; `host_unchanged: false` in the original test JSON is not a focus failure. Separate isolated pointer coordinates and unchanged host focus are recorded. Native MCP reconnected after restart, current K copy metadata matched exactly, source K metadata/processing matched, and project count remained 263. Audio paths/environment were preserved, but speaker playback/latency and full motion acceptance still need listening/viewing.

Software installed in the existing Fedora container: Weston, Xwayland, Openbox, x11vnc, TigerVNC and GL diagnostics, with weak dependencies disabled. No existing GPU driver packages were upgraded. Logs and setup download cache were directed to this external project SSD; the temporary download cache is removed after setup. No footage was rendered or baked for this work.

See [ISOLATION-REVIEW.md](ISOLATION-REVIEW.md) for Docker permissions. Full container hardening has **not** been applied.

## Automatic shutdown — November 13 lifecycle fix

The display processes were originally started with detached Docker exec calls, so the app's exit did not stop Weston/Xwayland/Openbox/x11vnc. Their log handles on this project SSD, plus the live container mount namespace, could block drive removal. The idle instance was stopped; no projects were opened during this repair.

The installed isolated launcher now owns an EXIT cleanup handler. It stops the container and display helpers after Resolve exits, including launch failures. `runtime_lifecycle.py` also runs as the transient per-user **resolve-isolated-lifecycle.service**, providing fallback cleanup about3seconds after the last Resolve process disappears. A120second startup allowance and a live-launch lease protect app startup; preparation that never starts an app eventually cleans itself up. The guard checks container processes and refuses to stop a running Resolve. It serializes startup/shutdown and checks container start generations before acting. Watcher output goes to the user journal, not a file held open on the project drive.

Startup now works from a stopped container and cleans only owned stale private-display sockets. It keeps the saved display size and GPU acceleration. Main launch icon behavior is unchanged. **Open Resolve Viewer** reconnects to an existing session; when Resolve is closed, it leaves the runtime stopped. **The isolated MCP launcher now requires Resolve to be running** instead of reviving a closed container on client reconnect. Open the main Isolated Desktop icon first, then connect MCP. The host-display fallback retains its prior launcher behavior.

Manual idle cleanup (refuses while Resolve is running):

```sh
python3 '/media/dist/2TB-SSD/CTC MCP/maintenance/resolve-isolated-display/runtime_lifecycle.py' stop
```

[Lifecycle evidence and verification boundary](lifecycle/NOTES.md), [integration results](lifecycle/verification.json), [repeatable checks](lifecycle/verify_runtime.py). The integration test uses a named sleep client; it does not launch actual Resolve or open a project. Container security settings were not changed by this fix.
