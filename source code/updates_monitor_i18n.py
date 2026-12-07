"""English and Polish messages without external locale dependencies.

UPDATES_MONITOR_LANG overrides LC_ALL, LC_MESSAGES and LANG, in that order.
Polish locales select Polish; C/POSIX and other locales use English.
"""
import os


def language():
    selected = next((os.environ[k] for k in ('UPDATES_MONITOR_LANG', 'LC_ALL', 'LC_MESSAGES', 'LANG') if os.environ.get(k)), 'en')
    return 'pl' if selected.lower().split('_')[0].split('-')[0].split('.')[0] == 'pl' else 'en'


def tr(message):
    return MESSAGES.get(message, message) if language() == 'en' else message


MESSAGES = {
 'Odrzucono przekierowanie bez HTTPS.': 'Rejected a redirect without HTTPS.',
 'W wydaniu GitHub brakuje jednoznacznego pliku: ': 'The GitHub release lacks a unique file: ',
 'Inny menedżer pakietów nadal blokuje APT.': 'Another package manager is still holding the APT lock.',
 'Obsługiwane są wyłącznie pakiety DEB i RPM.': 'Only DEB and RPM packages are supported.',
 '\nAUTOMATYCZNA AKTUALIZACJA UPDATES-MONITOR': '\nUPDATES-MONITOR AUTOMATIC UPDATES',
 '  Włączona (codziennie o 00:00 i 12:00)': '  Enabled (daily at 00:00 and 12:00)',
 '  Wyłączona': '  Disabled',
 '  Włącz: sudo updates-monitor auto-upgrade': '  Enable: sudo updates-monitor auto-upgrade','\nDYSTRYBUCJA / DIST-UPGRADE': '\nDISTRIBUTION / DIST-UPGRADE',
 '\nHARMONOGRAM': '\nSCHEDULE',
 '\nPAKIETY DO ZAINSTALOWANIA': '\nPACKAGES TO INSTALL',
 '\nPODSUMOWANIE': '\nSUMMARY',
 '\nRESTART': '\nREBOOT',
 '\nWERSJA UPDATES-MONITOR': '\nUPDATES-MONITOR VERSION',
 '  Aktualizacja updates-monitor dostępna (%s)': '  updates-monitor update available (%s)',
 '  Cron:       ': '  Cron:       ',
 '  Docelowa:  ': '  Target:    ',
 '  Najnowsza: ': '  Latest:    ',
 '  Źródło:    ': '  Source:    ',
 '  GitHub:        ': '  GitHub:        ',
 '  Interwał:   ': '  Interval:   ',
 '  Obecna:    ': '  Current:   ',
 '  Powód:     ': '  Reason:    ',
 '  Powód:        ': '  Reason:        ',
 '  Restart niewymagany': '  No reboot required',
 '  Stan nieznany': '  Status unknown',
 '  Stan:       ': '  Status:     ',
 '  Stan:         nieznany': '  Status:        unknown',
 '  Stan:      brak nowszego wydania': '  Status:    no newer release',
 '  Stan:      dostępna aktualizacja dystrybucji': '  Status:    distribution upgrade available',
 '  Stan:      nieznany': '  Status:    unknown',
 '  Stan:      wynik nieaktualny': '  Status:    outdated result',
 '  Usługa:     ': '  Service:    ',
 '  Zainstalowana jest aktualna wersja.': '  The installed version is up to date.',
 '  Zainstalowana wersja jest nowsza od wydania GitHub.': '  The installed version is newer than the GitHub '
                                                          'release.',
 '  Zainstalowana: ': '  Installed:     ',
 ' (autostart: ': ' (autostart: ',
 'Aktualizacja przerwana: %s': 'Update aborted: %s',
 'Aktualizacja updates-monitor do wersji %s zakończona.': 'updates-monitor updated to version %s.',
 'Archiwum instalatora jest poprawne.': 'The installer archive is valid.',
 'Automatyczna aktualizacja updates-monitor wyłączona. Trwająca aktualizacja może się zakończyć.': 'Automatic '
                                                                                                   'updates '
                                                                                                   'of '
                                                                                                   'updates-monitor '
                                                                                                   'disabled. '
                                                                                                   'An '
                                                                                                   'update '
                                                                                                   'already '
                                                                                                   'in '
                                                                                                   'progress '
                                                                                                   'may '
                                                                                                   'finish.',
 'Automatyczna aktualizacja updates-monitor włączona co 12 godzin (00:00 i 12:00).': 'Automatic updates of '
                                                                                     'updates-monitor '
                                                                                     'enabled every 12 hours '
                                                                                     '(00:00 and 12:00).',
 'Automatyczne sprawdzanie aktualizacji wyłączone.': 'Automatic update checks disabled.',
 'Automatyczne sprawdzanie włączone. Interwał: %s': 'Automatic update checks enabled. Interval: %s',
 'Bezpieczeństwa': 'Security',
 'Brak agenta Zabbix; wyniki nie będą dostępne w Zabbiksie do czasu instalacji i konfiguracji agenta.': 'No '
                                                                                                        'Zabbix '
                                                                                                        'agent; '
                                                                                                        'install '
                                                                                                        'and '
                                                                                                        'configure '
                                                                                                        'an '
                                                                                                        'agent '
                                                                                                        'to '
                                                                                                        'make '
                                                                                                        'results '
                                                                                                        'available '
                                                                                                        'in '
                                                                                                        'Zabbix.',
 'Brak do-release-upgrade z pakietu ubuntu-release-upgrader-core': 'do-release-upgrade from '
                                                                   'ubuntu-release-upgrader-core is missing',
 'Brak nazwy wydania Debiana': 'Debian release codename is missing',
 'Brak nowszej wersji updates-monitor. Zainstalowana: %s; GitHub: %s.': 'No newer version of '
                                                                        'updates-monitor. Installed: %s; '
                                                                        'GitHub: %s.',
 'Brak numeru stabilnego wydania Debiana': 'Debian stable release version is missing',
 'Brak pliku sumy SHA-256: %s. Pobierz pakiet razem z jego sumą.': 'SHA-256 file missing: %s. Download the '
                                                                   'package together with its checksum.',
 'Brak poprawnego stabilnego wydania GitHub.': 'No valid stable GitHub release.',
 'Brak potwierdzonej ścieżki do następnego wydania Debiana': 'No verified upgrade path to the next Debian '
                                                             'release',
 'Brak zapisanych błędów.': 'No errors recorded.',
 'Błąd harmonogramu:': 'Scheduler error:',
 'Błąd kontroli aktualizacji:': 'Update check failed:',
 'GitHub HTTP %s. Dla prywatnego repozytorium ustaw UPDATES_MONITOR_GITHUB_TOKEN z uprawnieniem Contents: read.': 'GitHub '
                                                                                                                  'HTTP '
                                                                                                                  '%s. '
                                                                                                                  'For '
                                                                                                                  'a '
                                                                                                                  'private '
                                                                                                                  'repository, '
                                                                                                                  'set '
                                                                                                                  'UPDATES_MONITOR_GITHUB_TOKEN '
                                                                                                                  'with '
                                                                                                                  'Contents: '
                                                                                                                  'read '
                                                                                                                  'permission.',
 'Inna aktualizacja updates-monitor już trwa.': 'Another updates-monitor update is already in progress.',
 'Instalowanie updates-monitor %s...': 'Installing updates-monitor %s...',
 'Katalog docelowy już istnieje.': 'The destination directory already exists.',
 'Kernel': 'Kernel',
 'Kontrola nie powiodła się. Szczegóły: journalctl -u updates-monitor.service -n 50 --no-pager': 'The check '
                                                                                                 'failed. '
                                                                                                 'Details: '
                                                                                                 'journalctl '
                                                                                                 '-u '
                                                                                                 'updates-monitor.service '
                                                                                                 '-n 50 '
                                                                                                 '--no-pager',
 'Nie można odczytać dziennika usługi.': 'Cannot read the service journal.',
 'Nie można odczytać wyniku:': 'Cannot read the result:',
 'Nie można porównać wersji kernela:': 'Cannot compare kernel versions:',
 'Nie można potwierdzić dostępności wydania Ubuntu: ': 'Cannot verify Ubuntu release availability: ',
 'Nie można sprawdzić restartu:': 'Cannot check reboot status:',
 'Nie znaleziono agenta Zabbix. Monitoring przez Zabbix nie będzie dostępny do czasu jego instalacji i konfiguracji.': 'Zabbix '
                                                                                                                       'agent '
                                                                                                                       'not '
                                                                                                                       'found. '
                                                                                                                       'Install '
                                                                                                                       'and '
                                                                                                                       'configure '
                                                                                                                       'an '
                                                                                                                       'agent '
                                                                                                                       'to '
                                                                                                                       'enable '
                                                                                                                       'Zabbix '
                                                                                                                       'monitoring.',
 'Nie znaleziono pakietu .deb.': '.deb package not found.',
 'Nieobsługiwany interwał.': 'Unsupported interval.',
 'Nieoczekiwany wynik DNF: ': 'Unexpected DNF output: ',
 'Nieprawidłowa konfiguracja harmonogramu': 'Invalid schedule configuration',
 'Nieprawidłowa wersja wydania: ': 'Invalid release version: ',
 'Nieprawidłowe metadane wydania Debiana': 'Invalid Debian release metadata',
 'Nieprawidłowy adres API GitHub.': 'Invalid GitHub API URL.',
 'Nieprawidłowy plik SHA-256.': 'Invalid SHA-256 file.',
 'Nieprawidłowy plik sumy SHA-256.': 'Invalid SHA-256 checksum file.',
 'Nieprawidłowy token GitHub.': 'Invalid GitHub token.',
 'Niezgodna nazwa, wersja lub architektura pakietu DEB.': 'DEB package name, version or architecture does '
                                                          'not match.',
 'Niezgodna nazwa, wersja lub architektura pakietu RPM.': 'RPM package name, version or architecture does '
                                                          'not match.',
 'Nieznana wersja Debiana': 'Unknown Debian version',
 'Nieznany stan usługi: ': 'Unknown service state: ',
 'Obsługiwane są Debian i Ubuntu.': 'Debian and Ubuntu are supported.',
 'Odpowiedź GitHuba przekracza limit rozmiaru.': 'GitHub response exceeds the size limit.',
 'Ostatnia kontrola: ': 'Last check:       ',
 'Ostatnie błędy usługi (do 10 wpisów z journalctl, także z poprzednich uruchomień):': 'Recent service '
                                                                                       'errors (up to 10 '
                                                                                       'journalctl entries, '
                                                                                       'including previous '
                                                                                       'runs):',
 'Plik github-token musi należeć do root i mieć uprawnienia 600.': 'The github-token file must be owned by '
                                                                   'root and have permissions 600.',
 'Plik nie jest poprawnym pakietem DEB. Instalacja przerwana.': 'The file is not a valid DEB package. '
                                                                'Installation aborted.',
 'Pobieranie updates-monitor %s...': 'Downloading updates-monitor %s...',
 'Podaj najwyżej jedną ścieżkę do pakietu .deb.': 'Specify at most one .deb package path.',
 'Przed instalacją pakietu usuń starą instalację ręcznie zgodnie z dokumentacją.': 'Before installing this '
                                                                                   'package, remove the old '
                                                                                   'installation manually as '
                                                                                   'described in the '
                                                                                   'documentation.',
 'Regularne': 'Regular',
 'Rozpakowano pliki do: %s': 'Files extracted to: %s',
 'SELinux enforcing wymaga narzędzi semanage i restorecon.': 'SELinux enforcing requires the semanage and '
                                                             'restorecon tools.',
 'SELinux enforcing wymaga semanage i restorecon.': 'SELinux enforcing requires semanage and restorecon.',
 'SELinux permissive bez narzędzi; pomijam konfigurację etykiet.': 'SELinux is permissive and its tools are '
                                                                   'missing; skipping label configuration.',
 'Sprawdza aktualizacje APT; nie instaluje pakietów.': 'Checks APT updates without installing packages.',
 'Suma SHA-256 nie zgadza się. Instalacja przerwana.': 'SHA-256 checksum mismatch. Installation aborted.',
 'Suma SHA-256 pakietu nie zgadza się. Pobierz pakiet ponownie; instalacja przerwana.': 'Package SHA-256 '
                                                                                        'checksum mismatch. '
                                                                                        'Download the '
                                                                                        'package again; '
                                                                                        'installation '
                                                                                        'aborted.',
 'Systemd nie jest uruchomiony; uruchom cron i agenta po starcie systemu.': 'systemd is not running; start '
                                                                            'cron and the agent after boot.',
 'To nie jest pakiet updates-monitor.': 'This is not an updates-monitor package.',
 'Trwa sprawdzanie aktualizacji...': 'Checking for updates...',
 'Uruchom auto-upgrade z zainstalowanego programu.': 'Run auto-upgrade from the installed program.',
 'Uruchom instalator przez sudo.': 'Run the installer using sudo.',
 'Uruchom: sudo bash install-deb.sh [ścieżka-do-pakietu.deb]': 'Run: sudo bash install-deb.sh '
                                                               '[path-to-package.deb]',
 'Uruchom: updates-monitor auto-upgrade': 'Run: updates-monitor auto-upgrade',
 'Użycie: scheduler.py init|tick|show|enable 0/1|interval wartość': 'Usage: scheduler.py '
                                                                    'init|tick|show|enable 0/1|interval '
                                                                    'value',
 'Użycie: updates-monitor status | auto-upgrade | no-auto-upgrade | interval {0|2h|6h|12h|1D|5D|10D|15D|30D}': 'Usage: '
                                                                                                             'updates-monitor '
                                                                                                             '[--lang '
                                                                                                             'en|pl] '
                                                                                                             'status '
                                                                                                             '| '
                                                                                                             'auto-upgrade '
                                                                                                             '| '
                                                                                                             'no-auto-upgrade '
                                                                                                             '| '
                                                                                                             'interval '
                                                                                                             '{0|2h|6h|12h|1D|5D|10D|15D|30D}',
 'Wykryto instalację updates-monitor w /usr/local.': 'An updates-monitor installation was found in '
                                                     '/usr/local.',
 'Wykrywanie aktualizacji dystrybucji obsługuje Debian i Ubuntu': 'Distribution upgrade detection supports '
                                                                  'Debian and Ubuntu',
 'Wykrywanie wydania obsługuje RHEL, AlmaLinux, Rocky Linux, CentOS Stream, Oracle Linux i Fedorę': 'Release detection supports RHEL, AlmaLinux, Rocky Linux, CentOS Stream, Oracle Linux and Fedora',
 'Nieznana wersja systemu: ': 'Unknown system version: ',
 'Brak listy wydań na stronie producenta: ': 'No release list on the vendor site: ',
 'Brak potwierdzonej ścieżki do następnego wydania: ': 'No confirmed path to the next release: ',
 'Wymagane uprawnienia root.': 'Root privileges are required.',
 'Wymagany jest systemd.': 'systemd is required.',
 'Wynik kontroli:    ': 'Check result:     ',
 'Zainstalowano. Uruchom pierwszą kontrolę: systemctl start updates-monitor.service': 'Installed. Run the '
                                                                                      'first check: '
                                                                                      'systemctl start '
                                                                                      'updates-monitor.service',
 'brak': 'none',
 'nieaktualny': 'outdated',
 'nieprawidłowe liczniki': 'invalid package counts',
 'nieznana': 'unknown',
 'nieznany': 'unknown',
 'poprawny': 'valid',
 'wymagany restart systemu': 'system reboot required',
 'wyłączony': 'disabled',
 'włączony': 'enabled'}
