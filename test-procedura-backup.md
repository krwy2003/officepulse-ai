# Procedura tworzenia kopii zapasowych (Backup) w OfficePulse

## 1. Cel dokumentu
Ten dokument opisuje standardową procedurę wykonywania i weryfikacji kopii zapasowych bazy danych PostgreSQL oraz plików w środowisku produkcyjnym.

## 2. Harmonogram kopii zapasowych
- **Pełny backup (Full):** codziennie o godzinie 02:00 UTC.
- **Kopia przyrostowa (Incremental):** co 6 godzin.
- **Retencja:** kopie dzienne przechowujemy przez 14 dni, a kopie miesięczne przez 6 miesięcy.

## 3. Jak ręcznie wykonać backup przed wdrożeniem
1. Zaloguj się na serwer bazodanowy przez VPN oraz SSH.
2. Uruchom polecenie `pg_dump -U officepulse -F c -f backup_pre_deploy.dump officepulse`.
3. Sprawdź rozmiar pliku wynikowego oraz sumę kontrolną SHA-256.

## 4. Kontakt w razie awarii
W przypadku błędu przywracania kopii zapasowej utwórz zgłoszenie dla zespołu **IT Helpdesk / SysAdmin** z priorytetem **high**.
