#!/usr/bin/env python3
"""Install a newer stable GitHub release, preserving the installation format."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import stat
import subprocess
import sys
from updates_monitor_i18n import tr
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

API = 'https://api.github.com/repos/g1n10l/updates-monitor'
TOKEN_FILE = Path('/etc/updates-monitor/github-token')
CRON_FILE = Path('/etc/cron.d/updates-monitor-autoupgrade')
MACHINE_ID = Path('/etc/machine-id')
# Scheduled runs start at 00:00 and 12:00; spread hosts over this window.
SPREAD_SECONDS = 1800
KINDS = (
    'deb',  # only:deb
    'rpm',  # only:rpm
)
CRON_SERVICE = {
    'deb': 'cron.service',  # only:deb
    'rpm': 'crond.service',  # only:rpm
}


def atomic_write(path, text, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.' + path.name, dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(text)
            os.fchmod(stream.fileno(), mode)
        os.replace(temporary, str(path))
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def credential(persist=True):
    supplied = os.environ.get('UPDATES_MONITOR_GITHUB_TOKEN', '').strip()
    if supplied:
        if '\n' in supplied or '\r' in supplied:
            raise ValueError(tr('Nieprawidłowy token GitHub.'))
        if persist:
            atomic_write(TOKEN_FILE, supplied + '\n', 0o600)
        return supplied
    if TOKEN_FILE.exists():
        info = TOKEN_FILE.stat()
        if info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o600:
            raise ValueError(tr('Plik github-token musi należeć do root i mieć uprawnienia 600.'))
        return TOKEN_FILE.read_text().strip()
    return ''


def enable_schedule(kind):
    if kind not in KINDS:
        raise ValueError(tr('Obsługiwane są wyłącznie pakiety DEB i RPM.'))
    cli = '/usr/sbin/updates-monitor'
    atomic_write(CRON_FILE, 'SHELL=/bin/sh\nPATH=/usr/sbin:/usr/bin:/sbin:/bin\n'
                 '0 */12 * * * root ' + cli + ' auto-upgrade --scheduled >> /var/log/updates-monitor-autoupgrade.log 2>&1\n', 0o644)
    subprocess.run(['systemctl', 'enable', '--now', CRON_SERVICE[kind]], check=True)
    print(tr('Automatyczna aktualizacja updates-monitor włączona co 12 godzin (00:00 i 12:00).'), flush=True)


def version(value):
    # Package file names always carry the revision, so a tag without it has no assets.
    match = re.fullmatch(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)-(0|[1-9][0-9]*)', value)
    if not match:
        raise ValueError(tr('Nieprawidłowa wersja wydania: ') + value)
    return tuple(int(part) for part in match.groups())


def scheduled_delay():
    """Return a stable per-host delay so that hosts do not query GitHub at once."""
    try:
        identity = MACHINE_ID.read_text().strip()
    except OSError:
        identity = ''
    digest = hashlib.sha256((socket.gethostname() + '\n' + identity).encode()).hexdigest()
    return int(digest, 16) % SPREAD_SECONDS


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != 'https':
            raise ValueError(tr('Odrzucono przekierowanie bez HTTPS.'))
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        # Asset downloads redirect to signed storage URLs. Never forward the token.
        if redirected is not None:
            redirected.remove_header('Authorization')
        return redirected


def download(url, token, limit, binary=False):
    if not url.startswith(API + '/'):
        raise ValueError(tr('Nieprawidłowy adres API GitHub.'))
    headers = {'User-Agent': 'updates-monitor-autoupgrade',
               'Accept': 'application/octet-stream' if binary else 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.build_opener(Redirect()).open(request, timeout=60 if binary else 15) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        raise ValueError(tr('GitHub HTTP %s. Dla prywatnego repozytorium ustaw UPDATES_MONITOR_GITHUB_TOKEN z uprawnieniem Contents: read.') % exc.code) from None
    if len(data) > limit:
        raise ValueError(tr('Odpowiedź GitHuba przekracza limit rozmiaru.'))
    return data


def command(args):
    return subprocess.check_output(args, universal_newlines=True).strip()


def installation_kind():
    directory = Path(__file__).resolve().parent
    if directory == Path('/usr/libexec/updates-monitor'):  # only:rpm
        return 'rpm'  # only:rpm
    if directory == Path('/usr/lib/updates-monitor'):  # only:deb
        return 'deb'  # only:deb
    raise ValueError(tr('Uruchom auto-upgrade z zainstalowanego programu.'))


# begin only:deb
def validate_deb(package, target, work):
    subprocess.run(['dpkg-deb', '--info', str(package)], check=True, stdout=subprocess.DEVNULL)
    control = work / 'control'
    subprocess.run(['dpkg-deb', '--control', str(package), str(control)], check=True)
    subprocess.run(['dpkg-deb', '--extract', str(package), str(work / 'payload')], check=True)
    for script in ('preinst', 'postinst', 'prerm', 'postrm'):
        if (control / script).exists():
            subprocess.run(['sh', '-n', str(control / script)], check=True)
    fields = [command(['dpkg-deb', '--field', str(package), field]) for field in ('Package', 'Version', 'Architecture')]
    if fields != ['updates-monitor', target, 'all']:
        raise ValueError(tr('Niezgodna nazwa, wersja lub architektura pakietu DEB.'))
# end only:deb


def latest_release(token):
    release = json.loads(download(API + '/releases/latest', token, 2 * 1024 * 1024))
    if not isinstance(release, dict) or release.get('draft') or release.get('prerelease'):
        raise ValueError(tr('Brak poprawnego stabilnego wydania GitHub.'))
    tag = release.get('tag_name', '')
    version(tag)
    return release


def check_status(current):
    print(tr('\nWERSJA UPDATES-MONITOR'))
    print(tr('  Zainstalowana: ') + current)
    try:
        release = latest_release(credential(persist=False))
        tag = release['tag_name'].lstrip('v')
        latest = version(tag)
        installed = version(current)
        print(tr('  GitHub:        ') + tag)
        if latest > installed:
            print(tr('  Aktualizacja updates-monitor dostępna (%s)') % tag)
        elif latest == installed:
            print(tr('  Zainstalowana jest aktualna wersja.'))
        else:
            print(tr('  Zainstalowana wersja jest nowsza od wydania GitHub.'))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(tr('  Stan:         nieznany'))
        print(tr('  Powód:        ') + str(exc))
        return 1


def upgrade(current, kind, token):
    if kind not in KINDS:
        raise ValueError(tr('Obsługiwane są wyłącznie pakiety DEB i RPM.'))
    release = latest_release(token)
    tag = release['tag_name']
    latest = version(tag)
    if latest <= version(current):
        print(tr('Brak nowszej wersji updates-monitor. Zainstalowana: %s; GitHub: %s.') % (current, tag.lstrip('v')))
        return
    target = '%d.%d.%d-%d' % latest
    names = {
        'deb': 'updates-monitor_%s_all.deb' % target,  # only:deb
        'rpm': 'updates-monitor-%s.noarch.rpm' % target,  # only:rpm
    }
    name = names[kind]
    assets = release.get('assets', [])

    def asset(filename, limit):
        matches = [a for a in assets if a.get('name') == filename]
        if len(matches) != 1:
            raise ValueError(tr('W wydaniu GitHub brakuje jednoznacznego pliku: ') + filename)
        return download(matches[0]['url'], token, limit, binary=True)

    checksum = asset(name + '.sha256', 4096).decode('ascii').strip()
    match = re.fullmatch(r'([a-fA-F0-9]{64})[ \t]+\*?' + re.escape(name), checksum)
    if not match:
        raise ValueError(tr('Nieprawidłowy plik SHA-256.'))
    print(tr('Pobieranie updates-monitor %s...') % target, flush=True)
    data = asset(name, 128 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != match[1].lower():
        raise ValueError(tr('Suma SHA-256 nie zgadza się. Instalacja przerwana.'))
    with tempfile.TemporaryDirectory(prefix='updates-monitor-autoupgrade-') as directory:
        work = Path(directory)
        package = work / name
        package.write_bytes(data)
        # The GitHub credential must not reach package maintainer scripts.
        env = dict(os.environ)
        env.pop('UPDATES_MONITOR_GITHUB_TOKEN', None)
        # begin only:deb
        if kind == 'deb':
            validate_deb(package, target, work)
            work.chmod(0o755)  # Let APT's _apt user read the verified local package.
            # Keep a changed agent.conf and never prompt: scheduled runs have no terminal.
            install = ['apt-get', 'install', '-y', '-o', 'DPkg::Lock::Timeout=600',
                       '-o', 'Dpkg::Options::=--force-confdef', '-o', 'Dpkg::Options::=--force-confold',
                       str(package)]
            env['DEBIAN_FRONTEND'] = 'noninteractive'
        # end only:deb
        # begin only:rpm
        if kind == 'rpm':
            fields = command(['rpm', '-qp', '--queryformat', '%{NAME} %{VERSION}-%{RELEASE} %{ARCH}', str(package)])
            if fields != 'updates-monitor %s noarch' % target:
                raise ValueError(tr('Niezgodna nazwa, wersja lub architektura pakietu RPM.'))
            install = ['dnf', 'install', '-y', str(package)]
        # end only:rpm
        print(tr('Instalowanie updates-monitor %s...') % target, flush=True)
        subprocess.run(install, check=True, env=env)
    print(tr('Aktualizacja updates-monitor do wersji %s zakończona.') % target)


def main():
    if os.geteuid() != 0:
        raise ValueError(tr('Wymagane uprawnienia root.'))
    if len(sys.argv) not in (2, 3) or (len(sys.argv) == 3 and sys.argv[2] not in ('--scheduled', '--disable', '--check')):
        raise ValueError(tr('Uruchom: updates-monitor auto-upgrade'))
    if sys.argv[-1] == '--check':
        sys.exit(check_status(sys.argv[1]))
    if sys.argv[-1] == '--disable':
        if CRON_FILE.exists():
            CRON_FILE.unlink()
        print(tr('Automatyczna aktualizacja updates-monitor wyłączona. Trwająca aktualizacja może się zakończyć.'))
        return
    if sys.argv[-1] == '--scheduled':
        if not CRON_FILE.exists():
            return
        # Wait before taking the lock, so a manual run is not blocked meanwhile.
        time.sleep(scheduled_delay())
    with open('/run/lock/updates-monitor-autoupgrade.lock', 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(tr('Inna aktualizacja updates-monitor już trwa.')) from None
        kind = installation_kind()
        if sys.argv[-1] == '--scheduled' and not CRON_FILE.exists():
            return
        token = credential()
        if len(sys.argv) == 2:
            enable_schedule(kind)
        upgrade(sys.argv[1], kind, token)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        print(tr('Aktualizacja przerwana: %s') % exc, file=sys.stderr)
        sys.exit(1)
