# updates-monitor

**updates-monitor shows which operating system updates are waiting to be installed and makes that information available in Zabbix.** It separates regular, security and kernel packages, checks whether a reboot is needed, and reports the health of its own checks. Administrators can inspect the same information from the command line.

The current software release is **0.5.19-7**. Package checks refresh repository metadata and inspect available updates. Installing operating system updates remains an administrator's task. Optional automatic updates apply to updates-monitor itself.

## Intended systems and deployment status

There are two package editions with a shared command-line interface, scheduler and Zabbix integration:

- **DEB edition:** Debian and Ubuntu systems using APT, systemd and cron.
- **RPM edition:** intended primarily for community distributions in the Red Hat family, including **AlmaLinux and Rocky Linux**, and other compatible community derivatives. The current build targets the Enterprise Linux 8/9 environment with **DNF 4**, `dnf-plugins-core`, systemd and cronie. Compatibility with another distribution must be checked against these requirements. Fedora, DNF 5 and every newer Enterprise Linux release are not automatically covered by this target.

The RPM edition provides a DNF backend rather than a separate user workflow. Its intended audience includes administrators who use community Enterprise Linux distributions without a commercial support subscription. This does not imply certification or vendor support.

**Validation status:** DEB installation and operation have been checked on Debian, including SELinux enforcing, permissive and disabled configurations. Ubuntu is an intended target but has not received the same installation validation. RPM builds and backend tests with simulated DNF data are available; installation and operation on a running AlmaLinux, Rocky Linux or RHEL system have **not yet been verified**. The RPM is experimental and unsigned.

## How a check works, from installation to a Zabbix problem

```mermaid
flowchart TD
    Cron["Cron: every minute"] --> Scheduler["Refresh health and evaluate schedule"]
    Scheduler -->|scan due| Scan["Refresh repositories and classify candidates"]
    Manual["Manual status command"] --> Scan
    Scan --> State["state.json: package scan snapshot"]
    Scheduler --> Health["health.json: schedule and reboot indicators"]
    State --> Agent["Zabbix agent reads cached JSON"]
    Health --> Agent
    Agent -->|Zabbix polls every minute| Items["Dependent items and trigger evaluation"]
    Items --> Problems["Current problems and scoped event correlation"]
```

### 1. Installation connects the components

Install `zabbix-agent` or `zabbix-agent2` first. Both package installers abort before installing updates-monitor if neither agent is detected. Detection checks agent executables and installed packages; a leftover configuration file is insufficient. `updates-monitor status` reports a missing agent in red on a colour terminal, continues the remaining diagnostics and returns a nonzero exit status. `NO_COLOR` disables colour output.

The installer places the scanner, scheduler, translation module, CLI, systemd units, cron entry, manuals and Zabbix integration files on the host. Package installation uses the system package manager to resolve required dependencies.

If a Zabbix agent configuration is present, the installer adds an include for `/etc/zabbix/updates-monitor/agent.conf` and restarts an already active agent so it can load the new keys. It enables `cron.service` on Debian/Ubuntu or `crond.service` in the RPM edition. It does not install or configure a Zabbix server, create a Zabbix host, or import a template automatically.

A new schedule defaults to **one check per day**. Existing schedule settings are preserved or migrated during an upgrade. Package installations use the DEB or RPM paths listed below.

### 2. Cron asks the scheduler what is due

Cron starts `updates-monitor-scheduler.service` once per minute. A separate boot entry requests a scheduler run after 60 seconds. Checks become eligible after the first minute of uptime; actual execution depends on cron, service availability and network access.

Each scheduler run refreshes monitoring health and checks whether the package scan interval has elapsed. If a scan is due, the scheduler starts `updates-monitor.service`. Locks prevent overlapping scheduler runs and concurrent package scans. The interval measures elapsed time since a scan attempt; it is not a fixed daily calendar appointment.

On Debian/Ubuntu, the scheduler also watches the dpkg database. After a package installation, removal or configuration change, it requests another scan once package-manager locks are free, even if the normal interval has not elapsed. The RPM edition currently has no equivalent transaction-change scheduling shortcut.

### 3. Health is refreshed independently of package scans

The scheduler records whether automatic checks are enabled, whether cron is running, the check service state, the configured interval and the health timestamp. It also checks reboot indicators and whether the last package scan is newer than the installed-package database.

`updates-monitor.service` is a **oneshot** service. An `inactive` state between successful scans is normal: the service finished its work. It does not mean that cron has stopped or that Zabbix cannot read the cached result. A failed service, disabled schedule, missing data and stale results have separate alerts.

### 4. The scanner refreshes repositories and finds candidates

**Debian/Ubuntu:** the scanner runs `apt-get update` with repository errors treated as failures. It then asks `python3-apt` to model a full upgrade. It counts planned upgrades, installations of new dependencies and any planned downgrades. Planned removals and packages that APT leaves unchanged are excluded. Under the same metadata and settings, the count should match the number of `Inst` entries in `apt-get -s dist-upgrade`.

**RPM/DNF:** the scanner refreshes DNF metadata and uses `dnf repoquery --upgrades --latest-limit=1` to obtain package candidates. A second query selects candidates covered by security advisories. Results are deduplicated by package name and architecture. This is a candidate count, **not a resolved DNF transaction**; it does not promise the same count as a subsequent `dnf upgrade` transaction or include all dependencies that transaction may install.

Neither scanner installs these operating system updates.

### 5. Each package enters exactly one category

| Category | Meaning |
| --- | --- |
| Regular | Candidates outside the security and kernel categories. |
| Security | Non-kernel candidates identified as security updates by repository metadata. |
| Kernel | Matching kernel packages, regardless of whether security metadata marks them as security updates. |

Kernel classification takes precedence over security classification. The internal key `kernel_security` is retained for compatibility; it represents the kernel category, including matching kernel support packages on APT systems.

The categories are disjoint. Their sum describes the **current** pending packages; results from consecutive checks are never added together. Five pending packages plus three newly available packages gives eight. Checking those same packages again still gives eight. After packages are installed, the next successful scan reduces the count. There is no separate **Total/Razem** row in the CLI or template.

APT identifies security origins by an archive name ending in `-security`. Custom repositories and some Ubuntu ESM sources may therefore appear in the regular category. DNF security classification depends on repository `updateinfo` advisories; missing advisories can also cause security updates to appear as regular updates.

### 6. Distribution release availability is checked separately

On **Debian**, the scanner reads official HTTPS release metadata for `stable` and, when needed, `oldstable`. It offers only a confirmed next major release. A newer point release alone does not generate a distribution-upgrade alert, and very old installations may return an unknown result if the next supported step cannot be confirmed.

On **Ubuntu**, it runs `do-release-upgrade -c`, using the host's configured release policy. This requires `ubuntu-release-upgrader-core`.

The RPM backend reads the installed release from `/etc/os-release` and compares it with the release list published by the vendor: Red Hat Enterprise Linux (product life-cycle API at access.redhat.com, only releases past their GA date), AlmaLinux (repo.almalinux.org), Rocky Linux (dl.rockylinux.org), CentOS Stream (mirror.stream.centos.org), Oracle Linux (yum.oracle.com ISO list) and Fedora (Bodhi releases in the `current` state). It offers only the next major release, as Leapp, ELevate and `dnf system-upgrade` do. When no newer major release exists, `updates-monitor status` shows the vendor's newest release (**Latest**) and the source host. A newer minor release of the installed major version (for example 9.6 → 9.9) arrives through a normal `dnf upgrade` and raises no distribution-upgrade alert. Other RPM distributions report an unknown result. The monitor does not recommend or perform the migration itself.

This release check is distinct from APT's `dist-upgrade` package plan within the configured repositories. It changes no repositories and starts no distribution upgrade.

### 7. Results are published as a consistent local snapshot

A successful scan writes `/run/updates-monitor/state.json` atomically. It contains the program version, the three counters, a validity flag, the successful check timestamp and distribution release information. Replacing the file atomically prevents readers from seeing a partially written JSON document.

If a scan fails, the scanner retains the previous counts and marks the result `valid: 0`. The previous successful timestamp remains available. With no previous result, the fallback is an invalid snapshot with zero counters. **Invalid zero counters do not establish that the host is up to date.**

The scheduler publishes health separately in `/run/updates-monitor/health.json`. Runtime files are recreated after reboot; the saved schedule remains in `/etc/updates-monitor/schedule.json`.

### 8. The Zabbix agent reads the snapshots

Two agent keys expose cached JSON:

- `updates.monitor.raw` reads package-scan results.
- `updates.monitor.health` reads scheduler and reboot health.

The supplied Zabbix 7.4 template polls each key every minute. Dependent items extract individual fields from those responses. Agent reads do not start a scan, and the monitor does not push results directly to Zabbix. Network availability and Zabbix polling add delay after a local result changes.

Package counters from invalid scans are not accepted as fresh values. Previous valid values remain available, while validity and freshness alerts report the problem.

### 9. Changed counts replace the previous category problem

Each nonzero category can raise a problem whose name contains its count. When a count changes, the template accepts the new value and creates a new event. The supplied global correlation rule closes the preceding problem for the **same host and category**. It does not close another host's problem or another category's problem.

For example, a regular-update problem with count 5 is replaced by one with count 8 after three new packages become available. Another read of 8 creates no duplicate event. A valid count of zero allows the category trigger to recover.

This behavior requires both the template and the **global event correlation rule**. Importing the template alone does not install the rule. Existing untagged problems from older templates may need a one-time manual close during migration.

Default severities are **Information** for regular packages, **Warning** for security packages and **Disaster** for kernel packages. Their display colors follow the Zabbix configuration and theme.

### 10. Reboot status is evaluated against fresh package data

The scheduler combines two sources:

- **System reboot indication:** `/run/reboot-required` on Debian/Ubuntu, or `dnf needs-restarting -r` in the RPM edition. The Debian marker depends on packages creating it. DNF output is checked explicitly because exit code 1 can also indicate an error.
- **Newer installed kernel image:** comparison of the running kernel with matching images in `/boot`. The comparison is restricted to the matching kernel flavour or architecture. Missing images or unsupported version formats produce an unknown result.

Each source uses `0` for no reboot indication, `1` for reboot needed/recommended and `2` for unknown. The combined result is 1 if either source requests a reboot, 0 only when both report 0, and 2 otherwise.

The default **Host reboot required** problem opens only when all of these conditions hold:

1. At least one reboot source reports 1.
2. The last package scan is valid and all three package counters are zero.
3. That scan is newer than the installed-package database.
4. The check service is idle and the health timestamp is no more than 180 seconds old.

Recovery requires a valid scan and both reboot sources reporting 0. Unknown data do not confirm recovery. A separate warning covers an unknown system reboot indication. A legacy kernel-only trigger remains disabled in the export to avoid duplicate reboot alerts.

The kernel comparison is a recommendation based on files in `/boot`, not proof that the bootloader will select a particular image. The boot partition must be mounted. RPM scan freshness currently recognises SQLite RPM databases and their WAL files; an unrecognised database layout cannot confirm freshness and can prevent the combined reboot alert from opening.

The tool reports reboot requirements. It never reboots the host or restarts application services to apply their updates.

## Installation

### Debian and Ubuntu

Download the [DEB package](https://github.com/g1n10l/updates-monitor/releases/download/v0.5.19-7/updates-monitor_0.5.19-7_all.deb), verify its SHA-256 and install it. The following command stops if downloading or verification fails:

```sh
curl -fL -o updates-monitor.deb https://raw.githubusercontent.com/g1n10l/updates-monitor/main/install/updates-monitor_0.5.19-7_all.deb &&
echo 'b1859b189f810b36a8ad4837c7523a5a7abaa3ef307fc7d0a3ee4824eccdc256  updates-monitor.deb' | sha256sum -c - &&
sudo apt-get install ./updates-monitor.deb
```

Requirements include Python 3, `python3-apt`, APT, systemd, util-linux and cron. Install and configure Zabbix agent or agent 2 separately for Zabbix monitoring. Ubuntu release detection additionally needs `ubuntu-release-upgrader-core`.


### Community Red Hat family distributions

The current [experimental RPM](https://github.com/g1n10l/updates-monitor/releases/download/v0.5.19-7/updates-monitor-0.5.19-7.noarch.rpm) is intended for compatible DNF 4 systems such as AlmaLinux and Rocky Linux in the Enterprise Linux 8/9/10 family (installation verified on AlmaLinux 10.3):

```sh
curl -fL -o updates-monitor-0.5.19-7.noarch.rpm https://github.com/g1n10l/updates-monitor/releases/download/v0.5.19-7/updates-monitor-0.5.19-7.noarch.rpm &&
echo '88a1bce042cd56916bd4010fcf0515d6bd226e081d2888a4c6ba8b461b15ec75  updates-monitor-0.5.19-7.noarch.rpm' | sha256sum -c - &&
sudo dnf install ./updates-monitor-0.5.19-7.noarch.rpm
```

RPM dependencies include Python 3, DNF, `dnf-plugins-core`, cronie, systemd, util-linux, `policycoreutils`, `policycoreutils-python-utils` and `libselinux-utils`. Repositories must supply the required packages and security metadata. Validate this experimental edition on a suitable test system before adopting it.

### SELinux

The DEB installer handles systems with SELinux disabled, permissive or enforcing. Enforcing installations require `semanage` and `restorecon`. A permissive SELinux filesystem left mounted after those tools were removed does not by itself prevent the DEB installation.

The RPM declares SELinux tools as dependencies and uses them when SELinux is present. With a detected Zabbix agent, installation gives the runtime directory the type that the loaded policy uses for `/run/zabbix` (`zabbix_var_run_t` on RHEL 8/9). If the policy has no Zabbix type, for example AlmaLinux 10 with an unconfined `zabbix_agent2`, the default `var_run_t` stays and no rule is added. Runtime writers restore file contexts. The installer does not disable SELinux. Installation and agent reads were verified under enforcing SELinux on AlmaLinux 10.3.

## Functions and commands

### Inspect the current state

```sh
sudo updates-monitor --lang en status
```

`status` starts a fresh package check, reads reboot and schedule information, prints the version and hostname in its first line, and displays the results. It also checks the newest stable GitHub release of updates-monitor. It does not enable automatic self-updates.

If a package scan fails, the CLI reports the failure and prints recent service logs. If only the GitHub version lookup fails, the package summary is still displayed, but the version status is unknown and the command returns a nonzero exit status. Use the summary and service logs to distinguish these cases.

### Set or disable scheduled package checks

```sh
sudo updates-monitor interval 6h
sudo updates-monitor interval 1D
sudo updates-monitor interval 0
```

Supported intervals are `2h`, `6h`, `12h`, `1D`, `5D`, `10D`, `15D` and `30D`. Setting a nonzero interval enables scheduled checks. `interval 0` disables scheduled package scans while manual `status` remains available. The scheduler continues publishing health, and Zabbix can report that automatic checks are disabled. This setting is independent of automatic updates of the monitor itself.

### Choose the interface and manual language

```sh
sudo updates-monitor --lang en status
sudo updates-monitor --lang pl status
man -L en updates-monitor
man -L pl updates-monitor
```

The program and installer messages support English and Polish. Language selection follows `UPDATES_MONITOR_LANG`, `LC_ALL`, `LC_MESSAGES`, then `LANG`. Polish locales select Polish; other locales, including `C` and `POSIX`, fall back to English. The CLI's `--lang en|pl` option takes precedence and must appear before the command. `updates-monitor --help` works without root privileges.

The man command selects its language separately. English is the default manual; Polish is installed in the `pl` locale directory. Changing the CLI language does not change Zabbix labels.

### Keep the monitor itself up to date

```sh
sudo updates-monitor auto-upgrade
sudo updates-monitor no-auto-upgrade
```

Automatic updates of the monitor are **disabled by default**. `status` shows this as **Disabled**, in red on a color-capable terminal, with the command to enable them. After opting in, it shows the enabled schedule. Existing opt-in settings are preserved during upgrades.

`auto-upgrade` enables a local self-update schedule at **00:00 and 12:00 in the host timezone**, then checks immediately. Each host starts its scheduled run with a fixed delay of up to 30 minutes, so that hosts do not query GitHub at the same time. DEB upgrades run non-interactively and keep a locally changed `agent.conf`. It uses the newest stable GitHub Release, skips equal or older versions and preserves the installation format: DEB or RPM. It preserves the package-check schedule.

Before installation, the updater downloads the matching checksum and verifies SHA-256. DEB validation includes `dpkg-deb --info`, `--control`, `--extract`, package identity and maintainer-script syntax. RPM validation checks package identity, version and architecture. Missing assets, incorrect checksums or invalid packages stop installation. Concurrent self-updates are blocked.

The former `autoupgrade` and `no-autoupgrade` spellings remain accepted for compatibility with existing cron entries. New schedules use `auto-upgrade`.

`no-auto-upgrade` removes the self-update cron entry. A self-update already running can finish. Disabling self-updates does not disable operating system update monitoring. Self-updates affect only this host's monitor; updating the Zabbix template is a separate step.

The repository is public, so normal downloads and host-side release checks do not require a token. Where private-release access is needed, the host updater accepts `UPDATES_MONITOR_GITHUB_TOKEN` or `/etc/updates-monitor/github-token`. A saved token file must be owned by root with mode `600`. A supplied token can be saved when enabling self-updates; `status` only reads it. Credentials are not put in cron entries or forwarded to package installer scripts.

### Connect Zabbix and configure count replacement

1. Install a Zabbix agent or agent 2 and configure normal communication with your Zabbix server or proxy.
2. Install updates-monitor on the monitored host.
3. Import the [English template](template/updates-monitor.en.json) into **Zabbix 7.4**, then link **updates-monitor** to the host. A [Polish template](template/updates-monitor.json) is also available.
4. Install the global package-count correlation rule using the helper below. Supply a Super admin API token securely through `ZABBIX_API_TOKEN`; use `--ca-file` if your server uses a private CA.
5. Run a manual `status` check and allow time for the agent polling cycle.

```sh
python3 /usr/share/updates-monitor/setup-zabbix-correlation.py --url https://YOUR-ZABBIX/api_jsonrpc.php
```

DEB and RPM packages install the helper and templates in `/usr/share/updates-monitor/`. The helper's `--dry-run` option shows the scoped rule without changing Zabbix. It creates or updates that rule; it does not import the template.

The English and Polish templates share UUIDs, item keys and trigger logic. They are language alternatives of one template, not two independent templates to link simultaneously. Importing the other language updates presentation text on the existing template.

To test the configured agent locally:

```sh
zabbix_agentd -t updates.monitor.raw
zabbix_agentd -t updates.monitor.health
```

Use `zabbix_agent2` instead when that is the installed agent.

### Track program and template versions

The template compares the version reported by the host with its own version and a required minimum. Numeric comparison includes the package revision. A mismatch in either direction, or either component being below the minimum, raises a Warning. A monitor without a version field is treated as version zero. This compares the monitor with its **updates-monitor template**, not with the Zabbix server version.

The relevant template macros are `{$UPDATES.MONITOR.VERSION}`, `{$UPDATES.MONITOR.VERSION.CODE}` and `{$UPDATES.MONITOR.REQUIRED.VERSION.CODE}`. They are updated with software releases. Keep the host packages and imported template aligned.

Optional GitHub release checking in Zabbix is disabled in the export. To enable it:

1. Configure release access. For the public repository, remove the HTTP item's `Authorization` header when making unauthenticated requests. For private access, retain it and configure `{$UPDATES.MONITOR.GITHUB.TOKEN}` as a secret macro with a dedicated read-only token.
2. Enable `updates.monitor.latest.raw`, `updates.monitor.latest.version` and `updates.monitor.latest.version_code`.
3. Enable the three GitHub-specific triggers and set `{$UPDATES.MONITOR.GITHUB.CHECK}` to `1`.

The HTTP item checks hourly with TLS certificate verification enabled. Separate warnings identify an older host program, an older template, or missing latest-release data for one day. Equal or newer versions do not raise the GitHub update warnings. Host-side CLI release checking and Zabbix-side release checking are configured independently. Never put a token in an exported template or commit it to the repository.

### Understand the template's alerts

| Alert | When it is raised |
| --- | --- |
| Regular, security or kernel updates available | A valid category count becomes nonzero or changes; the count is part of the problem name. |
| Update check failed | Invalid scan results persist for two minutes while valid health shows the check service idle or failed. |
| No update monitor data for 10 minutes | Zabbix receives no raw package data for ten minutes. Repeated cached data alone do not prove a recent scan. |
| Automatic update checks are disabled | Valid health reports that the configured automatic-check mechanism is inactive. |
| Update check service failed | Valid health reports a failed check unit. |
| Update schedule status is unavailable | Health remains invalid for three minutes, is absent for five minutes, or its embedded timestamp is more than 180 seconds old. |
| Update check result is outdated | With an active schedule, the last successful scan is older than the configured interval plus 20 minutes. |
| Host reboot required | A reboot is indicated and all freshness, zero-package and idle-service conditions described above hold. |
| Cannot determine whether a reboot is required | The system reboot indicator is unknown. |
| Distribution upgrade available | A next release has been confirmed; recovery requires a confirmed no-upgrade result. |
| Mismatched or outdated updates-monitor versions | Host and template versions differ, or either is below the required minimum. |
| updates-monitor update available | Optional GitHub check reports a newer version than the installed host program. |
| Template update available | Optional GitHub check reports a newer version than the imported template. |
| Latest updates-monitor release data is unavailable | Optional latest-release data have been absent for one day. |

Package-category severities are listed in the workflow above; the remaining enabled alerts use Warning. Optional GitHub alerts and the legacy kernel-only alert are disabled by default.

### Inspect files, logs and service state

| Location | Purpose |
| --- | --- |
| `/etc/updates-monitor/schedule.json` | Persistent automatic-check interval and enabled flag. |
| `/run/updates-monitor/state.json` | Cached package counts, validity, check timestamp, release availability and monitor version. |
| `/run/updates-monitor/health.json` | Scheduler health, service state, interval, freshness and reboot indicators. |
| `/etc/cron.d/updates-monitor` | Minute-by-minute scheduler and boot entries. |
| `/etc/cron.d/updates-monitor-autoupgrade` | Optional self-update schedule. |
| `/var/log/updates-monitor-autoupgrade.log` | Output from scheduled self-updates. |
| `/etc/zabbix/updates-monitor/agent.conf` | UserParameter definitions shared by agent and agent 2. |
| `/usr/share/updates-monitor/` | DEB/RPM templates, correlation helper and reference agent configuration. |
| `/usr/lib/updates-monitor/` | DEB runtime modules. |
| `/usr/libexec/updates-monitor/` | RPM runtime modules. |

DEB/RPM install the CLI as `/usr/sbin/updates-monitor`. Check-service state codes are `0` inactive, `1` activating, `2` active, `3` deactivating and `4` failed. Distribution availability codes are `0` no confirmed upgrade, `1` available and `2` unknown/unsupported. Reboot codes are defined in the workflow above.

```sh
journalctl -u updates-monitor.service -n 50 --no-pager
journalctl -u updates-monitor-scheduler.service -n 50 --no-pager
systemctl status updates-monitor.service updates-monitor-scheduler.service
```

A successful oneshot may show `inactive`; inspect the exit result, health and last successful scan together. Network/repository failures, missing metadata, stale scans and agent communication failures describe different stages and should be diagnosed separately.

### Remove the package

On Debian/Ubuntu, `sudo apt purge updates-monitor` removes the package and its saved schedule. On an RPM system, use `sudo dnf remove updates-monitor`; saved configuration and schedule data may remain. Removing the monitor does not remove its imported Zabbix template or historical events.

## Maintenance and documentation

Published binaries and checksums are available under [GitHub Releases](https://github.com/g1n10l/updates-monitor/releases). Installer downloads retain the two most recent stable versions, including package revisions, with their SHA-256 files and DEB bundles. The previous version remains available for rollback. Older installer assets are removed after the new release is verified; source tags and release notes remain available. The installed English and Polish man pages document CLI usage. [Source and build notes](source%20code/README.md) describe the repository layout and test entry points. Created by **G1n10L**.

The following table compares implemented behavior. An implemented RPM feature still carries the experimental validation status described at the beginning of this document.

## Feature comparison

| Function | Debian / Ubuntu family | Community Red Hat family: AlmaLinux, Rocky Linux and compatible DNF 4 systems |
| --- | --- | --- |
| Installation format | DEB | Experimental, unsigned RPM |
| Live installation and operation verified | Debian: yes; Ubuntu: not yet | Not yet |
| Repository metadata refresh | APT | DNF |
| Current regular/security/kernel counters | Yes, three disjoint categories | Yes, three disjoint categories |
| Kernel candidates without a security advisory | Included in kernel category | Included in kernel category |
| Security classification source | APT security archive origin | DNF updateinfo advisories |
| Count matches a full package transaction | APT full-upgrade plan, including new dependencies, under matching metadata/settings | No; reports deduplicated upgrade candidates |
| Includes newly required dependencies in the count | Yes, from the APT plan | No equivalent transaction-resolution guarantee |
| Prevents repeated checks from accumulating counts | Yes | Yes |
| Retains counts and marks scan invalid after failure | Yes | Yes |
| Configurable scan intervals and manual status | Yes | Yes |
| Scheduler and health refresh every minute | `cron.service` | `crond.service` |
| Extra scan after package database changes | Yes, after dpkg locks are free | No; normal interval or manual scan |
| Distribution release availability | Debian metadata; Ubuntu release-upgrader | Unsupported; reports unknown |
| System reboot indication | `/run/reboot-required` | `dnf needs-restarting -r` |
| Running-kernel versus installed-image comparison | Yes, for recognised flavours | Yes, for recognised architectures/version formats |
| Scan freshness after package changes | dpkg database and lock checks | Recognised SQLite RPM database and WAL timestamps |
| Reboot alert after valid zero-package scan | Yes, when all freshness conditions hold | Implemented; depends on recognised RPM database and valid reboot sources |
| SELinux disabled/permissive/enforcing handling | Implemented; Debian modes tested | Implemented; target-system validation pending |
| Zabbix agent and agent 2 integration | Yes, with a separately configured agent | Yes, with a separately configured agent |
| English and Polish Zabbix templates | Yes | Same templates and item keys |
| Replace old count problem when a count changes | Yes, with global correlation rule | Yes, with the same rule |
| Scan, scheduler, service and freshness alerts | Yes | Yes |
| Program/template version comparison | Yes | Yes |
| Optional Zabbix GitHub release alerts | Yes; disabled by default | Yes; disabled by default |
| Optional monitor self-updates every 12 hours | DEB format preserved | RPM format preserved |
| English/Polish CLI, installer messages and manuals | Yes | Yes |
| Installs monitored operating system updates | No | No |
| Performs distribution migrations or host reboots | No | No |
