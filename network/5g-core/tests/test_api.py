import os
import sys
import tempfile
import uuid

from fastapi.testclient import TestClient
os.environ["CHRONO_5G_DB"] = os.path.join(tempfile.mkdtemp(), "test.sqlite3")
os.environ.pop("CHRONO_OPEN5GS_ENABLED", None)
os.environ.pop("CHRONO_LEDGER_ENABLED", None)

from api.app import app

TOKEN = "t" * 64
os.environ["CHRONO_API_TOKEN"] = TOKEN
client = TestClient(app, headers={"Authorization": f"Bearer {TOKEN}"})


def unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def nuevo_imsi():
    return "99970" + str(uuid.uuid4().int)[:10]


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "online"


def test_register_node():
    node_id = unique("CR5G")
    response = client.post(
        "/api/nodes",
        json={
            "node_id": node_id,
            "name": "Chrono 5G Core Node",
            "node_type": "core",
        },
    )
    assert response.status_code == 200
    assert response.json()["node_id"] == node_id

    listed = client.get("/api/nodes").json()["nodes"]
    assert any(item["node_id"] == node_id for item in listed)


def test_duplicate_node_rejected():
    node_id = unique("CR5G")
    payload = {"node_id": node_id, "name": "Test Node"}

    assert client.post("/api/nodes", json=payload).status_code == 200
    assert client.post("/api/nodes", json=payload).status_code == 409


def test_create_network():
    network_id = unique("CHRONO")
    response = client.post(
        "/api/networks",
        json={
            "network_id": network_id,
            "name": "Chrono Private 5G",
        },
    )
    assert response.status_code == 200
    assert response.json()["network_id"] == network_id


def test_register_subscriber_masks_imsi():
    subscriber_id = unique("SUB")
    imsi = "001010000000001"  # base temporal

    response = client.post(
        "/api/subscribers",
        json={"subscriber_id": subscriber_id, "imsi": imsi},
    )

    assert response.status_code == 200
    assert response.json()["imsi_masked"] == "***********0001"
    assert "imsi" not in response.json()

    listed = client.get("/api/subscribers").json()["subscribers"]
    saved = next(x for x in listed if x["subscriber_id"] == subscriber_id)
    assert imsi not in str(saved)


def test_telemetry_persists():
    node_id = unique("NODE")
    response = client.post(
        "/api/telemetry",
        json={
            "node_id": node_id,
            "metric": "cpu_usage",
            "value": 42.5,
            "unit": "%",
        },
    )
    assert response.status_code == 200

    listed = client.get("/api/telemetry").json()["telemetry"]
    assert any(x["node_id"] == node_id for x in listed)


def test_invalid_imsi_rejected():
    response = client.post(
        "/api/subscribers",
        json={"subscriber_id": unique("SUB"), "imsi": "NOT-AN-IMSI"},
    )
    assert response.status_code == 422


def test_api_rejects_missing_token():
    anonymous = TestClient(app)
    assert anonymous.get("/api/subscribers").status_code == 401
    assert anonymous.get("/api/health").status_code == 200


def fake_open5gs(tmp_path, monkeypatch, codigo):
    script = tmp_path / "dbctl.py"
    script.write_text(f"import sys; sys.exit({codigo})")
    monkeypatch.setenv("CHRONO_OPEN5GS_ENABLED", "1")
    monkeypatch.setenv("CHRONO_DBCTL", f"{sys.executable} {script}")


def alta(sub, imsi, **extra):
    return client.post("/api/subscribers", json={"subscriber_id": sub, "imsi": imsi, **extra})


CLAVES = {"k": "a" * 32, "opc": "b" * 32}


def test_alta_baja_e_imsi_unico(tmp_path, monkeypatch):
    fake_open5gs(tmp_path, monkeypatch, 0)
    sub, imsi = unique("SUB"), nuevo_imsi()
    r = alta(sub, imsi, **CLAVES)
    assert r.status_code == 200 and r.json()["provisioning"] == "activo"
    assert "a" * 32 not in r.text
    assert alta(unique("SUB"), imsi, **CLAVES).status_code == 409
    url = f"/api/subscribers/{sub}/baja"
    assert client.post(url, json={"imsi": nuevo_imsi()}).status_code == 403
    assert client.post(url, json={"imsi": imsi}).status_code == 200
    assert alta(sub, imsi, **CLAVES).status_code == 200


def test_fallo_open5gs_no_registra(tmp_path, monkeypatch):
    fake_open5gs(tmp_path, monkeypatch, 1)
    sub = unique("SUB")
    assert alta(sub, nuevo_imsi(), **CLAVES).status_code == 502
    assert sub not in client.get("/api/subscribers").text


def test_error_no_devuelve_clave():
    r = alta(unique("SUB"), nuevo_imsi(), k="SECRETO", opc="b" * 32)
    assert r.status_code == 422 and "SECRETO" not in r.text
