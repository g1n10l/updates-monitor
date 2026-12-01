#!/usr/bin/env python3
"""The APT check waits for other package managers before it fails."""
import fcntl
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['UPDATES_MONITOR_LANG'] = 'pl'
sys.modules.setdefault('apt', types.SimpleNamespace(Cache=None))
spec = importlib.util.spec_from_file_location('apt_lock_check', ROOT / 'updates-monitor.py')
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)

HOLDER = '''import fcntl, sys, time
f = open(sys.argv[1], 'r+')
fcntl.lockf(f, fcntl.LOCK_EX)
print('locked', flush=True)
time.sleep(float(sys.argv[2]))
'''


class AptLock(unittest.TestCase):
    def hold(self, path, seconds):
        holder = subprocess.Popen([sys.executable, '-c', HOLDER, str(path), str(seconds)],
                                  stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(holder.stdout.readline().strip(), 'locked')
        self.addCleanup(holder.wait)
        self.addCleanup(holder.stdout.close)
        return holder

    def test_missing_locks_are_free(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(monitor, 'APT_LOCKS', (Path(tmp) / 'none',)):
            self.assertTrue(monitor.apt_locks_free())
            monitor.wait_for_apt(timeout=0)

    def test_held_lock_waits_then_fails_with_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'lock-frontend'
            lock.write_text('')
            self.hold(lock, 1)
            with patch.object(monitor, 'APT_LOCKS', (lock,)):
                self.assertFalse(monitor.apt_locks_free())
                with patch.object(monitor.time, 'sleep'), self.assertRaises(RuntimeError):
                    monitor.wait_for_apt(timeout=0)

    def test_released_lock_lets_the_check_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = Path(tmp) / 'lock'
            lock.write_text('')
            self.hold(lock, 0.3)
            with patch.object(monitor, 'APT_LOCKS', (lock,)):
                monitor.wait_for_apt(timeout=30)
                self.assertTrue(monitor.apt_locks_free())

    def test_update_command_waits_for_dpkg_lock(self):
        calls = []
        cache = types.SimpleNamespace(upgrade=lambda dist_upgrade: None, get_changes=lambda: [])
        with patch.object(monitor, 'wait_for_apt', side_effect=lambda: calls.append('wait')), \
             patch.object(monitor.subprocess, 'run', side_effect=lambda args, **kw: calls.append(args)), \
             patch.object(monitor, 'apt', types.SimpleNamespace(Cache=lambda: cache)), \
             patch.object(monitor, 'distribution_status', return_value={}):
            monitor.check()
        self.assertEqual(calls[0], 'wait')
        self.assertIn('DPkg::Lock::Timeout=600', calls[1])
        self.assertEqual(calls[2], 'wait')


if __name__ == '__main__':
    unittest.main()
