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

        # 4. logowanie na konta startowe i weryfikacja uprawnien
        emp_login = await client.post("/auth/login", json={"username": "pracownik", "password": "demo123"})
        assert emp_login.status_code == 200
        emp_headers = {"Authorization": "Bearer " + emp_login.json()["access_token"]}

        adm_login = await client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert adm_login.status_code == 200
        adm_headers = {"Authorization": "Bearer " + adm_login.json()["access_token"]}

        assert (await client.get("/users", headers=emp_headers)).status_code == 403
        assert (await client.get("/logs", headers=emp_headers)).status_code == 403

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
        assert (await client.delete(f"/users/{u_id}", headers=adm_headers)).status_code == 200


def test_full_auth_rbac_and_crud():
    asyncio.run(uruchom_testy_api())
