updates-monitor — wersja RPM dla systemów z DNF 4

Wariant przeznaczony do budowania na RHEL 8/9 i zgodnych systemach. Wymaga
systemd, dnf, cronie, python3 i util-linux. Nie instaluje agenta Zabbix.

Budowanie na systemie docelowym z pakietem rpm-build:
  ./redhat/build-rpm.sh
Instalacja i usunięcie powstałego pakietu:
  sudo dnf install ./../install/updates-monitor-0.5.19-7.noarch.rpm
  sudo dnf remove updates-monitor

Polecenia: sudo updates-monitor status oraz sudo updates-monitor interval 1D.
Dostępne interwały: 2h, 6h, 12h, 1D, 5D, 10D, 15D, 30D; domyślnie 1D.
Cron uruchamia sprawdzenie po restarcie i według wybranego interwału.
Wyniki przekazywane są przez istniejący szablon zabbix-updates-monitor.json.
Ponowna instalacja pakietu RPM odtwarza brakujący agent.conf bez zmiany
istniejącego pliku konfiguracyjnego.
Należy przypisać szablon do hosta; mimo nazwy Debian Ubuntu klucze są zgodne.

DNF repoquery wskazuje dostępne aktualizacje, a nie rozwiązaną transakcję.
Pakiety liczone są według nazwy i architektury. Klasyfikacja bezpieczeństwa
wymaga metadanych updateinfo w repozytoriach; jeśli ich brakuje, aktualizacje
bezpieczeństwa mogą zostać zakwalifikowane jako regularne. Nie dodawaj
repozytoriów bez odpowiednich metadanych, jeśli podział ma być wiarygodny.
Przy problemie z pobraniem metadanych wynik jest oznaczany jako nieaktualny.
Każda udana kontrola zapisuje bieżące liczby kandydatów aktualizacji.
Powtórne sprawdzenie tych samych pakietów nie zwiększa liczników.
Trzy kategorie są rozłączne; pozycja Razem została usunięta.

Zmiana dodatniej sumy tworzy nowy alarm i zamyka poprzedni alarm hosta
i kategorii. Wymaga reguły korelacji zabbix-updates-monitor-correlation.json,
konfigurowanej przez setup-zabbix-correlation.py. Szczegóły w głównym README.

AKTUALIZACJA DYSTRYBUCJI / DIST-UPGRADE

Osobna pozycja status pokazuje wersję obecną, docelową i dostępność wydania.
Debian porównuje główną wersję z oficjalnymi metadanymi HTTPS stable/oldstable;
proponuje wyłącznie kolejną wersję główną. Wydania punktowe nie wywołują alarmu.
Ubuntu używa do-release-upgrade -c z pakietu ubuntu-release-upgrader-core.
Błąd sieci, brak narzędzia lub nieobsługiwany system oznacza stan nieznany.
RPM odczytuje zainstalowaną wersję z /etc/os-release i porównuje ją z listą
wydań na stronie producenta: RHEL (access.redhat.com, wydania po dacie GA),
AlmaLinux (repo.almalinux.org), Rocky Linux (dl.rockylinux.org), CentOS Stream
(mirror.stream.centos.org), Oracle Linux (yum.oracle.com) i Fedora
(bodhi.fedoraproject.org). Proponowana jest tylko kolejna wersja główna. Gdy
nowszej nie ma, status pokazuje najnowsze wydanie producenta (Najnowsza) oraz
źródło informacji. Nowsze wydanie podrzędne (np. 9.6 -> 9.9) instaluje zwykłe
dnf upgrade i nie wywołuje alarmu. Kontrola odbywa się przy skanie.
Wyzwalacz Zabbixa zgłasza dostępne wydanie z poziomem Warning; stan nieznany
nie zamyka istniejącego alarmu. Klucze: updates.monitor.dist_upgrade.available
(0: brak, 1: dostępne, 2: nieznane), .current, .target oraz .error. Wymagana
jest aktualizacja skryptu i import szablonu. Nie zmienia repozytoriów ani nie
uruchamia migracji. Samo apt dist-upgrade dotyczy obecnych repozytoriów.

WERSJA PROGRAMU I SZABLONU

Pierwszy wiersz pokazuje wersję updates-monitor z rewizją pakietu. Pozycja Razem
została usunięta. Wyzwalacz porównuje wersję skryptu z wersją szablonu i minimalną
wymaganą wersją. Alarm działa w obu kierunkach. Starszy skrypt bez numeru wersji
jest traktowany jako wersja zero. Nie dotyczy wersji samego serwera Zabbix.
Opcjonalny odczyt GitHub Releases wymaga dedykowanego tokena Contents: read
dla prywatnego repozytorium w tajnym makrze UPDATES.MONITOR.GITHUB.TOKEN.
Należy włączyć pozycje latest.*, trzy dodatkowe wyzwalacze GitHuba i ustawić UPDATES.MONITOR.GITHUB.CHECK na 1.
Brak danych o wydaniu po dobie wywołuje osobny alarm. Szczegóły w README.md.

AUTOMATYCZNA AKTUALIZACJA PROGRAMU

sudo updates-monitor auto-upgrade włącza aktualizację samego programu co 12 godzin,
o 00:00 i 12:00 czasu hosta, i od razu sprawdza najnowsze stabilne GitHub Release.
Zaplanowane uruchomienie startuje do 30 minut później, ze stałym opóźnieniem
dla danego hosta, aby hosty nie odpytywały GitHuba jednocześnie.
Harmonogram kontroli pakietów systemowych pozostaje bez zmian. Wersje równe lub
starsze są pomijane. Wymagany jest instalator DEB lub RPM odpowiadający
obecnej instalacji i plik .sha256 w zasobach wydania. Suma i format pakietu są
sprawdzane przed instalacją. Brak plików lub błąd pobierania przerywa instalację.
Dla prywatnego repozytorium ustaw UPDATES_MONITOR_GITHUB_TOKEN z uprawnieniem
Contents: read i przekaż zmienną przez sudo --preserve-env=UPDATES_MONITOR_GITHUB_TOKEN.
Token zostaje zapisany w /etc/updates-monitor/github-token, root:root, tryb 600.
Wyłączenie: sudo updates-monitor no-autoupgrade.
Log: /var/log/updates-monitor-autoupgrade.log. Szablon importuj do Zabbixa osobno.

JĘZYK POLSKI I ANGIELSKI

Wybór języka: UPDATES_MONITOR_LANG, LC_ALL, LC_MESSAGES, LANG (w tej kolejności).
Polskie ustawienia wybierają polski; C, POSIX i pozostałe angielski.
Wymuszenie dla jednego polecenia:
  sudo updates-monitor --lang en status
  sudo updates-monitor --lang pl status
Strony podręcznika:
  man -L en updates-monitor
  man -L pl updates-monitor
Język man wybiera man, niezależnie od --lang programu.
Angielski eksport szablonu Zabbixa: zabbix-updates-monitor.en.json.
To alternatywne tłumaczenie tego samego szablonu; import zmienia jego opisy,
ale zachowuje UUID, klucze, wyrażenia i powiązania. Nie jest importowany automatycznie.
