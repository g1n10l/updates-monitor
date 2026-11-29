#!/usr/bin/env python3
"""Language precedence, translated messages, manuals and Zabbix identities."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from updates_monitor_i18n import language, tr, MESSAGES

for env, expected in [({},'en'),({'LANG':'C'},'en'),({'LANG':'POSIX'},'en'),
                      ({'LANG':'pl_PL.UTF-8'},'pl'),({'LANG':'en_US.UTF-8'},'en'),
                      ({'LANG':'pl_PL.UTF-8','LC_MESSAGES':'en_US.UTF-8'},'en'),
                      ({'LANG':'en_US.UTF-8','LC_MESSAGES':'pl_PL.UTF-8'},'pl'),
                      ({'LC_ALL':'C','LC_MESSAGES':'pl_PL.UTF-8'},'en'),
                      ({'UPDATES_MONITOR_LANG':'pl','LC_ALL':'C'},'pl'),
                      ({'UPDATES_MONITOR_LANG':'en','LC_ALL':'pl_PL.UTF-8'},'en')]:
    with patch.dict(os.environ, env, clear=True):
        assert language() == expected, env
        assert tr('Wymagane uprawnienia root.') == ('Wymagane uprawnienia root.' if expected=='pl' else 'Root privileges are required.')
for pl,en in MESSAGES.items():
    assert re.findall(r'%[sd]',pl)==re.findall(r'%[sd]',en),(pl,en)

spec=importlib.util.spec_from_file_location('i18n_autoupgrade', ROOT/'updates-monitor-autoupgrade.py')
auto=importlib.util.module_from_spec(spec);spec.loader.exec_module(auto)
with patch.dict(os.environ, {'UPDATES_MONITOR_LANG':'en'}, clear=True):
    for latest,current,expected in [('0.5.20-1','0.5.19-2','update available'),('0.5.19-2','0.5.19-2','up to date'),('0.5.18-1','0.5.19-2','newer than')]:
        output=io.StringIO()
        with patch.object(auto,'latest_release',return_value={'tag_name':latest}),patch.object(auto,'credential',return_value=''),contextlib.redirect_stdout(output):
            assert auto.check_status(current)==0
        assert expected in output.getvalue(),output.getvalue()
        assert 'Zainstalowana' not in output.getvalue()
    output=io.StringIO()
    with patch.object(auto,'latest_release',side_effect=OSError('offline')),patch.object(auto,'credential',return_value=''),contextlib.redirect_stdout(output):
        assert auto.check_status('0.5.19-2')==1
    assert 'Status:        unknown' in output.getvalue()

for lang,expected in [('en','By default, updates are checked once per day.'),('pl','Domyślnie interwał sprawdzania aktualizacji jest ustawiony na 1 dzień.')]:
    env=dict(os.environ,UPDATES_MONITOR_LANG=lang)
    r=subprocess.run(['sh','-c','. "$1"; updates_monitor_install_message','sh',str(ROOT/'install-message.sh')],env=env,text=True,capture_output=True)
    assert r.returncode==0 and expected in r.stdout,r
    r=subprocess.run(['bash',str(ROOT/'updates-monitor'),'--lang',lang,'--help'],env=env,text=True,capture_output=True)
    assert r.returncode==0 and ('Usage:' if lang=='en' else 'Użycie:') in r.stdout,r

pl=json.loads((ROOT/'zabbix-updates-monitor.json').read_text())
en=json.loads((ROOT/'zabbix-updates-monitor.en.json').read_text())
labels=json.loads((ROOT/'zabbix-translations.en.json').read_text())
fields={'name','description','event_name','opdata','newvalue'}
seen=0

def compare(a,b):
    global seen
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for key,value in a.items():
            if key in fields and isinstance(value,str):
                assert b[key]==labels.get(value,value),(key,value,b[key])
                if value in labels:seen+=1
            else:compare(value,b[key])
    elif isinstance(a,list):
        assert len(a)==len(b)
        for x,y in zip(a,b):compare(x,y)
    else:assert a==b,(a,b)
compare(pl,en)
assert seen>80,seen
assert (ROOT/'zabbix-updates-monitor.en.json').read_bytes()==(ROOT.parent/'template/updates-monitor.en.json').read_bytes()
for path in ['updates-monitor.en.8','updates-monitor.8','redhat/updates-monitor.8']:
    text=(ROOT/path).read_text()
    assert '--lang' in text and 'man -L en updates-monitor' in text and 'man -L pl updates-monitor' in text,path
assert '.SH DESCRIPTION' in (ROOT/'updates-monitor.en.8').read_text()
assert '.SH OPIS' in (ROOT/'updates-monitor.8').read_text()
print('OK: language precedence, English/Polish CLI and installer, version checks, both manuals and translated Zabbix presentation with unchanged logic')
