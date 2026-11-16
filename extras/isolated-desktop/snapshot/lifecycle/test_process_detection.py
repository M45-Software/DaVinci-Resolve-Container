"""Regression checks without launching or stopping any real container."""
import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    'lifecycle', Path(__file__).resolve().parents[1] / 'runtime_lifecycle.py')
lifecycle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lifecycle)


class ProcessDetection(unittest.TestCase):
    def detect(self, output, returncode=0):
        with patch.object(lifecycle, 'state', return_value={'Running': True}), \
             patch.object(lifecycle, 'run', return_value=subprocess.CompletedProcess(
                 [], returncode, output, 'process listing failed')) as run:
            result = lifecycle.resolve_pids()
            self.assertEqual(run.call_args.args[0][-1], 'pid,args')
            return result

    def test_real_gui_thread_process_uses_executable(self):
        # Real Resolve's comm is "GUI Thread"; pid,args excludes it entirely.
        self.assertEqual(self.detect('PID COMMAND\n347647 /opt/resolve/bin/resolve\n'), [347647])

    def test_arguments_are_not_shell_syntax(self):
        self.assertEqual(self.detect("PID COMMAND\n42 /opt/resolve/bin/resolve /tmp/Mom's project\n"), [42])

    def test_helpers_and_launchers_are_not_resolve(self):
        self.assertEqual(self.detect('PID COMMAND\n1 /bin/sh /opt/resolve/bin/resolve\n2 /opt/resolve/bin/ResolveMCP\n3 fuscript -s\n'), [])

    def test_unreadable_listing_refuses_idle_decision(self):
        with self.assertRaises(RuntimeError):
            self.detect('', returncode=1)
        with self.assertRaises(RuntimeError):
            self.detect('PID COMMAND\nmalformed\n')

    def test_stopped_container_has_no_app(self):
        with patch.object(lifecycle, 'state', return_value={'Running': False}), \
             patch.object(lifecycle, 'run') as run:
            self.assertEqual(lifecycle.resolve_pids(), [])
            run.assert_not_called()

    def test_live_editor_protects_runtime_after_startup_timeout(self):
        args = type('Args', (), dict(container='test', generation='same',
                                    startup_timeout=0, exit_grace=0))()
        class EndCheck(Exception):
            pass
        with patch.object(lifecycle, 'state', return_value={'Running': True, 'StartedAt': 'same'}), \
             patch.object(lifecycle, 'resolve_pids', return_value=[347647]), \
             patch.object(lifecycle, 'stop_if_idle') as stop, \
             patch.object(lifecycle.time, 'sleep', side_effect=[None, None, EndCheck]):
            with self.assertRaises(EndCheck):
                lifecycle.watch(args)
            stop.assert_not_called()

    def test_cleanup_still_runs_after_editor_disappears(self):
        args = type('Args', (), dict(container='test', generation='same',
                                    startup_timeout=0, exit_grace=0))()
        with patch.object(lifecycle, 'state', return_value={'Running': True, 'StartedAt': 'same'}), \
             patch.object(lifecycle, 'resolve_pids', side_effect=[[42], []]), \
             patch.object(lifecycle, 'lease', return_value=None), \
             patch.object(lifecycle, 'stop_if_idle', return_value=(True, 'Idle cleanup confirmed')) as stop, \
             patch.object(lifecycle.time, 'sleep'):
            lifecycle.watch(args)
            stop.assert_called_once_with('test', 'same')


if __name__ == '__main__':
    unittest.main()
