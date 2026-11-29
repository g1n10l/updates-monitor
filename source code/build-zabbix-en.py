#!/usr/bin/env python3
"""Build the English alternative of the same Zabbix template.

UUIDs, keys, macros, expressions, tags and collection settings remain identical.
Only presentation strings and value-map references are translated.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DISPLAY = {'name', 'description', 'event_name', 'opdata', 'newvalue'}


def build():
    translations = json.loads((ROOT / 'zabbix-translations.en.json').read_text())
    data = json.loads((ROOT / 'zabbix-updates-monitor.json').read_text())
    def translate(value):
        if isinstance(value, dict):
            return {k: translations.get(v, v) if k in DISPLAY and isinstance(v, str) else translate(v) for k, v in value.items()}
        if isinstance(value, list):
            return [translate(v) for v in value]
        return value
    output = json.dumps(translate(data), ensure_ascii=False, indent=2) + '\n'
    (ROOT / 'zabbix-updates-monitor.en.json').write_text(output)
    (ROOT.parent / 'template/updates-monitor.en.json').write_text(output)
    (ROOT.parent / 'template/updates-monitor.json').write_bytes((ROOT / 'zabbix-updates-monitor.json').read_bytes())


if __name__ == '__main__':
    build()
