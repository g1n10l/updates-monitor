#!/usr/bin/env python3
"""Run the CLI and translation module extracted from the actual DEB payload."""
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
version = (ROOT / 'VERSION').read_text().strip()
archive = (ROOT.parent / 'install' / ('updates-monitor_' + version + '_all.deb')).read_bytes()
assert archive.startswith(b'!<arch>\n')
offset = 8
while offset < len(archive):
    header = archive[offset:offset + 60]
    size = int(header[48:58])
    name = header[:16].decode().strip().rstrip('/')
    if name == 'data.tar.gz':
        payload = archive[offset + 60:offset + 60 + size]
        break
    offset += 60 + size + size % 2
else:
    raise AssertionError('Missing package payload')
with tarfile.open(fileobj=io.BytesIO(payload), mode='r:gz') as tar:
    cli = tar.extractfile('./usr/sbin/updates-monitor').read().decode()
    translations = tar.extractfile('./usr/lib/updates-monitor/updates_monitor_i18n.py').read()
with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    runtime = d / 'runtime'
    runtime.mkdir()
    (runtime / 'updates_monitor_i18n.py').write_bytes(translations)
    (runtime / 'scheduler.py').write_text('''#!/bin/bash
case "$1" in
 show) echo '{"enabled":true,"interval":"1D","cron_active":true}';;
 reboot-status) echo '{"reboot_required":0,"kernel_update_pending":0}';;
esac
''')
    (runtime / 'scheduler.py').chmod(0o755)
    (runtime / 'autoupgrade.py').write_text("print('Version check stub')\n")
    state = d / 'state.json'
    state.write_text(json.dumps({'regular':2,'security':3,'kernel_security':1,'valid':1,'checked_at':1795950000}))
    # Relocate the installed library and state together. Never inject the source
    # directory into Python's module search path; that hid the original defect.
    cli = cli.replace('[[ $EUID == 0 ]]', '[[ 1 == 1 ]]')
    cli = cli.replace('/usr/lib/updates-monitor/', str(runtime) + '/')
    cli = cli.replace('/run/updates-monitor/state.json', str(state))
    (d / 'cli').write_text(cli)
    (d / 'systemctl').write_text('''#!/bin/bash
case "$1" in
 start) exit 0;;
 is-active) [[ $2 == cron.service ]] && echo active || echo inactive;;
 is-enabled) echo enabled;;
esac
''')
    (d / 'systemctl').chmod(0o755)
    (d / 'zabbix_agent2').write_text('#!/bin/sh\nexit 0\n')
    (d / 'zabbix_agent2').chmod(0o755)
    env = dict(os.environ, PATH=tmp + ':' + os.environ['PATH'])
    env.pop('PYTHONPATH', None)
    for lang,title,regular in [('pl','PAKIETY DO ZAINSTALOWANIA','Regularne:'),('en','PACKAGES TO INSTALL','Regular:')]:
        r = subprocess.run(['bash',str(d / 'cli'),'--lang',lang,'status'],cwd=d,env=env,text=True,capture_output=True)
        assert r.returncode == 0, (lang,r.stdout,r.stderr)
        assert title in r.stdout and regular in r.stdout, r.stdout
        assert r.stdout.splitlines()[0].startswith('UPDATES MONITOR ' + version), r.stdout
        assert 'Traceback' not in r.stderr, r.stderr
print('OK: complete Polish and English status from the DEB CLI and translation module')
