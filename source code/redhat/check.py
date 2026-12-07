#!/usr/bin/python3
"""Report DNF upgrade candidates and security advisories to Zabbix."""
import datetime
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from updates_monitor_i18n import tr
import tempfile
import time
import urllib.request

VERSION = '0.5.19-7'
STATE = Path('/run/updates-monitor/state.json')
EMPTY = {'monitor_version': VERSION, 'regular': 0, 'security': 0, 'kernel_security': 0, 'valid': 0, 'checked_at': 0}
KERNEL = re.compile(r'^kernel(?:-|$)')
PACKAGE = re.compile(r'^[A-Za-z0-9_+.-]+\.[A-Za-z0-9_]+$')
NUMBER = re.compile(r'[0-9]+(?:[.][0-9]+)?')
# Release lists published by each vendor: os-release ID -> (name, kind, URL).
VENDORS = {
    'rhel': ('Red Hat Enterprise Linux', 'redhat',
             'https://access.redhat.com/product-life-cycles/api/v1/products?name=Red%20Hat%20Enterprise%20Linux'),
    'almalinux': ('AlmaLinux', 'directory', 'https://repo.almalinux.org/almalinux/'),
    'rocky': ('Rocky Linux', 'directory', 'https://dl.rockylinux.org/pub/rocky/'),
    'centos': ('CentOS Stream', 'stream', 'https://mirror.stream.centos.org/'),
    'ol': ('Oracle Linux', 'oracle', 'https://yum.oracle.com/oracle-linux-isos.html'),
    'fedora': ('Fedora', 'fedora', 'https://bodhi.fedoraproject.org/releases/?state=current&rows_per_page=100'),
}


def query(*args):
    result = subprocess.run(['/usr/bin/dnf', '-q', '--setopt=skip_if_unavailable=False', *args],
                            check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            universal_newlines=True, timeout=900, env=dict(os.environ, LC_ALL='C'))
    return result.stdout


def candidates(output):
    result = set()
    for line in output.splitlines():
        line = line.strip()
        if not PACKAGE.fullmatch(line):
            raise ValueError(tr('Nieoczekiwany wynik DNF: ') + line)
        result.add(line)
    return result


def read_os_release():
    values = {}
    for line in Path('/etc/os-release').read_text(encoding='utf-8').splitlines():
        if '=' not in line or line.startswith('#'):
            continue
        key, value = line.split('=', 1)
        words = shlex.split(value)
        values[key] = words[0] if len(words) == 1 else ''
    return values


def fetch(url):
    # Some vendor sites reject the default Python client name.
    request = urllib.request.Request(url, headers={'User-Agent': 'updates-monitor/' + VERSION})
    with urllib.request.urlopen(request, timeout=15) as response:
        return response.read(4 * 1024 * 1024).decode('utf-8', 'replace')


def version_key(version):
    return tuple(int(part) for part in version.split('.'))


def vendor_releases(kind, url):
    """Return the released versions (e.g. '9.6', '10') listed by the vendor."""
    text = fetch(url)
    if kind == 'redhat':
        versions = []
        for entry in json.loads(text)['data'][0]['versions']:
            ga = next((p.get('end_date', '') for p in entry.get('phases', []) if p.get('name') == 'General availability'), '')
            # Announced releases with a future date are not available yet.
            if NUMBER.fullmatch(entry.get('name', '')) and re.match(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', ga) and \
                    ga[:10] <= datetime.date.today().isoformat():
                versions.append(entry['name'])
    elif kind == 'directory':
        versions = re.findall(r'href="([0-9]+(?:[.][0-9]+)?)/"', text)
    elif kind == 'stream':
        versions = re.findall(r'href="([0-9]+)-stream/"', text)
    elif kind == 'oracle':
        versions = ['%s.%s' % m for m in re.findall(r'/OL([0-9]+)/u([0-9]+)/', text)]
    else:
        versions = [r['version'] for r in json.loads(text)['releases']
                    if r.get('id_prefix') == 'FEDORA' and re.fullmatch(r'F[0-9]+', r.get('name', ''))
                    and r.get('state') == 'current']
    versions = [v for v in versions if NUMBER.fullmatch(v)]
    if not versions:
        raise ValueError(tr('Brak listy wydań na stronie producenta: ') + url)
    return versions


def newest(versions, major):
    return max((v for v in versions if version_key(v)[0] == major), key=version_key, default='')


def distribution_status():
    # Unknown is separate from "no upgrade" and never closes an existing alert.
    result = {'dist_upgrade_available': 2, 'dist_upgrade_current': '', 'dist_upgrade_target': '',
              'dist_upgrade_latest': '', 'dist_upgrade_source': '', 'dist_upgrade_error': '',
              'dist_upgrade_checked_at': int(time.time())}
    try:
        release = read_os_release()
        distro = release.get('ID', '')
        current = release.get('VERSION_ID', '')
        result['dist_upgrade_current'] = release.get('PRETTY_NAME', '') or (distro + ' ' + current).strip()
        if distro not in VENDORS:
            raise ValueError(tr('Wykrywanie wydania obsługuje RHEL, AlmaLinux, Rocky Linux, CentOS Stream, Oracle Linux i Fedorę'))
        name, kind, url = VENDORS[distro]
        result['dist_upgrade_source'] = url.split('/')[2]
        if not NUMBER.fullmatch(current):
            raise ValueError(tr('Nieznana wersja systemu: ') + current)
        installed = version_key(current)[0]
        versions = vendor_releases(kind, url)
        latest = max(versions, key=version_key)
        result['dist_upgrade_latest'] = name + ' ' + latest
        if version_key(latest)[0] <= installed:
            result['dist_upgrade_available'] = 0
        else:
            # Major upgrades (Leapp, ELevate, dnf system-upgrade) go one release at a time.
            target = newest(versions, installed + 1)
            if not target:
                raise ValueError(tr('Brak potwierdzonej ścieżki do następnego wydania: ') + name + ' ' + latest)
            result.update(dist_upgrade_available=1, dist_upgrade_target=name + ' ' + target)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        result['dist_upgrade_error'] = str(exc)[:400]
    return result


def check():
    query('makecache', '--refresh')
    fmt = '%{name}.%{arch}'
    all_updates = candidates(query('repoquery', '--upgrades', '--latest-limit=1', '--qf', fmt))
    security = candidates(query('repoquery', '--upgrades', '--latest-limit=1', '--security', '--qf', fmt))
    security &= all_updates
    kernel = {p for p in all_updates if KERNEL.match(p.rsplit('.', 1)[0])}
    return {'monitor_version': VERSION, 'regular': len(all_updates - security - kernel), 'security': len(security - kernel),
                       'kernel_security': len(kernel), 'valid': 1, 'checked_at': int(time.time()),
                       **distribution_status()}


def write_state(value):
    STATE.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    if Path('/sys/fs/selinux/enforce').exists():
        subprocess.run(['/usr/sbin/restorecon', str(STATE.parent)], check=True)
    fd, tmp = tempfile.mkstemp(prefix='.state-', dir=STATE.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as output:
            json.dump(value, output, separators=(',', ':'))
            output.write('\n')
        os.chmod(tmp, 0o644)
        os.replace(tmp, STATE)
        if Path('/sys/fs/selinux/enforce').exists():
            subprocess.run(['/usr/sbin/restorecon', str(STATE)], check=True)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


if __name__ == '__main__':
    try:
        result = check()
    except Exception as exc:
        print(tr('Błąd kontroli aktualizacji:'), exc, file=sys.stderr)
        try:
            result = json.loads(STATE.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            result = dict(EMPTY)
        result['monitor_version'] = VERSION
        result['valid'] = 0
        write_state(result)
        sys.exit(1)
    write_state(result)
    print(json.dumps(result, ensure_ascii=False))
