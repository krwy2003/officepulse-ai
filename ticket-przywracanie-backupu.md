# Zgłoszenie #OP-2417: Błąd przywracania kopii zapasowej bazy PostgreSQL

| Pole | Wartość |
|---|---|
| **ID zgłoszenia** | OP-2417 |
| **Status** | Otwarte (Open) |
| **Priorytet** | **High** |
| **Kategoria** | Backup / Baza danych |
| **Przypisane do** | IT Helpdesk / SysAdmin |
| **Zgłaszający** | Anna Kowalska (DevOps) |
| **Środowisko** | Produkcyjne (OfficePulse) |
| **Data zgłoszenia** | 2026-12-06 |

## 1. Opis problemu
Podczas testowego przywracania kopii zapasowej wykonanej przed wdrożeniem (plik `backup_pre_deploy.dump`) polecenie `pg_restore` zakończyło się błędem. Baza `officepulse` nie została w pełni odtworzona.

## 2. Kroki do odtworzenia
1. Zaloguj się na serwer bazodanowy przez VPN oraz SSH.
2. Wykonaj ręczny backup zgodnie z procedurą:
   `pg_dump -U officepulse -F c -f backup_pre_deploy.dump officepulse`
3. Spróbuj przywrócić plik na pustej bazie testowej:
   `pg_restore -U officepulse -d officepulse_test backup_pre_deploy.dump`
4. Obserwuj komunikat błędu w konsoli.

## 3. Oczekiwane zachowanie
Baza testowa zostaje w całości odtworzona bez błędów, a liczba rekordów w kluczowych tabelach zgadza się ze środowiskiem produkcyjnym.

## 4. Rzeczywiste zachowanie
Przywracanie przerywa się z komunikatem:

```
pg_restore: error: could not read from input file: end of file
```

Rozmiar pliku jest wyraźnie mniejszy niż w poprzednich backupach (ok. 1,2 GB zamiast ok. 3,8 GB).

## 5. Weryfikacja wstępna
- [x] Sprawdzono rozmiar pliku wynikowego.
- [x] Porównano sumę kontrolną SHA-256, która **nie zgadza się** z zapisaną po wykonaniu backupu.
- [ ] Sprawdzenie wolnego miejsca na dysku w trakcie tworzenia backupu.
- [ ] Weryfikacja ostatniego pełnego backupu (02:00 UTC) oraz kopii przyrostowych.

## 6. Wpływ na biznes
Brak zweryfikowanej kopii przed planowanym wdrożeniem. Wdrożenie powinno zostać wstrzymane do czasu wyjaśnienia problemu. Automatyczne kopie z harmonogramu (pełne codziennie, przyrostowe co 6 godzin) są nadal dostępne, ale ich poprawność nie została jeszcze potwierdzona.

## 7. Załączniki
- `pg_restore_error.log`
- `sha256_comparison.txt`

## 8. Historia zgłoszenia
| Data i godzina (UTC) | Autor | Akcja |
|---|---|---|
| 2026-12-06 09:15 | Anna Kowalska | Utworzono zgłoszenie z priorytetem high |
| 2026-12-06 09:20 | System | Przypisano do zespołu IT Helpdesk / SysAdmin |
| 2026-12-06 09:45 | Jan Nowak (SysAdmin) | Rozpoczęto analizę, sprawdzanie przestrzeni dyskowej |
