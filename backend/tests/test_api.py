import asyncio
import os

# ustawiamy baze w pamieci i wylaczamy zewnetrzne polaczenie do Ollama na czas testow
os.environ["DATABASE_URL"] = "memory://"
os.environ["OLLAMA_BASE_URL"] = "disabled"

import httpx  # noqa: E402
from app.main import app, seed_initial_documents  # noqa: E402


async def uruchom_testy_api():
    await seed_initial_documents()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. sprawdzenie endpointu health i blokady dla niezalogowanych
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

        niezalogowany = await client.get("/documents")
        assert niezalogowany.status_code == 401

        # 2. sprawdzenie zasad REGEX przy blednym logowaniu i rejestracji
        zly_login = await client.post("/auth/login", json={"username": "zly login!", "password": "demo123"})
        assert zly_login.status_code == 400

        zle_haslo_format = await client.post("/auth/login", json={"username": "pracownik", "password": "ab"})
        assert zle_haslo_format.status_code == 400

        bledne_haslo = await client.post("/auth/login", json={"username": "pracownik", "password": "zlehaslo99"})
        assert bledne_haslo.status_code == 401

        zly_email_reg = await client.post(
            "/auth/register",
            json={
                "username": "janek12",
                "email": "zly_email_bez_malpy",
                "full_name": "Jan Kowalski",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert zly_email_reg.status_code == 400

        pusty_email_reg = await client.post(
            "/auth/register",
            json={
                "username": "janek12",
                "email": "   ",
                "full_name": "Jan Kowalski",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert pusty_email_reg.status_code == 400

        podwojna_kropka_email = await client.post(
            "/auth/register",
            json={
                "username": "janek12",
                "email": "jan..kowalski@firma.pl",
                "full_name": "Jan Kowalski",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert podwojna_kropka_email.status_code == 400

        zle_imie_reg = await client.post(
            "/auth/register",
            json={
                "username": "janek12",
                "email": "janek@firma.pl",
                "full_name": "Jan 12345",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert zle_imie_reg.status_code == 400

        slabe_haslo_reg = await client.post(
            "/auth/register",
            json={
                "username": "janek12",
                "email": "janek@firma.pl",
                "full_name": "Jan Kowalski",
                "role": "employee",
                "department": "Engineering",
                "password": "samelitery",
            },
        )
        assert slabe_haslo_reg.status_code == 400

        # 3. poprawna rejestracja konta pracownika oraz konta administratora
        reg_prac = await client.post(
            "/auth/register",
            json={
                "username": "nowy_dev",
                "email": "nowy@officepulse.local",
                "full_name": "Piotr Zieliński",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert reg_prac.status_code == 201
        assert reg_prac.json()["user"]["role"] == "employee"

        reg_mgr = await client.post(
            "/auth/register",
            json={
                "username": "nowy_manager",
                "email": "manager@officepulse.local",
                "full_name": "Katarzyna Wiśniewska",
                "role": "admin",
                "department": "IT / DevOps",
                "password": "haslo123",
            },
        )
        assert reg_mgr.status_code == 201
        assert reg_mgr.json()["user"]["role"] == "admin"

        # 3b. sprawdzenie blokady duplikatu loginu oraz duplikatu emaila (rozne warianty)
        duplikat_loginu = await client.post(
            "/auth/register",
            json={
                "username": "NOWY_DEV",
                "email": "inny_adres@officepulse.local",
                "full_name": "Inny Pracownik",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert duplikat_loginu.status_code == 409

        duplikat_emaila = await client.post(
            "/auth/register",
            json={
                "username": "kolejny_dev",
                "email": "nowy@officepulse.local",
                "full_name": "Kolejny Pracownik",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert duplikat_emaila.status_code == 409

        duplikat_emaila_duze_litery = await client.post(
            "/auth/register",
            json={
                "username": "jeszcze_inny",
                "email": "  NOWY@OfficePulse.LOCAL  ",
                "full_name": "Kolejny Pracownik",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert duplikat_emaila_duze_litery.status_code == 409

        duplikat_emaila_startowego = await client.post(
            "/auth/register",
            json={
                "username": "nowe_konto_test",
                "email": "anna.nowak@officepulse.local",
                "full_name": "Anna Testowa",
                "role": "employee",
                "department": "Engineering",
                "password": "haslo123",
            },
        )
        assert duplikat_emaila_startowego.status_code == 409

        # 4. logowanie na konta startowe i weryfikacja uprawnien (pracownik vs hr vs admin)
        emp_login = await client.post("/auth/login", json={"username": "pracownik", "password": "demo123"})
        assert emp_login.status_code == 200
        emp_headers = {"Authorization": "Bearer " + emp_login.json()["access_token"]}

        hr_login = await client.post("/auth/login", json={"username": "hr", "password": "hr123"})
        assert hr_login.status_code == 200
        assert hr_login.json()["user"]["role"] == "hr"
        hr_headers = {"Authorization": "Bearer " + hr_login.json()["access_token"]}

        adm_login = await client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert adm_login.status_code == 200
        assert adm_login.json()["user"]["role"] == "admin"
        adm_headers = {"Authorization": "Bearer " + adm_login.json()["access_token"]}

        # pracownik nie ma dostepu ani do uzytkownikow, ani do logow
        assert (await client.get("/users", headers=emp_headers)).status_code == 403
        assert (await client.get("/logs", headers=emp_headers)).status_code == 403

        # rola HR moze przegladac logi, ale NIE ma dostepu do zakladki i manipulacji uzytkownikami
        assert (await client.get("/logs", headers=hr_headers)).status_code == 200
        assert (await client.get("/users", headers=hr_headers)).status_code == 403
        assert (
            await client.post(
                "/users",
                headers=hr_headers,
                json={
                    "username": "proba_hr",
                    "email": "proba.hr@officepulse.local",
                    "full_name": "Proba HR",
                    "role": "employee",
                    "department": "HR",
                    "password": "haslo123",
                },
            )
        ).status_code == 403

        # tylko administrator ma dostep do listy uzytkownikow
        assert (await client.get("/users", headers=adm_headers)).status_code == 200

        # 5. test operacji CRUD na dokumentach oraz wyszukiwania w czacie
        nowy_dok = await client.post(
            "/documents/text",
            headers=adm_headers,
            json={
                "title": "Procedura VPN WireGuard",
                "author": "Admin IT",
                "content": "Aby skonfigurować firmowy VPN WireGuard, pobierz profil z portalu SSO i zaimportuj klucz.",
            },
        )
        assert nowy_dok.status_code == 201
        doc_id = nowy_dok.json()["document"]["id"]

        szczegoly = await client.get(f"/documents/{doc_id}", headers=emp_headers)
        assert szczegoly.status_code == 200
        assert "WireGuard" in szczegoly.json()["raw_content"]

        edycja_dok = await client.put(
            f"/documents/{doc_id}",
            headers=adm_headers,
            json={
                "title": "Procedura VPN WireGuard v2",
                "author": "Krystian Admin",
                "content": "Zaktualizowana procedura VPN WireGuard v2 dla systemów Windows, macOS oraz Ubuntu 24.04.",
            },
        )
        assert edycja_dok.status_code == 200

        sugestie = await client.get("/chat/suggestions?limit=4", headers=emp_headers)
        assert sugestie.status_code == 200
        assert len(sugestie.json()) >= 1

        czat_resp = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Procedura VPN WireGuard v2 Ubuntu", "session_id": "crud-sess"},
        )
        assert czat_resp.status_code == 200
        assert czat_resp.json()["missing_knowledge"] is False

        assert (await client.delete(f"/documents/{doc_id}", headers=adm_headers)).status_code == 200

        # 5b. test wgrania pliku z wlasnym tytulem "Hello World" i zapytania o niego w czacie
        plik_testowy = (
            "Instrukcja tworzenia kopii zapasowych bazy PostgreSQL codziennie o 02:00 UTC."
        ).encode("utf-8")
        wgrany_plik = await client.post(
            "/documents",
            headers=adm_headers,
            files={"file": ("procedura-backup.md", plik_testowy, "text/markdown")},
            data={"title": "Hello World", "author": "Admin IT"},
        )
        assert wgrany_plik.status_code == 201
        hello_id = wgrany_plik.json()["document"]["id"]

        czat_hello = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Jakie informacje zawiera dokument „Hello World”?", "session_id": "hello-sess"},
        )
        assert czat_hello.status_code == 200
        assert czat_hello.json()["missing_knowledge"] is False
        assert czat_hello.json()["sources"][0]["document_title"] == "Hello World"

        # sprawdzenie zapytan o ogolna liste dokumentow i zgloszen w systemie
        czat_spis_dok = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Jakie dokumenty są w bazie wiedzy?", "session_id": "hello-sess"},
        )
        assert czat_spis_dok.status_code == 200
        assert czat_spis_dok.json()["missing_knowledge"] is False

        czat_zgloszenia = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Jakie są aktualne zgłoszenia?", "session_id": "hello-sess"},
        )
        assert czat_zgloszenia.status_code == 200
        assert czat_zgloszenia.json()["missing_knowledge"] is False

        # pytanie spoza zakresu bazy wiedzy nadal powinno proponowac utworzenie zgloszenia
        czat_brak = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Jak skonfigurować drukarkę 3D na Marsie?", "session_id": "hello-sess"},
        )
        assert czat_brak.status_code == 200
        assert czat_brak.json()["missing_knowledge"] is True

        assert (await client.delete(f"/documents/{hello_id}", headers=adm_headers)).status_code == 200

        # 6. test operacji CRUD na zgloszeniach i uzytkownikach
        nowy_ticket = await client.post(
            "/tickets",
            headers=emp_headers,
            json={
                "title": "Prośba o dostęp do klastra staging",
                "description": "Potrzebuję roli reader na przestrzeni nazw staging.",
                "target_team": "Zespół DevOps / Platform",
                "priority": "high",
            },
        )
        assert nowy_ticket.status_code == 201
        t_id = nowy_ticket.json()["id"]

        zmiana_statusu = await client.put(
            f"/tickets/{t_id}",
            headers=adm_headers,
            json={"title": "Dostęp do klastra staging", "status": "resolved"},
        )
        assert zmiana_statusu.status_code == 200
        assert zmiana_statusu.json()["status"] == "resolved"
        assert (await client.delete(f"/tickets/{t_id}", headers=emp_headers)).status_code == 200

        nowy_user = await client.post(
            "/users",
            headers=adm_headers,
            json={
                "username": "devops_marek",
                "email": "marek@officepulse.local",
                "full_name": "Marek Kowalczyk",
                "role": "admin",
                "department": "DevOps",
                "password": "marek123",
            },
        )
        assert nowy_user.status_code == 201
        u_id = nowy_user.json()["id"]

        # proba dodania przez admina uzytkownika z zajetym juz adresem email
        duplikat_admin_create = await client.post(
            "/users",
            headers=adm_headers,
            json={
                "username": "devops_tomek",
                "email": "MAREK@officepulse.local",
                "full_name": "Tomasz Nowak",
                "role": "employee",
                "department": "DevOps",
                "password": "tomek123",
            },
        )
        assert duplikat_admin_create.status_code == 409

        # proba zmiany emaila przy edycji na cudzy zajety adres email
        duplikat_admin_edit = await client.put(
            f"/users/{u_id}",
            headers=adm_headers,
            json={
                "email": "krystian@officepulse.local",
                "full_name": "Marek Kowalczyk",
                "role": "admin",
                "department": "DevOps",
            },
        )
        assert duplikat_admin_edit.status_code == 409

        # edycja uzytkownika z pozostawieniem jego wlasnego adresu email powinna sie udac
        poprawna_edycja_usera = await client.put(
            f"/users/{u_id}",
            headers=adm_headers,
            json={
                "email": "marek@officepulse.local",
                "full_name": "Marek Kowalczyk",
                "role": "admin",
                "department": "IT / DevOps",
            },
        )
        assert poprawna_edycja_usera.status_code == 200
        assert (await client.delete(f"/users/{u_id}", headers=adm_headers)).status_code == 200


def test_full_auth_rbac_and_crud():
    asyncio.run(uruchom_testy_api())
