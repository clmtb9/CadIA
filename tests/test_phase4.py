from datetime import datetime, timedelta, timezone
import threading
import time
import uuid

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect as sa_inspect, create_engine

import cadia_api.main as api
from cadia_api.auth import scrub_identifying_data
from cadia_api.storage import AuditLog, Conversation, SessionLocal, UserSession
from cadia_link import CadIALink, compute_backoff_seconds
from cadia_link.local_store import LinkLocalStore
from cadia_link.transport import FilePluginTransport
from fake_cadwork.adapter import FakeCadwork


client = TestClient(api.app)


def _unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@cadia-test.eu"


def _unique_beam(offset_x: float) -> dict[str, object]:
    return {
        "width": 200.0,
        "height": 400.0,
        "p1": {"x": offset_x, "y": 0.0, "z": 0.0},
        "p2": {"x": offset_x + 8000.0, "y": 0.0, "z": 0.0},
        "p3": {"x": offset_x, "y": 200.0, "z": 0.0},
        "material": "GL24h",
    }


def test_alembic_migration_0005_upgrade_and_downgrade(tmp_path, monkeypatch):
    db_path = tmp_path / "alembic_phase4.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    monkeypatch.setenv("CADIA_DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")

    eng = create_engine(db_url)
    tables = set(sa_inspect(eng).get_table_names())
    assert {"users", "user_sessions", "link_devices", "audit_logs"}.issubset(tables)

    command.downgrade(cfg, "20261214_0004")
    tables_after = set(sa_inspect(eng).get_table_names())
    assert "users" not in tables_after
    assert "link_devices" not in tables_after
    eng.dispose()


def test_accounts_sessions_revocation_strict_mode_and_isolation(monkeypatch):
    email_a = _unique_email("alice")
    email_b = _unique_email("bob")

    short_pwd = client.post(
        "/api/auth/register",
        json={"email": email_a, "password": "123", "display_name": "Alice"},
    )
    assert short_pwd.status_code == 422

    reg_a = client.post(
        "/api/auth/register",
        headers={"X-Correlation-ID": "corr-register-alice"},
        json={
            "email": email_a,
            "password": "MotDePasseSolide!2026",
            "display_name": "Alice Projeteuse",
            "accept_terms": True,
        },
    )
    assert reg_a.status_code == 200
    assert reg_a.headers["X-Correlation-ID"] == "corr-register-alice"
    token_a = reg_a.json()["access_token"]
    user_a = reg_a.json()["user"]
    assert user_a["authenticated_account"] is True
    assert user_a["terms_accepted"] is True
    assert user_a["privacy_no_pii_mode"] is True

    dup = client.post(
        "/api/auth/register",
        json={"email": email_a, "password": "MotDePasseSolide!2026"},
    )
    assert dup.status_code == 409
    assert dup.json()["detail"]["error_code"] == "E_ACCOUNT_EXISTS"

    bad_login = client.post(
        "/api/auth/login",
        json={"email": email_a, "password": "MauvaisPassword123"},
    )
    assert bad_login.status_code == 401

    reg_b = client.post(
        "/api/auth/register",
        json={
            "email": email_b,
            "password": "AutreMotDePasse!2026",
            "display_name": "Bob Charpentier",
        },
    )
    assert reg_b.status_code == 200
    token_b = reg_b.json()["access_token"]

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Mode strict cloud (CADIA_AUTH_REQUIRED=true) refuse l'accès anonyme et les jetons de démo
    monkeypatch.setenv("CADIA_AUTH_REQUIRED", "true")
    anon = client.get("/api/projects")
    assert anon.status_code == 401
    assert anon.json()["detail"]["error_code"] == "E_AUTH_REQUIRED"
    demo_tok = client.get("/api/projects", headers={"Authorization": "Bearer token-user-1"})
    assert demo_tok.status_code == 401

    # Isolation stricte des projets entre Alice et Bob
    proj_a = client.post(
        "/api/projects",
        headers=headers_a,
        json={"name": "Chantier Alice", "units": "mm"},
    )
    assert proj_a.status_code == 200
    proj_a_id = proj_a.json()["id"]

    list_b = client.get("/api/projects", headers=headers_b)
    assert list_b.status_code == 200
    assert all(p["id"] != proj_a_id for p in list_b.json())

    steal_plan = client.post(
        "/api/plans",
        headers=headers_b,
        json={"project_id": proj_a_id, "beam": _unique_beam(410000.0)},
    )
    assert steal_plan.status_code == 404

    # Déconnexion révoque immédiatement le jeton de session d'Alice
    logout = client.post("/api/auth/logout", headers=headers_a)
    assert logout.status_code == 200
    revoked_call = client.get("/api/auth/me", headers=headers_a)
    assert revoked_call.status_code == 401
    assert revoked_call.json()["detail"]["error_code"] == "E_AUTH_REVOKED"

    # Reconnexion + vérification expiration de session
    relogin = client.post(
        "/api/auth/login",
        json={"email": email_a, "password": "MotDePasseSolide!2026"},
    )
    assert relogin.status_code == 200
    token_a2 = relogin.json()["access_token"]
    db = SessionLocal()
    sess = (
        db.query(UserSession)
        .filter(UserSession.user_id == user_a["user_id"], UserSession.revoked_at.is_(None))
        .first()
    )
    assert sess is not None
    sess.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db.commit()
    db.close()

    expired_call = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token_a2}"})
    assert expired_call.status_code == 401
    assert expired_call.json()["detail"]["error_code"] == "E_AUTH_EXPIRED"


def test_per_user_quotas_and_no_pii_scrubbing(monkeypatch):
    from cadia_core.core import CadIACore
    from cadia_core.provider import DeterministicProvider

    captured_prompts: list[str] = []

    class SpyProvider(DeterministicProvider):
        def propose(self, message, context):
            captured_prompts.append(message)
            return super().propose(message, context)

    monkeypatch.setattr(api, "cadia_core", CadIACore(provider=SpyProvider(), engine=api.engine))

    raw = (
        "Client: M. Jean Dupont, Adresse: 14 rue des Chênes 74000 Annecy, "
        "contact jean.dupont@client.fr, fichier C:\\Clients\\Dupont\\Maison.3d — "
        "Crée une poutre de 8 mètres, section 200 × 400"
    )
    cleaned = scrub_identifying_data(raw)
    assert "jean.dupont@client.fr" not in cleaned
    assert "C:\\Clients\\Dupont\\Maison.3d" not in cleaned
    assert "Jean Dupont" not in cleaned
    assert "8 mètres" in cleaned
    assert "200 × 400" in cleaned

    reg = client.post(
        "/api/auth/register",
        json={"email": _unique_email("quota"), "password": "QuotaPassword!2026"},
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    prefs = client.put(
        "/api/auth/preferences",
        headers=headers,
        json={"monthly_request_limit": 1, "privacy_no_pii_mode": True, "accept_terms": True},
    )
    assert prefs.status_code == 200
    assert prefs.json()["quotas"]["monthly_request_limit"] == 1

    first = client.post("/api/chat", headers=headers, json={"message": raw})
    assert first.status_code == 200
    assert first.json()["proposed_plan"]["width"] == 200.0
    assert captured_prompts and "jean.dupont@client.fr" not in captured_prompts[-1]

    second = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "Crée une poutre de 6 mètres, section 160 × 320"},
    )
    assert second.status_code == 429
    assert second.json()["detail"]["error_code"] == "E_QUOTA_EXCEEDED"


def test_multi_device_pairing_rotation_revocation_clock_skew_and_offline_queue(tmp_path):
    assert compute_backoff_seconds(0) == 1.0
    assert compute_backoff_seconds(3) == 8.0
    assert compute_backoff_seconds(12, maximum=60.0) == 60.0

    user1 = client.post(
        "/api/auth/register",
        json={"email": _unique_email("dev1"), "password": "DevicePassword!2026"},
    ).json()
    user2 = client.post(
        "/api/auth/register",
        json={"email": _unique_email("dev2"), "password": "DevicePassword!2026"},
    ).json()
    h1 = {"Authorization": f"Bearer {user1['access_token']}"}
    h2 = {"Authorization": f"Bearer {user2['access_token']}"}

    pair1 = client.post(
        "/api/link/pair",
        headers=h1,
        json={"device_id": "pc-atelier-1", "label": "Atelier Poste 1"},
    )
    assert pair1.status_code == 200
    dev_rec_id = pair1.json()["device_record_id"]
    tok1 = pair1.json()["link_token"]

    pair2 = client.post(
        "/api/link/pair",
        headers=h1,
        json={"device_id": "pc-bureau-2", "label": "Bureau Études 2"},
    )
    assert pair2.status_code == 200

    # User 2 ne voit aucun appareil de User 1 et ne peut pas révoquer celui de User 1
    assert client.get("/api/link/devices", headers=h2).json()["devices"] == []
    assert client.post(f"/api/link/devices/{dev_rec_id}/revoke", headers=h2).status_code == 404

    listed = client.get("/api/link/devices", headers=h1).json()["devices"]
    assert len(listed) == 2

    # Heartbeat et détection de dérive d'horloge > 60 s
    lagging_clock = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    hb = client.post(
        "/api/link/heartbeat",
        headers={"X-CadIA-Link-Token": tok1},
        json={"client_time": lagging_clock, "device_id": "pc-atelier-1"},
    )
    assert hb.status_code == 200
    assert hb.json()["clock_skew_warning"] is True
    assert hb.json()["clock_skew_seconds"] >= 240.0

    # Rotation du jeton d'appareil : l'ancien jeton est invalidé immédiatement
    rotated = client.post(f"/api/link/devices/{dev_rec_id}/rotate", headers=h1)
    assert rotated.status_code == 200
    new_tok1 = rotated.json()["link_token"]
    assert new_tok1 != tok1

    old_hb = client.post("/api/link/heartbeat", headers={"X-CadIA-Link-Token": tok1})
    assert old_hb.status_code == 401
    new_hb = client.post("/api/link/heartbeat", headers={"X-CadIA-Link-Token": new_tok1})
    assert new_hb.status_code == 200

    # Isolation transport + long-polling HTTPS + file locale SQLite LinkLocalStore
    store = LinkLocalStore(tmp_path / "link_local.db")
    store.save_identity("pc-atelier-1", new_tok1, "http://testserver")
    store.log_event("INFO", "boot", {"link_token": new_tok1, "note": "demarrage"})
    journal = store.recent_journal()
    assert journal[0]["detail"] == {"note": "demarrage"}

    link_agent = CadIALink(api_base_url="http://testserver", local_store=store)
    assert link_agent.paired is True
    assert link_agent.device_id == "pc-atelier-1"

    # Route CadIALink._request vers FastAPI TestClient et simule une panne réseau sur /result
    drop_result_network = {"active": True}

    def routed_request(
        method,
        path,
        payload=None,
        authenticated=False,
        include_user_auth=False,
        correlation_id=None,
        timeout=5.0,
    ):
        if drop_result_network["active"] and path == "/api/link/transport/result":
            return {"status": "offline", "error_code": "E_LINK_OFFLINE", "message": "Coupure réseau"}
        req_headers = {}
        if authenticated and link_agent.link_token:
            req_headers["X-CadIA-Link-Token"] = link_agent.link_token
        resp = client.request(method, path, json=payload, headers=req_headers)
        if resp.status_code >= 400:
            detail = resp.json().get("detail", {})
            return {
                "status": "error",
                "error_code": detail.get("error_code", "E_LINK_HTTP_ERROR"),
                "message": detail.get("message", "Erreur"),
            }
        return resp.json()

    link_agent._request = routed_request  # type: ignore[method-assign]

    # Enfile un job côté utilisateur 1 après un court délai pendant un long-poll HTTPS
    def delayed_enqueue():
        time.sleep(0.08)
        client.post(
            "/api/link/transport/enqueue",
            headers=h1,
            json={
                "operation_id": "op-p4-1",
                "idempotency_key": f"p4-key-{uuid.uuid4()}",
                "command": {"protocol_version": "3.0.0", "action": "read_snapshot"},
                "target_device_id": "pc-atelier-1",
            },
        )

    transport_dir = tmp_path / "bridge_p4"
    transport = FilePluginTransport(transport_dir)
    fake_adapter = FakeCadwork()
    plugin_mod = api._plugin_runtime

    stop_plugin = threading.Event()

    def plugin_worker():
        while not stop_plugin.is_set():
            transport.process_pending_with_plugin(
                plugin_mod.process_command,
                adapter=fake_adapter,
            )
            time.sleep(0.02)

    t_enq = threading.Thread(target=delayed_enqueue, daemon=True)
    t_plg = threading.Thread(target=plugin_worker, daemon=True)
    t_enq.start()
    t_plg.start()
    try:
        relayed = link_agent.relay_once(transport, timeout_seconds=2.0, wait_ms=400)
        assert relayed["plugin_status"] == "ok"
        # Le réseau vers /result était coupé : le résultat est en attente dans SQLite
        assert len(store.list_pending_results()) == 1

        # Rétablissement réseau -> flush acquitte le résultat et vide SQLite
        drop_result_network["active"] = False
        flushed = link_agent.flush_pending_results()
        assert flushed == {"flushed": 1, "remaining": 0}
    finally:
        stop_plugin.set()
        t_enq.join(timeout=1.0)
        t_plg.join(timeout=1.0)

    # Révocation de l'appareil -> accès immédiatement refusé avec E_LINK_REVOKED
    rev = client.post(f"/api/link/devices/{dev_rec_id}/revoke", headers=h1)
    assert rev.status_code == 200
    after_rev = client.post("/api/link/heartbeat", headers={"X-CadIA-Link-Token": new_tok1})
    assert after_rev.status_code == 401
    assert after_rev.json()["detail"]["error_code"] == "E_LINK_REVOKED"


def test_versioned_backup_export_import_rgpd_deletion_retention_and_diagnostics(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "SECRET_GEMINI_KEY_NEVER_EXPORT_999")
    monkeypatch.setenv("CADIA_LOCAL_APPROVAL_SECRET", "SECRET_HMAC_KEY_NEVER_EXPORT_888")

    reg = client.post(
        "/api/auth/register",
        json={"email": _unique_email("backup"), "password": "BackupPassword!2026"},
    ).json()
    token = reg["access_token"]
    user_id = reg["user"]["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    proj = client.post("/api/projects", headers=headers, json={"name": "Halle Bois UE"}).json()
    conv = client.post(
        f"/api/projects/{proj['id']}/conversations",
        headers=headers,
        json={"title": "Étude Poutre"},
    ).json()
    client.post(
        f"/api/projects/{proj['id']}/conversations/{conv['id']}/messages",
        headers=headers,
        json={"role": "user", "content": "Poutre 8m"},
    )
    plan = client.post(
        "/api/plans",
        headers=headers,
        json={"project_id": proj["id"], "beam": _unique_beam(520000.0)},
    ).json()
    client.post(
        f"/api/plans/{plan['id']}/approve",
        headers=headers,
        json={"approved_by": "Clément"},
    )

    exported = client.get(f"/api/projects/{proj['id']}/export", headers=headers)
    assert exported.status_code == 200
    backup = exported.json()
    assert backup["schema_version"] == "4.0.0"
    assert len(backup["plans"]) == 1
    assert len(backup["conversations"]) == 1

    # Altération de la sauvegarde détectée avant toute écriture en base (R23)
    tampered = dict(backup)
    tampered["project"] = {**backup["project"], "name": "Nom trafiqué"}
    corrupt_res = client.post("/api/projects/import", headers=headers, json=tampered)
    assert corrupt_res.status_code == 422
    assert corrupt_res.json()["detail"]["error_code"] == "E_BACKUP_CORRUPTED"

    # Suppression contrôlée : refusée sans confirm_delete=true
    unconfirmed_del = client.delete(f"/api/projects/{proj['id']}", headers=headers)
    assert unconfirmed_del.status_code == 409
    assert unconfirmed_del.json()["detail"]["error_code"] == "E_CONFIRMATION_REQUIRED"

    confirmed_del = client.delete(
        f"/api/projects/{proj['id']}",
        params={"confirm_delete": "true"},
        headers=headers,
    )
    assert confirmed_del.status_code == 200
    assert client.get(f"/api/projects/{proj['id']}/export", headers=headers).status_code == 404

    # Restauration propre depuis l'export JSON versionné
    restored = client.post("/api/projects/import", headers=headers, json=backup)
    assert restored.status_code == 200
    assert restored.json()["restored_plans"] == 1
    restored_proj_id = restored.json()["project"]["id"]
    re_export = client.get(f"/api/projects/{restored_proj_id}/export", headers=headers).json()
    # Un plan approuvé dans une sauvegarde redevient 'validated' (jamais pré-approuvé sans signature)
    assert re_export["plans"][0]["status"] == "validated"

    # Rapport de diagnostic expurgé : aucun secret serveur ni jeton dans la sortie
    diag = client.get("/api/diagnostics/export", headers=headers)
    assert diag.status_code == 200
    diag_raw = diag.text
    assert "SECRET_GEMINI_KEY_NEVER_EXPORT_999" not in diag_raw
    assert "SECRET_HMAC_KEY_NEVER_EXPORT_888" not in diag_raw
    assert token not in diag_raw
    assert "BackupPassword!2026" not in diag_raw
    actions = [entry["action"] for entry in diag.json()["recent_audit_logs"]]
    assert "plan.approved" in actions
    assert "project.exported" in actions
    assert "project.imported" in actions

    # Politique de conservation RGPD (purge des conversations/journaux anciens)
    db = SessionLocal()
    old_date = datetime.now(timezone.utc) - timedelta(days=400)
    db.query(Conversation).filter(Conversation.user_id == user_id).update({"created_at": old_date})
    db.query(AuditLog).filter(
        AuditLog.user_id == user_id,
        AuditLog.action == "auth.register",
    ).update({"created_at": old_date})
    db.commit()
    db.close()

    purged = client.post("/api/retention/purge", params={"retention_days": 365}, headers=headers)
    assert purged.status_code == 200
    assert purged.json()["purged_conversations"] >= 1
    assert purged.json()["purged_audits"] >= 1

    # Droit à l'effacement complet du compte (RGPD)
    assert client.delete("/api/auth/account", headers=headers).status_code == 409
    erased = client.delete(
        "/api/auth/account",
        params={"confirm_delete": "true"},
        headers=headers,
    )
    assert erased.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
