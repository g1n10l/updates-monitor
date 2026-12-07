#!/usr/bin/env python3
"""Red Hat family: installed release from os-release, newer release from the vendor's site."""
import datetime
import importlib.util
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['UPDATES_MONITOR_LANG'] = 'pl'
spec = importlib.util.spec_from_file_location('redhat_distribution', ROOT / 'redhat/check.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

future = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
REDHAT = json.dumps({'data': [{'versions': [
    {'name': '11', 'phases': [{'name': 'General availability', 'end_date': future + 'T00:00:00.000Z'}]},
    {'name': '10', 'phases': [{'name': 'General availability', 'end_date': '2025-05-20T00:00:00.000Z'}]},
    {'name': '9', 'phases': [{'name': 'General availability', 'end_date': '2022-05-18T00:00:00.000Z'}]},
    {'name': '8', 'phases': [{'name': 'General availability', 'end_date': '2019-05-07T00:00:00.000Z'}]}]}]})
DIRECTORY = ''.join('<a href="%s/">%s/</a>\n' % (v, v) for v in ['10', '10.0', '10.3', '8', '8.10', '9', '9.6', '9.9', 'vault'])
STREAM = '<a href="9-stream/">9-stream/</a> <a href="10-stream/">10-stream/</a>'
ORACLE = ''.join('<a href="https://yum.oracle.com/ISOS/OracleLinux/OL%s/u%s/x86_64/x.iso">' % v for v in [('8', '10'), ('9', '6'), ('10', '3')])
FEDORA = json.dumps({'releases': [{'name': n, 'id_prefix': p, 'version': v, 'state': s} for n, p, v, s in [
    ('F44', 'FEDORA', '44', 'current'), ('F45', 'FEDORA', '45', 'current'), ('F46', 'FEDORA', '46', 'pending'),
    ('F45F', 'FEDORA-FLATPAK', '45', 'current'), ('EPEL-10.3', 'FEDORA-EPEL', '10.3', 'current')]]})
PAGES = {'redhat': REDHAT, 'directory': DIRECTORY, 'stream': STREAM, 'oracle': ORACLE, 'fedora': FEDORA}


def status(distro, version, page=None, pretty=None):
    release = {'ID': distro, 'VERSION_ID': version, 'PRETTY_NAME': pretty or distro + ' ' + version}
    kind = m.VENDORS.get(distro, (None, None))[1]
    with patch.object(m, 'read_os_release', return_value=release), \
            patch.object(m, 'fetch', side_effect=page if isinstance(page, Exception) else lambda url: page if page is not None else PAGES[kind]):
        return m.distribution_status()


# The installed release is always reported, also when the check fails.
r = status('almalinux', '9.5', pretty='AlmaLinux 9.5 (Teal Serval)')
assert r['dist_upgrade_current'] == 'AlmaLinux 9.5 (Teal Serval)', r
assert (r['dist_upgrade_available'], r['dist_upgrade_target'], r['dist_upgrade_latest']) == (1, 'AlmaLinux 10.3', 'AlmaLinux 10.3'), r
assert r['dist_upgrade_source'] == 'repo.almalinux.org' and r['dist_upgrade_error'] == '', r
# No newer major release: report the vendor's newest release instead of a target.
r = status('rocky', '10.3')
assert (r['dist_upgrade_available'], r['dist_upgrade_target'], r['dist_upgrade_latest']) == (0, '', 'Rocky Linux 10.3'), r
r = status('rocky', '10.0')
assert (r['dist_upgrade_available'], r['dist_upgrade_latest']) == (0, 'Rocky Linux 10.3'), r
# Only the next major release is a target.
r = status('almalinux', '8.10')
assert (r['dist_upgrade_available'], r['dist_upgrade_target'], r['dist_upgrade_latest']) == (1, 'AlmaLinux 9.9', 'AlmaLinux 10.3'), r
r = status('almalinux', '8.10', '<a href="8.10/">8.10/</a> <a href="10.3/">10.3/</a>')
assert r['dist_upgrade_available'] == 2 and 'ścieżki' in r['dist_upgrade_error'], r
# RHEL: releases with a future GA date are not available yet.
r = status('rhel', '9.6')
assert (r['dist_upgrade_available'], r['dist_upgrade_target']) == (1, 'Red Hat Enterprise Linux 10'), r
r = status('rhel', '10.1')
assert (r['dist_upgrade_available'], r['dist_upgrade_latest']) == (0, 'Red Hat Enterprise Linux 10'), r
r = status('centos', '9')
assert (r['dist_upgrade_available'], r['dist_upgrade_target']) == (1, 'CentOS Stream 10'), r
r = status('ol', '9.6')
assert (r['dist_upgrade_available'], r['dist_upgrade_target']) == (1, 'Oracle Linux 10.3'), r
# Fedora: pending, Flatpak and EPEL entries are ignored.
r = status('fedora', '43')
assert (r['dist_upgrade_available'], r['dist_upgrade_target'], r['dist_upgrade_latest']) == (1, 'Fedora 44', 'Fedora 45'), r
r = status('fedora', '45')
assert (r['dist_upgrade_available'], r['dist_upgrade_latest']) == (0, 'Fedora 45'), r
# Unknown states keep the installed release and never claim "no upgrade".
for args in [('almalinux', '9.5', OSError('offline')), ('almalinux', '9.5', '<html>maintenance</html>'),
             ('rhel', '9.6', '{"data": []}'), ('fedora', '45', 'not json'), ('almalinux', 'rawhide', None)]:
    r = status(*args)
    assert r['dist_upgrade_available'] == 2 and r['dist_upgrade_error'] and r['dist_upgrade_current'], (args, r)
r = status('opensuse-leap', '15.6')
assert r['dist_upgrade_available'] == 2 and r['dist_upgrade_current'] == 'opensuse-leap 15.6' and 'RHEL' in r['dist_upgrade_error'], r
print('OK: RHEL, AlmaLinux, Rocky, CentOS Stream, Oracle Linux, Fedora; current, latest, next release only and unknown states')
