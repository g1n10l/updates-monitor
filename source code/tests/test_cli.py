#!/usr/bin/env python3
"""Exercise control commands without touching system services or APT."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    state = d / 'state.json'
    state.write_text(json.dumps({'regular': 2, 'security': 3, 'kernel_security': 1,
                                 'valid': 1, 'checked_at': 1793870000}))
    source = (ROOT / 'updates-monitor').read_text().replace('[[ $EUID == 0 ]]', '[[ 1 == 1 ]]')
    source = source.replace('/usr/local/lib/updates-monitor/scheduler.py', str(d / 'scheduler'))
    self_update_cron = d / 'self-update-cron'
    source = source.replace('/etc/cron.d/updates-monitor-autoupgrade', str(self_update_cron))
    # Keep the translation module beside the scheduler, as in an installed package.
    (d / 'updates_monitor_i18n.py').write_bytes((ROOT / 'updates_monitor_i18n.py').read_bytes())
    source = source.replace('/run/updates-monitor/state.json', str(state))
    source = source.replace('/usr/local/lib/updates-monitor/autoupgrade.py', str(d / 'autoupgrade.py'))
    (d / 'autoupgrade.py').write_text('''import os, sys
assert sys.argv[2] == '--check'
print('WERSJA UPDATES-MONITOR')
if os.environ.get('TEST_VERSION_CHECK_FAIL'):
    print('Stan: nieznany')
    sys.exit(1)
print('Aktualizacja updates-monitor dostępna (0.5.19-5)')
''')
    (d / 'cli').write_text(source)
    fake = {
        'zabbix_agentd': 'exit 0',
        'dpkg-query': 'exit 1',
        'rpm': 'exit 1',
        'systemctl': '''printf "systemctl %s\\n" "$*" >> "$TEST_LOG"
case "$1" in
 start) [[ $* == *updates-monitor.service* ]] && exit "${TEST_START:-0}"; exit 0;;
 is-active) if [[ "$2" == cron.service ]]; then echo active; else echo inactive; fi;;
esac''',
        'scheduler': '''printf "scheduler %s\\n" "$*" >> "$TEST_LOG"
if [[ "$1" == show ]]; then printf '%s\\n' '{"enabled":true,"interval":"6h","cron_active":true}'; fi
if [[ "$1" == reboot-status ]]; then printf '%s\\n' "${TEST_REBOOT:-}"; fi
exit 0''',
        'journalctl': '''printf 'journalctl\\n' >> "$TEST_LOG"
echo 'Przykładowy błąd usługi' ''',
    }
    for name, body in fake.items():
        p = d / name
        p.write_text('#!/bin/bash\n' + body + '\n')
        p.chmod(0o755)
    env = dict(os.environ, UPDATES_MONITOR_LANG='pl', PATH=tmp + ':' + os.environ['PATH'], TEST_LOG=str(d / 'log'), TEST_REBOOT=json.dumps({'reboot_required': 0, 'kernel_update_pending': 0}))
    for action in ('status',):
        (d / 'log').write_text('')
        result = subprocess.run(['bash', str(d / 'cli'), action], env=env, text=True, capture_output=True)
        lines = (d / 'log').read_text().splitlines()
        assert result.returncode == 0, (action, result.stdout, result.stderr)
        if action == 'status':
            assert 'Interwał:   6h' in result.stdout and 'Cron:       active' in result.stdout
            assert 'Regularne:' in result.stdout and 'Restart niewymagany' in result.stdout
            assert 'Aktualizacja updates-monitor dostępna (0.5.19-5)' in result.stdout
            assert 'Razem:' not in result.stdout
            assert result.stdout.splitlines()[0].startswith('UPDATES MONITOR ' + (ROOT/'VERSION').read_text().strip()), result.stdout
            assert 'journalctl' not in lines
            assert not any(line.startswith('scheduler enable') for line in lines)
    # The explicit command option overrides the environment; all layouts retain counts.
    for args, override, expected in [(['--lang', 'en', 'status'], 'pl', 'PACKAGES TO INSTALL'),
                                     (['--lang', 'pl', 'status'], 'en', 'PAKIETY DO ZAINSTALOWANIA'),
                                     (['status'], 'en', 'PACKAGES TO INSTALL')]:
        localized = dict(env, UPDATES_MONITOR_LANG=override)
        current = subprocess.run(['bash', str(d / 'cli')]+args, env=localized, text=True, capture_output=True)
        assert current.returncode == 0 and expected in current.stdout, current
        assert current.stdout.splitlines()[0].startswith('UPDATES MONITOR ')
        if override == 'en' and args == ['status']:
            assert 'SUMMARY' in current.stdout and 'No reboot required' in current.stdout
            assert 'Regular:' in current.stdout and 'Security:' in current.stdout
            assert 'PODSUMOWANIE' not in current.stdout and 'Razem:' not in current.stdout
    # Self-updates default to off; status must not opt the user in.
    for language, disabled, enabled in [('pl','  Wyłączona','  Włączona'),('en','  Disabled','  Enabled')]:
        localized = dict(env, UPDATES_MONITOR_LANG=language)
        absent = subprocess.run(['bash', str(d/'cli'),'status'],env=localized,text=True,capture_output=True)
        assert absent.returncode==0 and disabled in absent.stdout, absent
        assert 'sudo updates-monitor auto-upgrade' in absent.stdout
        assert not self_update_cron.exists()
        assert '\033[' not in absent.stdout
        self_update_cron.write_text('0 */12 * * * root /usr/sbin/updates-monitor auto-upgrade --scheduled\n')
        active = subprocess.run(['bash', str(d/'cli'),'status'],env=localized,text=True,capture_output=True)
        assert active.returncode==0 and enabled in active.stdout and disabled not in active.stdout, active
        assert '00:00' in active.stdout and '12:00' in active.stdout
        self_update_cron.unlink()
    # Verify real terminal colour output and the NO_COLOR override.
    import errno, pty
    for no_color in [False,True]:
        master, slave = pty.openpty()
        localized = dict(env, TERM='xterm', UPDATES_MONITOR_LANG='pl')
        localized.pop('NO_COLOR',None)
        if no_color: localized['NO_COLOR']='1'
        proc = subprocess.Popen(['bash',str(d/'cli'),'status'],stdout=slave,stderr=subprocess.PIPE,env=localized)
        os.close(slave)
        output=b''
        try:
            while True:
                try: chunk=os.read(master,4096)
                except OSError as exc:
                    if exc.errno==errno.EIO:break
                    raise
                if not chunk:break
                output+=chunk
        finally:os.close(master)
        assert proc.wait(timeout=10)==0,proc.stderr.read()
        proc.stderr.close()
        assert (b'\x1b[31m' in output)==(not no_color),output
        assert 'Wyłączona' in output.decode()
    for args in [['--lang'], ['--lang', 'xx', 'status']]:
        invalid = subprocess.run(['bash', str(d / 'cli')]+args, env=env, capture_output=True, text=True)
        assert invalid.returncode == 2, invalid
    for available, target, expected in [(1, 'Debian 14 (forky)', 'dostępna aktualizacja dystrybucji'),
                                         (0, '', 'brak nowszego wydania'), (2, '', 'Stan:      nieznany')]:
        payload = json.loads(state.read_text())
        payload.update(dist_upgrade_available=available, dist_upgrade_current='Debian 13', dist_upgrade_target=target)
        state.write_text(json.dumps(payload))
        current = subprocess.run(['bash', str(d / 'cli'), 'status'], env=env, text=True, capture_output=True)
        assert current.returncode == 0 and expected in current.stdout, current.stdout
        if target: assert target in current.stdout
        assert 'Najnowsza:' not in current.stdout and 'Źródło:' not in current.stdout
    # Red Hat family: without a newer release the vendor's newest release is shown.
    for available, target, latest, shown in [(0, '', 'AlmaLinux 9.9', True), (1, 'AlmaLinux 10.3', 'AlmaLinux 10.3', False),
                                             (1, 'AlmaLinux 9.9', 'AlmaLinux 10.3', True)]:
        payload = json.loads(state.read_text())
        payload.update(dist_upgrade_available=available, dist_upgrade_current='AlmaLinux 9.6 (Sage Margay)',
                       dist_upgrade_target=target, dist_upgrade_latest=latest, dist_upgrade_source='repo.almalinux.org')
        state.write_text(json.dumps(payload))
        current = subprocess.run(['bash', str(d / 'cli'), 'status'], env=env, text=True, capture_output=True)
        assert current.returncode == 0 and 'Obecna:    AlmaLinux 9.6 (Sage Margay)' in current.stdout, current.stdout
        assert ('Najnowsza: ' + latest in current.stdout) == shown, current.stdout
        assert 'Źródło:    repo.almalinux.org' in current.stdout, current.stdout
    payload = json.loads(state.read_text())
    for key in ('dist_upgrade_latest', 'dist_upgrade_source'):
        payload.pop(key)
    state.write_text(json.dumps(payload))
    for reboot, kernel, expected in [(1, 0, 'wymagany restart systemu'),
                                     (0, 1, 'wymagany restart systemu'),
                                     (0, 2, 'Stan nieznany')]:
        env['TEST_REBOOT'] = json.dumps({'reboot_required': reboot, 'kernel_update_pending': kernel})
        result = subprocess.run(['bash', str(d / 'cli'), 'status'], env=env, text=True, capture_output=True)
        assert result.returncode == 0 and expected in result.stdout, (result.stdout, result.stderr)
    env['TEST_REBOOT'] = json.dumps({'reboot_required': 0, 'kernel_update_pending': 0})
    (d / 'log').write_text('')
    for removed_action in ('start', 'stop'):
        result = subprocess.run(['bash', str(d / 'cli'), removed_action], env=env, text=True, capture_output=True)
        assert result.returncode == 2 and (d / 'log').read_text() == ''
    (d / 'log').write_text('')
    result = subprocess.run(['bash', str(d / 'cli'), 'interval', '30D'], env=env, text=True, capture_output=True)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert (d / 'log').read_text().splitlines() == [
        'scheduler interval 30D', 'scheduler enable 1', 'systemctl start --no-block updates-monitor-scheduler.service']
    (d / 'log').write_text('')
    disabled = subprocess.run(['bash', str(d / 'cli'), 'interval', '0'], env=env, text=True, capture_output=True)
    assert disabled.returncode == 0 and 'wyłączone' in disabled.stdout
    assert (d / 'log').read_text().splitlines() == [
        'scheduler enable 0', 'systemctl start --no-block updates-monitor-scheduler.service']
    env['TEST_VERSION_CHECK_FAIL'] = '1'
    unknown = subprocess.run(['bash', str(d / 'cli'), 'status'], env=env, text=True, capture_output=True)
    assert unknown.returncode == 1 and 'Stan: nieznany' in unknown.stdout
    assert 'Regularne:' in unknown.stdout and 'Interwał:   6h' in unknown.stdout
    del env['TEST_VERSION_CHECK_FAIL']
    env['TEST_START'] = '1'
    result = subprocess.run(['bash', str(d / 'cli'), 'status'], env=env, text=True, capture_output=True)
    assert result.returncode == 1 and 'Przykładowy błąd usługi' in result.stdout
    assert result.stdout.splitlines()[0].startswith('UPDATES MONITOR ' + (ROOT/'VERSION').read_text().strip())
    # Removing the agent must be reported even while other diagnostics run.
    (d / 'zabbix_agentd').unlink()
    env.pop('TEST_START', None)
    for language, message in [('pl', 'Brak zabbix-agent lub zabbix-agent2'),
                              ('en', 'Neither zabbix-agent nor zabbix-agent2')]:
        missing = subprocess.run(['bash', str(d / 'cli'), '--lang', language, 'status'],
                                 env=env, text=True, capture_output=True)
        assert missing.returncode == 1 and message in missing.stderr, missing
        assert 'Version' not in missing.stderr and '0.5.19-5' in missing.stdout
        assert ('Regularne:' if language == 'pl' else 'Regular:') in missing.stdout
    for no_color in (False, True):
        master, slave = pty.openpty()
        localized = dict(env, TERM='xterm', UPDATES_MONITOR_LANG='pl')
        localized.pop('NO_COLOR', None)
        if no_color:
            localized['NO_COLOR'] = '1'
        proc = subprocess.Popen(['bash', str(d / 'cli'), 'status'], stdout=slave,
                                stderr=slave, env=localized)
        os.close(slave)
        output = b''
        try:
            while True:
                try:
                    chunk = os.read(master, 4096)
                except OSError as exc:
                    if exc.errno == errno.EIO:
                        break
                    raise
                if not chunk:
                    break
                output += chunk
        finally:
            os.close(master)
        assert proc.wait(timeout=10) == 1
        expected = 'Brak zabbix-agent lub zabbix-agent2'.encode()
        assert expected in output
        assert (b'\033[31m' + expected in output) == (not no_color), output
print('OK: status, interwał i usunięte polecenia start i stop')
