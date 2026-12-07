#!/usr/bin/env python3
"""Check pre-install guards with real shell execution and isolated agent evidence."""
import errno
import os
from pathlib import Path
import pty
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    bindir = base / 'bin'
    bindir.mkdir()
    preinst = (ROOT / 'debian/preinst').read_text()
    preinst = preinst.replace('/usr/local/lib/updates-monitor/check.py', str(base / 'old-install'))
    rpm = (ROOT / 'redhat/updates-monitor.spec').read_text().split('\n%pre\n', 1)[1].split('\n%post\n', 1)[0]
    # Each package asks only its own package manager: the RPM never calls dpkg-query.
    sources = {'dpkg-query': [('DEB', preinst)], 'rpm': [('RPM', rpm)]}
    assert 'dpkg' not in rpm, rpm
    for manager in ('dpkg-query', 'rpm'):
        command = bindir / manager
        if manager == 'dpkg-query':
            command.write_text('''#!/bin/sh
[ "$3" = "$TEST_AGENT_PACKAGE" ] || exit 1
printf '%s' "$TEST_PACKAGE_STATE"
''')
        else:
            command.write_text('''#!/bin/sh
[ "$3" = "$TEST_AGENT_PACKAGE" ] && [ "$TEST_PACKAGE_STATE" = installed ]
''')
        command.chmod(0o755)
        for name, source in sources[manager]:
            script = base / 'preinstall'
            script.write_text(source)
            for evidence, state, accepted in [('', '', False), ('zabbix-agent', 'config-files', False),
                                               ('zabbix-agent', 'installed', True),
                                               ('zabbix-agent2', 'installed', True)]:
                env = dict(os.environ, PATH=str(bindir), UPDATES_MONITOR_LANG='en',
                           TEST_AGENT_PACKAGE=evidence, TEST_PACKAGE_STATE=state)
                result = subprocess.run(['/bin/sh', str(script), 'install'], env=env,
                                        capture_output=True, text=True)
                assert result.returncode == (0 if accepted else 1), (manager, name, evidence, state, result)
                assert ('Installation aborted.' in result.stderr) == (not accepted), result
            for binary in ('zabbix_agentd', 'zabbix_agent2'):
                agent = bindir / binary
                agent.write_text('#!/bin/sh\nexit 0\n')
                agent.chmod(0o755)
                env.update(TEST_AGENT_PACKAGE='', TEST_PACKAGE_STATE='')
                result = subprocess.run(['/bin/sh', str(script), 'install'], env=env,
                                        capture_output=True, text=True)
                assert result.returncode == 0, (manager, name, binary, result)
                agent.unlink()
            for language in ('pl', 'en'):
                for no_color in (False, True):
                    env.update(UPDATES_MONITOR_LANG=language, TERM='xterm')
                    env.pop('NO_COLOR', None)
                    if no_color:
                        env['NO_COLOR'] = '1'
                    master, slave = pty.openpty()
                    try:
                        proc = subprocess.Popen(['/bin/sh', str(script), 'install'], env=env,
                                                stdout=slave, stderr=slave)
                        os.close(slave)
                        output = b''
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
                    assert (b'\033[31m' in output) == (not no_color), (manager, name, language, no_color, output)
                    expected = 'Instalacja przerwana.' if language == 'pl' else 'Installation aborted.'
                    assert expected.encode() in output, output
        command.unlink()
print('OK: DEB/RPM reject missing or removed agents, accept both variants, and render PL/EN red errors')
