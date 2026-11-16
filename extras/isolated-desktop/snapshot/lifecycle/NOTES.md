# Isolated runtime lifecycle and drive release

## November 16, 2026 — actual GUI process detection corrected

The auto-close watcher incorrectly shut down live Resolve sessions. Journal entries show starts at09:29:58 and09:32:06 MST followed by idle shutdowns at09:32:03 and09:34:11; app units exited137. Live inspection proved the cause: `docker top -eo pid,comm,args` reports Resolve's renamed main thread as `GUI Thread`. Splitting that row into three whitespace fields put `Thread` in the presumed executable field, so `resolve_pids()` returned empty even while `/opt/resolve/bin/resolve` was running. After the120second launch lease expired, the watcher stopped the container. The earlier dummy process tests missed this real GUI behavior.

Stopped only the watcher, changed detection to `docker top -eo pid,args` with an exact executable match, then re-enabled the corrected watcher after checking the live app. Malformed/failed listings defer cleanup. Executable detection does not parse arbitrary application arguments as shell syntax.

Seven regression checks in `test_process_detection.py` pass, including live-app protection after startup timeout, helper exclusion, unreadable listings and cleanup after disappearance. Live Resolve PID347647 remained unchanged with its launch lease expired; a real `stop_if_idle()` call refused shutdown. Container remained running, OOMKilled false. Evidence: `gui-thread-verification.json`. No app restart, project/timeline mutation or actual GUI close was performed by the assistant; full close/reopen remains untested in this repair. Automatic cleanup remains enabled.

## November 13, 2026 — initial implementation

User reports that closing Resolve left the isolated runtime alive and prevented drive unmounting. Inspection confirmed Resolve was gone, while its Docker container, Weston, private Xwayland:91, Openbox and x11vnc remained. Detached `docker exec -d` display children outlived the app launcher. `lsof` showed active weston/xwayland/openbox/VNC log descriptors on the project SSD. The container also retained its broad bind-mount namespace.

Stopped the confirmed idle `davincibox-docker` container. Installed a lifecycle fix in this project's display helpers and the existing `~/.local/bin` wrappers. No actual Resolve app, project library or timeline was opened/changed during this work. Docker isolation/mount/security configuration was not rebuilt or changed.

## Resulting behavior

- Normal app exit triggers its isolated launcher EXIT cleanup. Viewer, resize helper, private display services and container are stopped. Launch failure also cleans up while preserving the launcher's exit status.
- Fallback transient `resolve-isolated-lifecycle.service` observes Resolve in the container. After seeing it run, it cleans up about3seconds after it disappears. It refuses shutdown while Resolve is still running; launch leases and startup locking protect a new launch, and a container-generation check protects a replacement session. An unreadable process list never grants permission to stop an app.
- Display setup starts a stopped container, restores the saved dimensions/acceleration and starts the guard. If no app appears, unused preparation times out after120seconds. Owned stale display sockets are removed only after the runtime is gone; live X server sockets are not removed.
- Closing only the viewer does not stop a running Resolve. Viewer-only reconnect while the app is closed leaves the runtime stopped.
- Isolated MCP reconnects no longer start a container/display when Resolve is closed. Launch the main **DaVinci Resolve (Isolated Desktop)** icon first. Host-display profile behavior remains unchanged. This prevents an automatic MCP reconnect from undoing the cleanup.

Implementation: `../runtime_lifecycle.py`, `../start-display.py`, `../launch-desktop.py`, `../davinci-resolve-isolated`, `../davinci-resolve-mcp`. Installed isolated/MCP wrappers match the tracked copies; existing desktop helpers already dispatch to these project scripts. Watcher journal output and state/lock files use the per-user runtime, so it does not hold project-SSD log descriptors after cleanup. Display logs remain on the external project disk while a session is active.

## Verification

[Integration script](verify_runtime.py) exercised three real container/display lifecycle scenarios, using a short-lived sleep process with Resolve's argv name instead of launching the editor:

1. Restarted a stopped container/private GPU display. Refused manual shutdown while the simulated app was alive. After that client exited, the watcher stopped the container and dummy viewer/resize units and removed private sockets.
2. Ran the real installed isolated launcher with an intentionally invalid GPU choice. Startup failed before opening Resolve; the launcher preserved the nonzero status and its EXIT handler stopped the runtime.
3. Started display-only preparation with a shortened5second test timeout. It shut itself down. Subsequent real MCP and viewer-only launcher calls did not restart the closed container.

[Results](verification.json) pass all cases. Python compilation and shell syntax checks passed. Hardware graphics validation still reports accelerated AMD RX7900XT; no llvmpipe. Final container state is **exited**, no resolve-isolated services/display processes remain, and no X91/Weston sockets remain. Final `fuser -vm /media/dist/2TB-SSD` reported only the kernel mount, **no process holders**. The drive itself was not unmounted by the assistant, and the unrelated BuildKit container was left running.

Boundary: actual Resolve GUI close/reopen and project playback were not tested. The real launcher failure path and real display/container shutdown were tested; the normal app-exit observation path used a dummy process. A later normal user session can confirm the complete GUI path without reopening a project just for this infrastructure check.
