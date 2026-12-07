#!/usr/bin/env python3
"""The RPM package carries no DEB-only code, and the RPM variant still works."""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['UPDATES_MONITOR_LANG'] = 'pl'
from package_variant import strip

# Marker handling.
source = 'a\nb  # only:deb\nc  # only:rpm\n# begin only:deb\nd\n# end only:deb\n# begin only:rpm\ne\n# end only:rpm\nf\n'
assert strip(source, 'rpm') == 'a\nc  # only:rpm\n# begin only:rpm\ne\n# end only:rpm\nf\n'
assert strip(source, 'deb') == 'a\nb  # only:deb\n# begin only:deb\nd\n# end only:deb\nf\n'
for broken in ('# begin only:deb\nx\n', '# end only:deb\n', '# begin only:deb\n# begin only:rpm\n',
               '# begin only:deb\n# end only:rpm\n'):
    try:
        strip(broken, 'rpm')
    except ValueError:
        pass
    else:
        raise AssertionError('Broken markers accepted: %r' % broken)

DEB_CODE = re.compile(r'dpkg|apt-get|apt_pkg|import apt|DEBIAN_FRONTEND|/run/reboot-required|\.deb([^a-z]|$)|only:deb')
PROGRAMS = ('updates-monitor', 'autoupgrade.py', 'check.py', 'scheduler.py', 'install-message.sh',
            'setup-zabbix-correlation.py', 'updates-monitor.service', 'updates-monitor-scheduler.service',
            'updates-monitor.cron', 'agent.conf')

with tempfile.TemporaryDirectory() as tmp:
    payload = Path(tmp) / 'payload'
    subprocess.run(['bash', str(ROOT / 'redhat/build-rpm.sh'), '--payload-only', str(payload)], check=True)
    for name in PROGRAMS:
        for number, line in enumerate((payload / name).read_text().splitlines(), 1):
            assert not DEB_CODE.search(line), '%s:%d: %s' % (name, number, line)
    spec = (ROOT / 'redhat/updates-monitor.spec').read_text()
    scriptlets = spec.split('\n%pre\n', 1)[1].split('\n%files\n', 1)[0]
    assert not DEB_CODE.search(scriptlets), scriptlets

    def load(name):
        spec = importlib.util.spec_from_file_location('rpm_' + name.replace('.', '_'), payload / name)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    # Auto-upgrade knows only RPM: a DEB asset is never fetched or installed.
    upgrade = load('autoupgrade.py')
    assert upgrade.KINDS == ('rpm',) and upgrade.CRON_SERVICE == {'rpm': 'crond.service'}
    assert not hasattr(upgrade, 'validate_deb')
    try:
        upgrade.upgrade('0.5.19-5', 'deb', '')
    except ValueError:
        pass
    else:
        raise AssertionError('The RPM build accepted a DEB upgrade')

    # Scheduler: DNF decides about reboots and the RPM database about scan freshness,
    # even when a dpkg status file happens to exist on the host.
    scheduler = load('scheduler.py')
    for name in ('DPKG_STATUS', 'DPKG_LOCKS', 'DPKG_SEEN', 'REBOOT_MARKER', 'dpkg_snapshot'):
        assert not hasattr(scheduler, name), name
    assert scheduler.package_snapshot() == (None, False, True)
    base = Path(tmp)
    scheduler.DNF = base / 'dnf'
    scheduler.DNF.touch()
    with patch.object(scheduler.subprocess, 'run', return_value=SimpleNamespace(
            returncode=1, stdout='Reboot is required to fully utilize these updates.')):
        assert scheduler.reboot_required() == 1
    database = base / 'rpmdb.sqlite'
    database.touch()
    os.utime(database, (1000, 1000))
    scheduler.RPM_DATABASES = (database,)
    scheduler.STATE = base / 'state.json'
    scheduler.STATE.write_text('{"valid": 1, "checked_at": 2000}')
    assert scheduler.package_scan_current() == 1
    os.utime(database, (3000, 3000))
    assert scheduler.package_scan_current() == 0

    # The CLI asks rpm about the agent even when dpkg-query is on the PATH.
    bindir = base / 'bin'
    bindir.mkdir()
    (bindir / 'dpkg-query').write_text('#!/bin/sh\nexit 1\n')
    (bindir / 'rpm').write_text('#!/bin/sh\n[ "$3" = zabbix-agent2 ]\n')
    for tool in ('dpkg-query', 'rpm'):
        (bindir / tool).chmod(0o755)
    cli = (payload / 'updates-monitor').read_text()
    function = cli[cli.index('upmon_zabbix_agent() {'):cli.index('\n}\n', cli.index('upmon_zabbix_agent() {')) + 3]
    result = subprocess.run(['/bin/bash', '-c', function + 'upmon_zabbix_agent'], capture_output=True, text=True,
                            env=dict(os.environ, PATH=str(bindir) + ':/usr/bin:/bin'))
    assert result.returncode == 0 and result.stdout == 'zabbix-agent2\n', result
    # %post labels the runtime directory with the policy's Zabbix runtime type, and adds
    # no rule when the policy has none (AlmaLinux 10: /run/zabbix is plain var_run_t).
    assert 'zabbix_runtime_t' not in spec and '%defattr(-,root,root,-)' in spec
    post = spec.split('\n%post\n', 1)[1].split('\n%preun\n', 1)[0]
    start = post.index('if [ -e /sys/fs/selinux/enforce ]')
    block = post[start:post.index('\nfi\n', start) + 4]
    enforce, agent = base / 'enforce', base / 'zabbix_agent2.conf'
    enforce.touch(); agent.touch()
    block = block.replace('/sys/fs/selinux/enforce', str(enforce)).replace('/etc/zabbix/', str(base) + '/')
    tools = {'matchpathcon': '#!/bin/sh\n[ -n "$TEST_TYPE" ] && printf "system_u:object_r:%s:s0\\n" "$TEST_TYPE"\nexit 0\n',
             'semanage': '#!/bin/sh\nif [ "$2" = -l ]; then [ "$TEST_EXISTING" = 1 ] && echo "/run/updates-monitor(/.*)?"; exit 0; fi\n'
                         'echo "$*" >> "$TEST_LOG"\n',
             'restorecon': '#!/bin/sh\nexit 0\n'}
    for tool, body in tools.items():
        (bindir / tool).write_text(body)
        (bindir / tool).chmod(0o755)
    log = base / 'semanage.log'
    for policy_type, existing, expected in [('var_run_t', '0', ''), ('', '0', ''),
                                            ('zabbix_var_run_t', '0', 'fcontext -a -t zabbix_var_run_t /run/updates-monitor(/.*)?'),
                                            ('zabbix_var_run_t', '1', 'fcontext -m -t zabbix_var_run_t /run/updates-monitor(/.*)?')]:
        log.write_text('')
        result = subprocess.run(['/bin/sh', '-c', block], capture_output=True, text=True,
                                env=dict(os.environ, PATH=str(bindir) + ':/usr/bin:/bin', TEST_TYPE=policy_type,
                                         TEST_EXISTING=existing, TEST_LOG=str(log)))
        assert result.returncode == 0, (policy_type, result)
        assert log.read_text().strip() == expected, (policy_type, log.read_text())
print('OK: RPM payload has no DEB code; RPM auto-upgrade, reboot, scan freshness, agent check and SELinux type')
