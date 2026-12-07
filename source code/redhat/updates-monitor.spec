Name:           updates-monitor
Version:        0.5.19
Release:        6%{?dist}
Summary:        Monitor DNF updates for Zabbix
License:        Proprietary
URL:            https://github.com/g1n10l/updates-monitor
BuildArch:      noarch
Source0:        updates-monitor-rpm.tar.gz
Requires:       python3, dnf, dnf-plugins-core, cronie, systemd, util-linux, policycoreutils, policycoreutils-python-utils, libselinux-utils

%description
Monitor current regular, security and kernel update candidates using DNF.

%prep
%setup -q -c -T
%{__tar} -xf %{SOURCE0}

%install
install -Dm755 updates-monitor %{buildroot}%{_sbindir}/updates-monitor
install -Dm755 check.py %{buildroot}%{_libexecdir}/updates-monitor/check.py
install -Dm644 updates_monitor_i18n.py %{buildroot}%{_libexecdir}/updates-monitor/updates_monitor_i18n.py
install -Dm755 autoupgrade.py %{buildroot}%{_libexecdir}/updates-monitor/autoupgrade.py
install -Dm755 scheduler.py %{buildroot}%{_libexecdir}/updates-monitor/scheduler.py
install -Dm644 install-message.sh %{buildroot}%{_libexecdir}/updates-monitor/install-message.sh
install -Dm644 updates-monitor.service %{buildroot}%{_unitdir}/updates-monitor.service
install -Dm644 updates-monitor-scheduler.service %{buildroot}%{_unitdir}/updates-monitor-scheduler.service
install -Dm644 updates-monitor.cron %{buildroot}%{_sysconfdir}/cron.d/updates-monitor
install -Dm644 agent.conf %{buildroot}%{_sysconfdir}/zabbix/updates-monitor/agent.conf
install -Dm644 agent.conf %{buildroot}%{_datadir}/updates-monitor/agent.conf
install -Dm644 updates-monitor.en.8 %{buildroot}%{_mandir}/man8/updates-monitor.8
install -Dm644 updates-monitor.8 %{buildroot}%{_mandir}/pl/man8/updates-monitor.8
install -Dm644 zabbix-updates-monitor.en.json %{buildroot}%{_datadir}/updates-monitor/zabbix-updates-monitor.en.json
install -Dm644 zabbix-updates-monitor.json %{buildroot}%{_datadir}/updates-monitor/zabbix-updates-monitor.json
install -Dm644 zabbix-updates-monitor-correlation.json %{buildroot}%{_datadir}/updates-monitor/zabbix-updates-monitor-correlation.json
install -Dm755 setup-zabbix-correlation.py %{buildroot}%{_datadir}/updates-monitor/setup-zabbix-correlation.py
install -Dm644 README.txt %{buildroot}%{_docdir}/updates-monitor/README-redhat.txt

%pre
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
        if rpm -q --quiet "$upmon_package"; then
            printf '%s\n' "$upmon_package"
            return 0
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
if ! upmon_zabbix_agent >/dev/null; then
    upmon_agent_error 'Brak zabbix-agent lub zabbix-agent2. Zainstaluj agenta Zabbix i ponów instalację. Instalacja przerwana.' 'Neither zabbix-agent nor zabbix-agent2 is installed. Install a Zabbix agent and retry. Installation aborted.'
    exit 1
fi

%post
if [ ! -e /etc/zabbix/updates-monitor/agent.conf ]; then
    install -Dm644 %{_datadir}/updates-monitor/agent.conf /etc/zabbix/updates-monitor/agent.conf
fi
%{_libexecdir}/updates-monitor/scheduler.py init
if [ -e /sys/fs/selinux/enforce ] && { [ -f /etc/zabbix/zabbix_agentd.conf ] || [ -f /etc/zabbix/zabbix_agent2.conf ]; }; then
    # Label the runtime files like the Zabbix runtime directory of the loaded policy
    # (zabbix_var_run_t on RHEL 8/9). Without a Zabbix type, e.g. AlmaLinux 10 with an
    # unconfined zabbix_agent2, the default var_run_t is readable and no rule is added.
    upmon_type=$(matchpathcon -n /run/zabbix 2>/dev/null | cut -d: -f3)
    if [ -n "$upmon_type" ] && [ "$upmon_type" != var_run_t ]; then
        if semanage fcontext -l -C | grep -F '/run/updates-monitor(/.*)?' >/dev/null; then
            semanage fcontext -m -t "$upmon_type" '/run/updates-monitor(/.*)?' || exit 1
        else
            semanage fcontext -a -t "$upmon_type" '/run/updates-monitor(/.*)?' || exit 1
        fi
    fi
    [ ! -d /run/updates-monitor ] || restorecon -RF /run/updates-monitor
fi
for config in /etc/zabbix/zabbix_agentd.conf /etc/zabbix/zabbix_agent2.conf; do
    [ -f "$config" ] || continue
    grep -Fx 'Include=/etc/zabbix/updates-monitor/agent.conf' "$config" >/dev/null || printf '\nInclude=/etc/zabbix/updates-monitor/agent.conf\n' >> "$config"
    [ ! -e /sys/fs/selinux/enforce ] || restorecon "$config"
done
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload
    systemctl enable --now crond.service
    for unit in zabbix-agent.service zabbix-agent2.service; do
        if systemctl is-active --quiet "$unit"; then systemctl restart "$unit"; fi
    done
fi
. %{_libexecdir}/updates-monitor/install-message.sh
updates_monitor_install_message

%preun
if [ "$1" -eq 0 ]; then
    rm -f /etc/cron.d/updates-monitor-autoupgrade /etc/updates-monitor/github-token
    if [ -d /run/systemd/system ]; then systemctl stop updates-monitor-scheduler.service updates-monitor.service || :; fi
    for config in /etc/zabbix/zabbix_agentd.conf /etc/zabbix/zabbix_agent2.conf; do
        [ -f "$config" ] || continue
        sed -i '\|^Include=/etc/zabbix/updates-monitor/agent.conf$|d' "$config"
        [ ! -e /sys/fs/selinux/enforce ] || restorecon "$config"
    done
    if [ -d /run/systemd/system ]; then
        for unit in zabbix-agent.service zabbix-agent2.service; do
            if systemctl is-active --quiet "$unit"; then systemctl restart "$unit"; fi
        done
    fi
fi

%postun
if [ "$1" -eq 0 ]; then
    if [ -e /sys/fs/selinux/enforce ] && semanage fcontext -l -C | grep -F '/run/updates-monitor(/.*)?' >/dev/null; then
        semanage fcontext -d '/run/updates-monitor(/.*)?' || :
    fi
    if [ -d /run/systemd/system ]; then systemctl daemon-reload || :; fi
fi

%files
%defattr(-,root,root,-)
%{_sbindir}/updates-monitor
%{_libexecdir}/updates-monitor/
%{_unitdir}/updates-monitor.service
%{_unitdir}/updates-monitor-scheduler.service
%config(noreplace) %{_sysconfdir}/cron.d/updates-monitor
%config(noreplace) %{_sysconfdir}/zabbix/updates-monitor/agent.conf
%{_mandir}/man8/updates-monitor.8*
%{_mandir}/pl/man8/updates-monitor.8*
%{_datadir}/updates-monitor/zabbix-updates-monitor.json
%{_datadir}/updates-monitor/zabbix-updates-monitor.en.json
%{_datadir}/updates-monitor/zabbix-updates-monitor-correlation.json
%{_datadir}/updates-monitor/setup-zabbix-correlation.py
%{_datadir}/updates-monitor/agent.conf
%doc %{_docdir}/updates-monitor/README-redhat.txt
