#!/usr/bin/env python3
"""Self-update decisions, failed downloads, package validation and 12-hour opt-in."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
import os, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ['UPDATES_MONITOR_LANG'] = 'pl'
spec = importlib.util.spec_from_file_location('autoupgrade', ROOT/'updates-monitor-autoupgrade.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Autoupgrade(unittest.TestCase):
    def setUp(self):
        self.name = 'updates-monitor_0.5.19-5_all.deb'
        self.payload = b'fake DEB used only with mocked package tools'
        self.release = {'tag_name': 'v0.5.19-5', 'assets': [
            {'name': name, 'url': m.API+'/releases/assets/'+str(i)}
            for i, name in enumerate([self.name, self.name+'.sha256'])]}
        self.checksum = (hashlib.sha256(self.payload).hexdigest()+'  '+self.name+'\n').encode()

    def download(self, url, token, limit, binary=False):
        if url.endswith('/latest'):
            return json.dumps(self.release).encode()
        return self.checksum if url.endswith('/1') else self.payload

    def test_version_order_and_no_downgrade(self):
        self.assertGreater(m.version('0.5.19-5'), m.version('0.5.17-9'))
        self.assertGreater(m.version('0.5.18-2'), m.version('0.5.18-1'))
        with patch.object(m, 'download', side_effect=self.download) as download, patch.object(m.subprocess, 'run') as run:
            for current in ['0.5.19-5', '0.5.20-1']:
                m.upgrade(current, 'deb', '')
            self.assertEqual(download.call_count, 2)
            run.assert_not_called()

    def test_deb_install_is_noninteractive_and_keeps_changed_conffiles(self):
        with patch.object(m, 'download', side_effect=self.download), patch.object(m, 'validate_deb'), patch.object(m.subprocess, 'run') as run:
            m.upgrade('0.5.17-2', 'deb', '')
            args, kwargs = run.call_args
            self.assertIn('Dpkg::Options::=--force-confold', args[0])
            self.assertIn('Dpkg::Options::=--force-confdef', args[0])
            self.assertIn('DPkg::Lock::Timeout=600', args[0])
            self.assertEqual(kwargs['env']['DEBIAN_FRONTEND'], 'noninteractive')

    def test_release_tag_requires_revision(self):
        for tag in ['v0.5.20', '0.5.20', 'v0.5.20-', 'v0.5.20-01']:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                m.version(tag)
        self.assertEqual(m.version('v0.5.19-5'), (0, 5, 19, 5))

    def test_scheduled_run_waits_per_host_before_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            machine = Path(tmp)/'machine-id'
            machine.write_text('0123456789abcdef\n')
            with patch.object(m, 'MACHINE_ID', machine), patch.object(m.socket, 'gethostname', return_value='host-a'):
                first = m.scheduled_delay()
                self.assertEqual(first, m.scheduled_delay())
                self.assertTrue(0 <= first < m.SPREAD_SECONDS)
            delays = set()
            for i in range(20):
                with patch.object(m, 'MACHINE_ID', Path(tmp)/'missing'), patch.object(m.socket, 'gethostname', return_value='host-%d' % i):
                    delays.add(m.scheduled_delay())
            self.assertGreater(len(delays), 10)
            cron = Path(tmp)/'cron'
            argv = ['helper', '0.5.17-2', '--scheduled']
            with patch.object(m, 'CRON_FILE', cron), patch.object(m.os, 'geteuid', return_value=0), patch.object(m.sys, 'argv', argv), patch.object(m.time, 'sleep') as sleep, patch.object(m, 'upgrade') as upgrade:
                m.main()  # Disabled schedule: no delay and no download.
                sleep.assert_not_called()
                upgrade.assert_not_called()
                cron.write_text('enabled\n')
                events = []
                sleep.side_effect = lambda seconds: events.append('sleep')
                real_open = open
                def lock_open(path, *a, **k):
                    if str(path).endswith('autoupgrade.lock'):
                        events.append('lock')
                        return real_open(Path(tmp)/'lock', *a, **k)
                    return real_open(path, *a, **k)
                with patch.object(m, 'scheduled_delay', return_value=17), patch('builtins.open', lock_open), patch.object(m, 'installation_kind', return_value='deb'), patch.object(m, 'credential', return_value=''):
                    m.main()
                sleep.assert_called_once_with(17)
                self.assertEqual(events, ['sleep', 'lock'])
                upgrade.assert_called_once()

    def test_bad_release_missing_checksum_and_hash(self):
        for bad in ['draft', 'prerelease', 'missing', 'checksum', 'hash', 'tag']:
            with self.subTest(bad=bad), patch.object(m, 'download', side_effect=self.download), patch.object(m.subprocess, 'run') as run:
                original = self.release.copy()
                checksum = self.checksum
                if bad in ('draft', 'prerelease'):
                    self.release[bad] = True
                elif bad == 'missing':
                    self.release['assets'] = []
                elif bad == 'tag':
                    self.release['tag_name'] = 'invalid'
                elif bad == 'checksum':
                    self.checksum = b'<html>not a checksum</html>'
                else:
                    self.checksum = ('0'*64+'  '+self.name).encode()
                with self.assertRaises(ValueError):
                    m.upgrade('0.5.17-2', 'deb', '')
                run.assert_not_called()
                self.release = original
                self.checksum = checksum

    def test_deb_validation_before_apt_and_token_removed(self):
        with patch.object(m, 'download', side_effect=self.download), patch.object(m, 'validate_deb') as validate, patch.object(m.subprocess, 'run') as run, patch.dict(os.environ, {'UPDATES_MONITOR_GITHUB_TOKEN': 'test-secret'}):
            m.upgrade('0.5.17-2', 'deb', 'test-secret')
            validate.assert_called_once()
            args, kwargs = run.call_args
            self.assertEqual(args[0][:3], ['apt-get', 'install', '-y'])
            self.assertNotIn('UPDATES_MONITOR_GITHUB_TOKEN', kwargs['env'])
            self.assertFalse(Path(args[0][-1]).exists())
        with patch.object(m, 'download', side_effect=self.download), patch.object(m, 'validate_deb', side_effect=ValueError('HTML')), patch.object(m.subprocess, 'run') as run:
            with self.assertRaises(ValueError):
                m.upgrade('0.5.17-2', 'deb', '')
            run.assert_not_called()

    def test_deb_inspection_scripts_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work/'control').mkdir()
            (work/'control/postinst').write_text('exit 0')
            with patch.object(m.subprocess, 'run') as run, patch.object(m, 'command', side_effect=['updates-monitor', '0.5.19-5', 'all']):
                m.validate_deb(work/'test.deb', '0.5.19-5', work)
                commands = [call.args[0] for call in run.call_args_list]
                self.assertEqual([cmd[1] for cmd in commands[:3]], ['--info', '--control', '--extract'])
                self.assertEqual(commands[3][:2], ['sh', '-n'])
            with patch.object(m.subprocess, 'run'), patch.object(m, 'command', side_effect=['other', '0.5.19-5', 'all']):
                with self.assertRaises(ValueError):
                    m.validate_deb(work/'test.deb', '0.5.19-5', work)

    def test_enable_disable_schedule_and_private_token(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(m, 'CRON_FILE', Path(tmp)/'cron'), patch.object(m, 'TOKEN_FILE', Path(tmp)/'token'), patch.object(m.subprocess, 'run') as run:
            with patch.dict(os.environ, {'UPDATES_MONITOR_GITHUB_TOKEN': 'test-secret'}):
                self.assertEqual(m.credential(), 'test-secret')
            self.assertEqual(m.TOKEN_FILE.stat().st_mode & 0o777, 0o600)
            m.enable_schedule('deb')
            self.assertIn('0 */12 * * * root /usr/sbin/updates-monitor auto-upgrade --scheduled', m.CRON_FILE.read_text())
            self.assertNotIn('test-secret', m.CRON_FILE.read_text())
            before = m.CRON_FILE.read_text()
            m.enable_schedule('deb')
            self.assertEqual(m.CRON_FILE.read_text(), before)
            self.assertEqual(m.CRON_FILE.stat().st_mode & 0o777, 0o644)
            with patch.object(m.os, 'geteuid', return_value=0), patch.object(m.sys, 'argv', ['helper', '0.5.17-2', '--disable']), patch.object(m, 'upgrade') as upgrade:
                m.main()
                m.main()  # Disabling twice succeeds.
                upgrade.assert_not_called()
            self.assertFalse(m.CRON_FILE.exists())
            self.assertTrue(m.TOKEN_FILE.exists())

    def test_redirect_does_not_leak_token(self):
        req = urllib.request.Request(m.API+'/releases/assets/1', headers={'Authorization': 'Bearer test-secret'})
        redirected = m.Redirect().redirect_request(req, None, 302, '', {}, 'https://release-assets.githubusercontent.com/example')
        self.assertFalse(redirected.has_header('Authorization'))
        with self.assertRaises(ValueError):
            m.Redirect().redirect_request(req, None, 302, '', {}, 'http://example.com/file')

    def test_cli_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            helper = work/'helper.py'
            helper.write_text('import sys\nprint("|".join(sys.argv[1:]))\n')
            cli = work/'cli'
            cli.write_text((ROOT/'updates-monitor').read_text().replace('[[ $EUID == 0 ]]', '[[ 1 == 1 ]]').replace('/usr/local/lib/updates-monitor/autoupgrade.py', str(helper)))
            current = (ROOT/'VERSION').read_text().strip()
            for args, expected in [(['auto-upgrade'], current), (['no-auto-upgrade'], current+'|--disable'), (['auto-upgrade', '--scheduled'], current+'|--scheduled'), (['--lang', 'en', 'auto-upgrade'], current), (['autoupgrade'], current), (['no-autoupgrade'], current+'|--disable'), (['autoupgrade', '--scheduled'], current+'|--scheduled')]:
                result = subprocess.run(['bash', str(cli)]+args, capture_output=True, universal_newlines=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
            for command in ['auto-upgrade', 'autoupgrade', 'no-auto-upgrade', 'no-autoupgrade']:
                result = subprocess.run(['bash', str(cli), command, 'extra'], capture_output=True, universal_newlines=True)
                self.assertEqual(result.returncode, 2)
            for lang in ['en','pl']:
                result = subprocess.run(['bash',str(cli),'--lang',lang,'--help'],capture_output=True,text=True)
                self.assertEqual(result.returncode,0)
                self.assertIn('auto-upgrade | no-auto-upgrade',result.stdout)
                self.assertNotIn('autoupgrade',result.stdout)

    def test_network_failure_does_not_install(self):
        with patch.object(m, 'download', side_effect=OSError('offline')), patch.object(m.subprocess, 'run') as run:
            with self.assertRaises(OSError):
                m.upgrade('0.5.17-2', 'deb', '')
            run.assert_not_called()

    def test_status_version_comparison_without_updates_or_schedule_changes(self):
        for current, expected in [('0.5.17-2', 'Aktualizacja updates-monitor dostępna (0.5.19-5)'),
                                  ('0.5.19-5', 'Zainstalowana jest aktualna wersja.'),
                                  ('0.5.20-1', 'Zainstalowana wersja jest nowsza od wydania GitHub.')]:
            output = io.StringIO()
            with patch.object(m, 'download', side_effect=self.download), patch.object(m, 'credential', return_value='') as credential, patch.object(m, 'atomic_write') as write, patch.object(m.subprocess, 'run') as run, patch('sys.stdout', output):
                self.assertEqual(m.check_status(current), 0)
                self.assertIn(expected, output.getvalue())
                self.assertIn('GitHub:        0.5.19-5', output.getvalue())
                credential.assert_called_once_with(persist=False)
                write.assert_not_called()
                run.assert_not_called()

    def test_status_reports_unknown_on_network_or_release_errors(self):
        for failure in [OSError('offline'), ValueError('invalid release')]:
            output = io.StringIO()
            with patch.object(m, 'credential', return_value=''), patch.object(m, 'download', side_effect=failure), patch('sys.stdout', output):
                self.assertEqual(m.check_status('0.5.17-2'), 1)
                self.assertIn('Stan:         nieznany', output.getvalue())
                self.assertNotIn('aktualna wersja', output.getvalue())

    def test_status_environment_token_is_not_saved(self):
        with patch.dict(os.environ, {'UPDATES_MONITOR_GITHUB_TOKEN': 'test-secret'}), patch.object(m, 'atomic_write') as write:
            self.assertEqual(m.credential(persist=False), 'test-secret')
            write.assert_not_called()

    def test_rpm_installer(self):
        name = 'updates-monitor-0.5.19-5.noarch.rpm'
        self.release['assets'] = [{'name': asset, 'url': m.API+'/releases/assets/'+str(i)} for i, asset in enumerate([name, name+'.sha256'])]
        self.checksum = (hashlib.sha256(self.payload).hexdigest()+'  '+name).encode()
        with patch.object(m, 'download', side_effect=self.download), patch.object(m, 'command', return_value='updates-monitor 0.5.19-5 noarch'), patch.object(m.subprocess, 'run') as run:
            m.upgrade('0.5.17-2', 'rpm', '')
            self.assertEqual(run.call_args.args[0][0], 'dnf')

    def test_unsupported_format_cannot_download_install_or_enable_schedule(self):
        for kind in ['run', 'unknown']:
            with self.subTest(kind=kind), patch.object(m, 'download') as download, patch.object(m.subprocess, 'run') as run, patch.object(m, 'atomic_write') as write:
                with self.assertRaises(ValueError):
                    m.upgrade('0.5.17-2', kind, '')
                with self.assertRaises(ValueError):
                    m.enable_schedule(kind)
                download.assert_not_called()
                run.assert_not_called()
                write.assert_not_called()

    def test_detects_native_package_directories_only(self):
        for directory,kind in [('/usr/lib/updates-monitor','deb'),('/usr/libexec/updates-monitor','rpm')]:
            with patch.object(m, '__file__', directory+'/autoupgrade.py'):
                self.assertEqual(m.installation_kind(),kind)
        with patch.object(m, '__file__', '/usr/local/lib/updates-monitor/autoupgrade.py'):
            with self.assertRaises(ValueError):
                m.installation_kind()


if __name__ == '__main__':
    unittest.main()
