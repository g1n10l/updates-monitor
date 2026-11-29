# Source and build notes

For the tool description, intended distributions, complete runtime workflow, installation, commands, Zabbix setup and feature comparison, see the [main updates-monitor README](../README.md).

This directory contains the shared CLI, scheduler, self-updater, translations and Zabbix exports. `updates-monitor.py` is the APT scanner; `redhat/check.py` is the DNF scanner. The RPM edition targets community Enterprise Linux distributions such as AlmaLinux and Rocky Linux with DNF 4. It remains experimental; a successful build or a simulated test is not evidence of a successful installation on a target system.

## Build entry points

Run these commands from this directory in an appropriate build environment:

```sh
python3 build-deb.py
bash redhat/build-rpm.sh
```

Artifacts are written to `../install/`. After publishing and validating a new release, retain only the two most recent stable installer versions and their checksums, both here and in GitHub release assets. Keep source tags and release notes. A release must also refresh versioned aliases, SHA-256 files and download instructions consistently. Follow the Debian package validation requirements in [AGENTS.md](../AGENTS.md), including checks with `dpkg-deb` on Debian/Ubuntu and verification of the downloaded published artifact.

`build-zabbix-en.py` generates the English template from the Polish export and `zabbix-translations.en.json`. Both language exports retain the same UUIDs and monitoring logic.

## Tests

The executable test scripts are in `tests/test_*.py`. They cover package counts and dependencies, invalid/stale results, distribution and reboot detection, scheduling, CLI behavior, translations, templates, version comparison, self-updates and installation guards. Some scripts require Node.js. Package-dependent tests require the matching built DEB in `../install/`.

`tests/test_packaged_cli.py` runs complete English and Polish status output using the CLI and translation module extracted from the actual DEB. Service and network behavior are stubbed in that test; real installation and runtime checks on target systems remain separate validation steps.

Legacy package-specific instructions are retained in [README.txt](README.txt) and [redhat/README.txt](redhat/README.txt). The main README is the current user-facing description.
