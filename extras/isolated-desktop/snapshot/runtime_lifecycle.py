#!/usr/bin/env python3
"""Own the isolated display/container lifetime without closing a running Resolve."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

RUNTIME = Path('/run/user') / str(os.getuid()) / 'resolve-isolated'
UNIT = 'resolve-isolated-lifecycle.service'
CONTAINER = os.environ.get('RESOLVE_CONTAINER', 'davincibox-docker')


def run(args, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, timeout=30, **kwargs)


@contextlib.contextmanager
def runtime_lock():
    RUNTIME.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (RUNTIME / 'lifecycle.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def state(container=CONTAINER):
    result = run(['docker', 'inspect', '-f', '{{json .State}}', container])
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return json.loads(result.stdout)


def resolve_pids(container=CONTAINER):
    if not state(container)['Running']:
        return []
    # Resolve renames its main thread to "GUI Thread" after startup. The comm
    # field can contain spaces, so splitting pid,comm,args into three fields
    # shifts argv and incorrectly reports a live editor as absent.
    result = run(['docker', 'top', container, '-eo', 'pid,args'])
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    found = []
    for row in result.stdout.splitlines()[1:]:
        fields = row.split(None, 1)
        if len(fields) != 2 or not fields[0].isdigit():
            raise RuntimeError('Unreadable container process row: ' + row)
        executable = fields[1].split(None, 1)[0]
        if executable == '/opt/resolve/bin/resolve':
            found.append(int(fields[0]))
    return found


def lease():
    try:
        value = json.loads((RUNTIME / 'launch.json').read_text())
        if time.time() >= value['expires']:
            return None
        os.kill(value['pid'], 0)
        return value
    except (OSError, ValueError, KeyError):
        return None


def reserve_launch(pid):
    (RUNTIME / 'launch.json').write_text(json.dumps({
        'pid': pid, 'expires': time.time() + 120,
    }) + '\n')


def cleanup_display_files():
    # Never unlink a live X server's socket, even if this container has stopped.
    xlock = Path('/tmp/.X91-lock')
    try:
        os.kill(int(xlock.read_text().strip()), 0)
        return
    except (OSError, ValueError):
        pass
    for path in [Path('/tmp/.X11-unix/X91'), xlock,
                 RUNTIME / 'resolve-isolated', RUNTIME / 'resolve-isolated.lock']:
        try:
            if path.lstat().st_uid == os.getuid():
                path.unlink()
        except FileNotFoundError:
            pass


def ensure_container(container=CONTAINER):
    current = state(container)
    if not current['Running']:
        cleanup_display_files()
        result = run(['docker', 'start', container])
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        current = state(container)
    return current


def ensure_watcher(current, container=CONTAINER):
    generation = current['StartedAt']
    unit = run(['systemctl', '--user', 'show', UNIT, '-p', 'ActiveState', '-p', 'ExecStart'])
    if 'ActiveState=active' in unit.stdout and generation in unit.stdout:
        return
    run(['systemctl', '--user', 'stop', UNIT])
    run(['systemctl', '--user', 'reset-failed', UNIT])
    args = ['systemd-run', '--user', '--collect', '--unit=' + UNIT,
            '--property=WorkingDirectory=/home/dist', '--property=Restart=on-failure',
            sys.executable, str(Path(__file__).resolve()), 'watch',
            '--container', container, '--generation', generation,
            '--startup-timeout', os.environ.get('RESOLVE_ISOLATED_STARTUP_TIMEOUT', '120'),
            '--exit-grace', os.environ.get('RESOLVE_ISOLATED_EXIT_GRACE', '3')]
    result = run(args)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())


def stop_if_idle(container=CONTAINER, generation=None, launcher_pid=None):
    with runtime_lock():
        current = state(container)
        if current['Running'] and generation and current['StartedAt'] != generation:
            return False, 'A newer container session owns the runtime.'
        if launcher_pid:
            try:
                if json.loads((RUNTIME / 'launch.json').read_text())['pid'] == launcher_pid:
                    (RUNTIME / 'launch.json').unlink()
            except (OSError, ValueError, KeyError):
                pass
        if current['Running']:
            if resolve_pids(container):
                return False, 'Resolve is still running; runtime left intact.'
            if lease():
                return False, 'A Resolve launch is in progress; runtime left intact.'
        run(['systemctl', '--user', 'stop', '--no-block',
             'resolve-isolated-viewer.service', 'resolve-isolated-resize.service'])
        if current['Running']:
            result = run(['docker', 'stop', '--timeout', '10', container])
            if result.returncode:
                raise RuntimeError(result.stderr.strip())
        if state(container)['Running']:
            raise RuntimeError('Container did not stop.')
        cleanup_display_files()
        (RUNTIME / 'last-stop.json').write_text(json.dumps({
            'container': container, 'stopped_at': time.time(), 'resolve_running': False,
        }) + '\n')
        return True, 'Stopped idle Resolve container, display, viewer and resize helper.'


def watch(args):
    started = time.monotonic()
    seen = False
    missing_since = None
    while True:
        try:
            current = state(args.container)
            if not current['Running']:
                stop_if_idle(args.container, args.generation)
                return
            if current['StartedAt'] != args.generation:
                return
            if resolve_pids(args.container):
                seen = True
                missing_since = None
            elif lease():
                missing_since = None
            elif seen:
                if missing_since is None:
                    missing_since = time.monotonic()
                if time.monotonic() - missing_since >= args.exit_grace:
                    stopped, message = stop_if_idle(args.container, args.generation)
                    print(message, flush=True)
                    if stopped:
                        return
            elif time.monotonic() - started >= args.startup_timeout:
                stopped, message = stop_if_idle(args.container, args.generation)
                print(message, flush=True)
                if stopped:
                    return
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            # An unreadable process list is never permission to stop a live app.
            print('Lifecycle check deferred: ' + str(error), file=sys.stderr, flush=True)
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['watch', 'stop', 'status', 'require-resolve'])
    parser.add_argument('--container', default=CONTAINER)
    parser.add_argument('--generation')
    parser.add_argument('--launcher-pid', type=int)
    parser.add_argument('--startup-timeout', type=float, default=120)
    parser.add_argument('--exit-grace', type=float, default=3)
    args = parser.parse_args()
    if args.action == 'watch':
        if not args.generation:
            parser.error('watch requires --generation')
        watch(args)
    elif args.action == 'stop':
        stopped, message = stop_if_idle(args.container, launcher_pid=args.launcher_pid)
        print(message)
        return 0 if stopped else 2
    elif args.action == 'require-resolve':
        if not resolve_pids(args.container):
            print('Resolve is closed; launch the Isolated Desktop before connecting MCP.', file=sys.stderr)
            return 2
    else:
        current = state(args.container)
        print(json.dumps({'container': args.container, 'running': current['Running'],
                          'resolve_pids': resolve_pids(args.container), 'launch': lease()}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
