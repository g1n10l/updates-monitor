#!/bin/bash
# Ask before apt obtains the dpkg lock; then install the local .deb package.
set -euo pipefail
upmon_message() {
    upmon_locale=${UPDATES_MONITOR_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-C}}}}
    case "$upmon_locale" in pl|pl_*|pl-*|pl.*) upmon_text=$1 ;; *) upmon_text=$2 ;; esac
    shift 2
    printf "$upmon_text\n" "$@"
}
# A leftover configuration file alone does not prove the agent is installed.
upmon_zabbix_agent() {
    for upmon_agent in zabbix_agentd zabbix_agent2; do
        if command -v "$upmon_agent" >/dev/null 2>&1; then
            printf '%s\n' "$upmon_agent"
            return 0
        fi
    done
    for upmon_package in zabbix-agent zabbix-agent2; do
        if command -v dpkg-query >/dev/null 2>&1; then
            if [ "$(dpkg-query -W -f='${db:Status-Status}' "$upmon_package" 2>/dev/null)" = installed ]; then
                printf '%s\n' "$upmon_package"
                return 0
            fi
        elif command -v rpm >/dev/null 2>&1; then
            if rpm -q --quiet "$upmon_package"; then
                printf '%s\n' "$upmon_package"
                return 0
            fi
        fi
    done
    return 1
}
upmon_agent_error() {
    if [ -t 2 ] && [ "${TERM:-dumb}" != dumb ] && [ -z "${NO_COLOR:-}" ]; then
        printf '\033[31m' >&2
        upmon_message "$@" >&2
        printf '\033[0m' >&2
    else
        upmon_message "$@" >&2
    fi
}
[[ $EUID == 0 ]] || { upmon_message 'Uruchom: sudo bash install-deb.sh [ścieżka-do-pakietu.deb]' 'Run: sudo bash install-deb.sh [path-to-package.deb]' >&2; exit 1; }
[[ $# -le 1 ]] || { upmon_message 'Podaj najwyżej jedną ścieżkę do pakietu .deb.' 'Specify at most one .deb package path.' >&2; exit 2; }
if ! upmon_zabbix_agent >/dev/null; then
    upmon_agent_error 'Brak zabbix-agent lub zabbix-agent2. Zainstaluj agenta Zabbix i ponów instalację. Instalacja przerwana.' 'Neither zabbix-agent nor zabbix-agent2 is installed. Install a Zabbix agent and retry. Installation aborted.'
    exit 1
fi
cd "$(dirname "$(readlink -f "$0")")"
if [[ -f ./updates-monitor_0.5.19-7_all.deb ]]; then
    default_pkg=./updates-monitor_0.5.19-7_all.deb
else
    default_pkg=../install/updates-monitor_0.5.19-7_all.deb
fi
pkg=${1:-$default_pkg}
pkg=$(readlink -f "$pkg")
[[ -f $pkg ]] || { upmon_message 'Nie znaleziono pakietu .deb.' '.deb package not found.' >&2; exit 1; }
# Validate before apt takes a lock or changes the system.
checksum="$pkg.sha256"
[[ -f $checksum ]] || { upmon_message 'Brak pliku sumy SHA-256: %s. Pobierz pakiet razem z jego sumą.' 'SHA-256 file missing: %s. Download the package together with its checksum.' "$checksum" >&2; exit 1; }
expected=$(awk 'NR == 1 {print $1}' "$checksum")
[[ $expected =~ ^[[:xdigit:]]{64}$ ]] || { upmon_message 'Nieprawidłowy plik sumy SHA-256.' 'Invalid SHA-256 checksum file.' >&2; exit 1; }
actual=$(sha256sum -- "$pkg")
[[ ${actual%% *} == "$expected" ]] || { upmon_message 'Suma SHA-256 pakietu nie zgadza się. Pobierz pakiet ponownie; instalacja przerwana.' 'Package SHA-256 checksum mismatch. Download the package again; installation aborted.' >&2; exit 1; }
dpkg-deb --info "$pkg" >/dev/null || { upmon_message 'Plik nie jest poprawnym pakietem DEB. Instalacja przerwana.' 'The file is not a valid DEB package. Installation aborted.' >&2; exit 1; }
[[ $(dpkg-deb --field "$pkg" Package) == updates-monitor ]] || { upmon_message 'To nie jest pakiet updates-monitor.' 'This is not an updates-monitor package.' >&2; exit 1; }
if [[ $(dpkg-query -W -f='${db:Status-Status}' updates-monitor 2>/dev/null || true) == installed ]]; then
    apt-get install -y --reinstall "$pkg"
else
    apt-get install -y "$pkg"
fi
