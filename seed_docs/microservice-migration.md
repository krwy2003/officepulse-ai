# Procedura migracji mikrousługi

Dokument opisuje standardowy proces migracji mikrousługi do nowego środowiska klastrowego.

## Etapy migracji
1. Zaktualizuj manifest Helm w repozytorium `infra-charts` (wersja obrazu oraz limity CPU/RAM).
2. Wykonaj migrację bazy danych w trybie zero-downtime przed przełączeniem ruchu.
3. Wdróż nową wersję poleceniem:
   `helm upgrade --install <service-name> ./charts/<service-name> -n production`
4. Zweryfikuj metryki w Grafanie oraz logi błędów przez 15 minut po wdrożeniu.
