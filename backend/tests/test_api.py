import asyncio
import os

os.environ["DATABASE_URL"] = "memory://"
os.environ["OLLAMA_BASE_URL"] = "disabled"

import httpx  # noqa: E402
from app.main import app, seed_initial_documents  # noqa: E402


async def _run_all_checks():
    await seed_initial_documents()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health & unauthenticated protection
        resp = await client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

        unauth_docs = await client.get("/documents")
        assert unauth_docs.status_code == 401

        # 2. Registration (both employee and admin Content Manager) & Login
        reg_resp = await client.post(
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
        assert reg_resp.status_code == 201
        assert reg_resp.json()["user"]["role"] == "employee"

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
        mgr_headers = {"Authorization": f"Bearer {reg_mgr.json()['access_token']}"}
        assert (await client.get("/users", headers=mgr_headers)).status_code == 200

        emp_login = await client.post("/auth/login", json={"username": "pracownik", "password": "demo123"})
        assert emp_login.status_code == 200
        emp_headers = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}

        me_resp = await client.get("/auth/me", headers=emp_headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["username"] == "pracownik"

        adm_login = await client.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert adm_login.status_code == 200
        adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

        # RBAC check: employee gets 403 on admin routes
        assert (await client.get("/users", headers=emp_headers)).status_code == 403
        assert (await client.get("/logs", headers=emp_headers)).status_code == 403

        # 3. Documents CRUD (Create, Read list, Read detail, Update + re-index, Delete)
        create_doc = await client.post(
            "/documents/text",
            headers=adm_headers,
            json={
                "title": "Procedura VPN WireGuard",
                "author": "Admin IT",
                "content": "Aby skonfigurować firmowy VPN WireGuard, pobierz profil z portalu SSO i zaimportuj klucz.",
            },
        )
        assert create_doc.status_code == 201
        doc_id = create_doc.json()["document"]["id"]

        detail_doc = await client.get(f"/documents/{doc_id}", headers=emp_headers)
        assert detail_doc.status_code == 200
        assert "WireGuard" in detail_doc.json()["raw_content"]
        assert len(detail_doc.json()["chunks"]) >= 1

        update_doc = await client.put(
            f"/documents/{doc_id}",
            headers=adm_headers,
            json={
                "title": "Procedura VPN WireGuard v2",
                "author": "Krystian Admin",
                "content": "Zaktualizowana procedura VPN WireGuard v2 dla systemów Windows, macOS oraz Ubuntu 24.04.",
            },
        )
        assert update_doc.status_code == 200
        assert update_doc.json()["title"] == "Procedura VPN WireGuard v2"

        # Verify dynamic random chat suggestions from documents & tickets
        sugg_resp = await client.get("/chat/suggestions?limit=4", headers=emp_headers)
        assert sugg_resp.status_code == 200
        suggestions = sugg_resp.json()
        assert isinstance(suggestions, list)
        assert 1 <= len(suggestions) <= 4

        # Verify RAG chat finds updated document
        chat_resp = await client.post(
            "/chat",
            headers=emp_headers,
            json={"query": "Procedura VPN WireGuard v2 Ubuntu", "session_id": "crud-sess"},
        )
        assert chat_resp.status_code == 200
        assert chat_resp.json()["missing_knowledge"] is False

        del_doc = await client.delete(f"/documents/{doc_id}", headers=adm_headers)
        assert del_doc.status_code == 200
        assert (await client.get(f"/documents/{doc_id}", headers=emp_headers)).status_code == 404

        # 4. Tickets CRUD (Create, Read, Update, Delete)
        create_t = await client.post(
            "/tickets",
            headers=emp_headers,
            json={
                "title": "Prośba o dostęp do klastra staging",
                "description": "Potrzebuję roli reader na przestrzeni nazw staging.",
                "target_team": "Zespół DevOps / Platform",
                "priority": "high",
            },
        )
        assert create_t.status_code == 201
        t_id = create_t.json()["id"]

        get_t = await client.get(f"/tickets/{t_id}", headers=emp_headers)
        assert get_t.status_code == 200
        assert get_t.json()["priority"] == "high"

        upd_t = await client.put(
            f"/tickets/{t_id}",
            headers=adm_headers,
            json={"title": "Dostęp do klastra staging (pilne)", "status": "resolved"},
        )
        assert upd_t.status_code == 200
        assert upd_t.json()["status"] == "resolved"

        del_t = await client.delete(f"/tickets/{t_id}", headers=emp_headers)
        assert del_t.status_code == 200
        assert (await client.get(f"/tickets/{t_id}", headers=emp_headers)).status_code == 404

        # 5. Users CRUD (Create, Read, Update, Delete)
        create_u = await client.post(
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
        assert create_u.status_code == 201
        u_id = create_u.json()["id"]

        upd_u = await client.put(
            f"/users/{u_id}",
            headers=adm_headers,
            json={"department": "Platform Engineering", "role": "employee"},
        )
        assert upd_u.status_code == 200
        assert upd_u.json()["role"] == "employee"

        del_u = await client.delete(f"/users/{u_id}", headers=adm_headers)
        assert del_u.status_code == 200
        assert (await client.get(f"/users/{u_id}", headers=adm_headers)).status_code == 404

        # 6. Audit Logs CRUD
        logs = (await client.get("/logs", headers=adm_headers)).json()
        assert len(logs) >= 1
        first_log_id = logs[0]["id"]
        assert (await client.delete(f"/logs/{first_log_id}", headers=adm_headers)).status_code == 200


def test_full_auth_rbac_and_crud():
    asyncio.run(_run_all_checks())
