import os
import uuid

from fastapi.testclient import TestClient
from api.app import app

TOKEN = "t" * 64
os.environ["CHRONO_API_TOKEN"] = TOKEN
client = TestClient(app, headers={"Authorization": f"Bearer {TOKEN}"})


def unique(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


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
    imsi = "001010000000001"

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
