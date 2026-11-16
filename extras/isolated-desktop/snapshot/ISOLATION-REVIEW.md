# Docker isolation review — 2026-11-13

The user asked whether typical container isolation should be restored and recalled rolling it back previously. This is an assessment; Docker security settings were not changed during the independent-desktop setup.

Observed `davincibox-docker` configuration:

| Area | Current | Proposed test target |
| --- | --- | --- |
| Privileges | `Privileged=true`; no dropped capabilities | Nonprivileged, run Resolve as UID/GID 1000, drop unnecessary capabilities, `no-new-privileges` |
| Syscall / LSM filtering | `seccomp=unconfined`, `apparmor=unconfined`, label checking disabled | Docker default seccomp/AppArmor initially; document only demonstrated exceptions |
| Namespaces | Host PID, IPC and networking; private cgroup namespace | Private PID and IPC; bridge networking with only the viewer port bound to loopback |
| Shared memory | Host IPC makes the requested Docker 1 GiB limit ineffective | Dedicated `/dev/shm`, sized from measured playback/NR workload; do not assume Docker's small default is sufficient |
| Filesystem | Writable whole host at `/run/host`, whole HOME, `/dev`, `/sys`, `/tmp`, user runtime | Only required Resolve installation/runtime libraries read-only, original media read-only, project/cache/library paths read-write, selected audio socket and private display runtime |
| GPU | All devices through privileged mode, plus `/dev/kfd` and `/dev/dri` | Only necessary AMD compute/render devices and matching render/video group access |
| Display | Resolve now on private GPU Xwayland `:91`; container still has access to host X resources | Keep app-side display private and move the viewer onto the host or a separately scoped client |

A Distrobox container is designed for host integration. Changing only `--privileged` while retaining writable host root and host runtime mounts does not create the proposed boundary. The existing launcher also relies on `/run/host` for `/opt/resolve` and the injected host AMD OpenCL library; these dependencies need explicit narrower mounts. The new display helpers currently inspect host PIDs, so private PID namespace support needs container-side health checks too.

Evidence about prior choices: local `/home/dist/github/DaVinci-Resolve-Container` commit `1d769cf` (2026-08-03, “Improve Resolve container responsiveness”) explicitly added unconfined seccomp, unlimited memlock and a larger file-descriptor limit. Earlier that day `3aa0573` reduced the requested shared-memory size from 16 GiB to 1 GiB. This establishes compatibility tuning, not which isolation rollback the user recalls or a proven reason every permission is necessary. The archived [Davinci Resolve Docker Issue](https://chatgpt.com/c/6a318ad8-23a4-83e8-b04f-2d41fd5f152b) reports occasional crashes/settings-or-library problems and lists hypotheses, not a diagnosed cause.

Recommended next implementation: create a separate test container with narrowly scoped mounts and a **copy** of the project library. Never run it against the live library at the same time. Validate AMD OpenCL and GL, original media reading, external-SSD project/cache paths, native MCP, audio playback, scrubbing, and representative NR/stabilization. Expand an individual permission only after reproducing a concrete failure. Keep the current container available for rollback until those checks pass. No replacement container or duplicate project library was created during this assessment.

Primary references: [Docker runtime privileges](https://docs.docker.com/reference/cli/docker/container/run/), [Docker seccomp](https://docs.docker.com/engine/security/seccomp/), [Weston backends/renderers](https://wayland.pages.freedesktop.org/weston/toc/running-weston.html). Local inspect output is saved as `container-isolation-before.json`; it contains selected settings/mount paths, not credentials.
