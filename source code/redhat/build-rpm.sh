#!/bin/bash
# Build the RPM package. With --payload-only DIR, only prepare and verify the
# package payload in DIR (no rpmbuild needed); tests use this mode.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
output="$root/../install"
payload_only=
if [[ ${1:-} == --payload-only ]]; then
    [[ $# == 2 ]] || { echo 'Usage: build-rpm.sh [--payload-only DIR]' >&2; exit 2; }
    payload_only=$2
fi
if [[ -z $payload_only ]]; then
    command -v rpmbuild >/dev/null || { echo 'Zainstaluj rpm-build i uruchom na RHEL 8/9 lub zgodnym systemie.' >&2; exit 1; }
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [[ $(uname -s) == Darwin ]] && command -v brew >/dev/null && command -v ginstall >/dev/null; then
    export PATH="$(brew --prefix coreutils)/libexec/gnubin:$PATH"
fi
mkdir -p "$work"/{BUILD,RPMS,SOURCES,SPECS,SRPMS,payload}
payload=$work/payload
# Shared sources: drop the code that only works in the DEB package.
variant() { python3 "$root/package_variant.py" rpm "$root/$1" "$payload/$2"; }
python3 "$root/build-zabbix-en.py"
cp "$root/zabbix-updates-monitor.en.json" "$payload/"
cp "$root/updates_monitor_i18n.py" "$payload/"
variant updates-monitor-autoupgrade.py autoupgrade.py
cp "$root/redhat/check.py" "$payload/check.py"
variant updates-monitor-scheduler.py ../scheduler.py
sed -e 's/cron\.service/crond.service/g' -e 's/text=True/universal_newlines=True/g' "$work/scheduler.py" > "$payload/scheduler.py"
variant updates-monitor ../updates-monitor
sed -e 's|/usr/local/lib/updates-monitor/|/usr/libexec/updates-monitor/|g' -e 's/cron\.service/crond.service/g' "$work/updates-monitor" > "$payload/updates-monitor"
for f in updates-monitor.service updates-monitor-scheduler.service; do
    sed 's|/usr/local/lib/updates-monitor/|/usr/libexec/updates-monitor/|g' "$root/$f" > "$payload/$f"
done
cp "$root/updates-monitor.cron" "$root/install-message.sh" "$root/zabbix-updates-monitor.json" "$root/zabbix-updates-monitor-correlation.json" "$root/setup-zabbix-correlation.py" "$payload/"
cp "$root/debian/agent.conf" "$payload/agent.conf"
cp "$root/redhat/README.txt" "$payload/README.txt"
cp "$root/updates-monitor.en.8" "$payload/updates-monitor.en.8"
cp "$root/redhat/updates-monitor.8" "$payload/updates-monitor.8"
# Programs and scripts in the RPM must not call APT or dpkg. The translation
# module, manuals and Zabbix templates are shared text and are not checked.
programs=(updates-monitor autoupgrade.py check.py scheduler.py install-message.sh setup-zabbix-correlation.py
          updates-monitor.service updates-monitor-scheduler.service updates-monitor.cron agent.conf)
if found=$(cd "$payload" && grep -n -E 'dpkg|apt-get|apt_pkg|import apt|DEBIAN_FRONTEND|/run/reboot-required|\.deb([^a-z]|$)|only:deb' "${programs[@]}"); then
    printf 'Kod pakietu DEB w paczce RPM:\n%s\n' "$found" >&2
    exit 1
fi
python3 -m py_compile "$payload"/autoupgrade.py "$payload"/check.py "$payload"/scheduler.py
rm -rf "$payload/__pycache__"
bash -n "$payload/updates-monitor"
if [[ -n $payload_only ]]; then
    mkdir -p "$payload_only"
    cp -a "$payload"/. "$payload_only"/
    exit 0
fi
mkdir -p "$output"
tar -C "$payload" -czf "$work/SOURCES/updates-monitor-rpm.tar.gz" .
rpmbuild --define "_topdir $work" --define "_tmppath $work" --define '_prefix /usr' --define '_sysconfdir /etc' --define '_unitdir /usr/lib/systemd/system' --define '_rpmformat 4' --define '_binary_payload w9.gzdio' --define 'dist %{nil}' --target noarch-linux -bb "$root/redhat/updates-monitor.spec"
cp "$work/RPMS/noarch/updates-monitor-0.5.19-7.noarch.rpm" "$output/"
