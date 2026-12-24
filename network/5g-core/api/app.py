from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import re
import sqlite3
import subprocess

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict

from security.auth import check_access


ROOT = Path(__file__).resolve().parents[3]
DB_PATH = Path(os.getenv(
    "CHRONO_5G_DB",
    str(ROOT / "var" / "chrono-5g" / "core.sqlite3")
))
LEDGER_PATH = ROOT / "bin" / "chrono-ledger"
LEDGER_ONCE_PATH = ROOT / "bin" / "chrono-ledger-append-once"

app = FastAPI(
    title="Chrono 5G Core",
    description="Chrono Shield 5G Core Control API",
    version="0.2.0",
)


@app.middleware("http")
async def require_token(request: Request, call_next):
    status = check_access(
        request.url.path,
        request.headers.get("authorization", ""),
        os.getenv("CHRONO_API_TOKEN", ""),
    )
    if status != 200:
        detail = "Unauthorized" if status == 401 else "API token not configured"
        return JSONResponse({"detail": detail}, status_code=status)
    return await call_next(request)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA busy_timeout=10000")
    return con


def initialize():
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""
            CREATE TABLE IF NOT EXISTS records (
                collection TEXT NOT NULL,
                record_id TEXT NOT NULL,
                payload TEXT NOT NULL,
                sensitive_hash TEXT,
                created_at TEXT NOT NULL,
                PRIMARY KEY (collection, record_id)
            )
        """)
        con.execute("""
            CREATE TABLE IF NOT EXISTS audit_outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'PENDING',
                created_at TEXT NOT NULL,
                delivered_at TEXT
            )
        """)
        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_records_collection
            ON records(collection)
        """)
        con.execute("""
            CREATE INDEX IF NOT EXISTS idx_outbox_status
            ON audit_outbox(status, id)
        """)


initialize()


def queue_audit(con, event_type: str, details: dict[str, Any]):
    safe_details = json.dumps(
        details, separators=(",", ":"), ensure_ascii=True
    )
    con.execute(
        """INSERT INTO audit_outbox
           (event_type, details, created_at)
           VALUES (?, ?, ?)""",
        (event_type, safe_details, now()),
    )


def deliver_audit(limit: int = 20) -> int:
    """Deliver pending events to the C Ledger when explicitly enabled."""
    if os.getenv("CHRONO_LEDGER_ENABLED") != "1":
        return 0

    if not LEDGER_ONCE_PATH.is_file():
        return 0

    delivered = 0

    with connect() as con:
        rows = con.execute(
            """SELECT id, event_type, details
               FROM audit_outbox
               WHERE status='PENDING'
               ORDER BY id LIMIT ?""",
            (limit,),
        ).fetchall()

    for row in rows:
        try:
            result = subprocess.run(
                [
                    str(LEDGER_ONCE_PATH),
                    "append-once",
                    row["event_type"],
                    str(row["id"]),
                    row["details"],
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            if result.returncode != 0:
                continue

            with connect() as con:
                con.execute(
                    """UPDATE audit_outbox
                       SET status='DELIVERED', delivered_at=?
                       WHERE id=? AND status='PENDING'""",
                    (now(), row["id"]),
                )
            delivered += 1

        except (OSError, subprocess.TimeoutExpired):
            continue

    return delivered


def store_record(
    collection: str,
    record_id: str,
    record: dict[str, Any],
    event_type: str,
    sensitive_hash: str | None = None,
):
    try:
        with connect() as con:
            con.execute(
                """INSERT INTO records
                   (collection, record_id, payload, sensitive_hash, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    collection,
                    record_id,
                    json.dumps(record, separators=(",", ":")),
                    sensitive_hash,
                    now(),
                ),
            )
            queue_audit(
                con,
                event_type,
                {"record_id": record_id, "collection": collection},
            )
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Record identifier already exists",
        )

    deliver_audit()
    return record


def read_records(collection: str):
    with connect() as con:
        rows = con.execute(
            """SELECT payload FROM records
               WHERE collection=? ORDER BY created_at, record_id""",
            (collection,),
        ).fetchall()

    return [json.loads(row["payload"]) for row in rows]


def count_records(collection: str) -> int:
    with connect() as con:
        row = con.execute(
            "SELECT COUNT(*) AS total FROM records WHERE collection=?",
            (collection,),
        ).fetchone()
    return row["total"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Node(StrictModel):
    node_id: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    node_type: str = Field(default="edge", max_length=40)
    status: str = Field(default="online", max_length=30)


class Network(StrictModel):
    network_id: str = Field(min_length=3, max_length=64)
    name: str = Field(min_length=1, max_length=120)
    network_type: str = Field(default="private-5g", max_length=40)


class Subscriber(StrictModel):
    subscriber_id: str = Field(min_length=3, max_length=64)
    imsi: str = Field(pattern=r"^[0-9]{5,15}$")
    status: str = Field(default="active", max_length=30)


class Telemetry(StrictModel):
    node_id: str = Field(min_length=3, max_length=64)
    metric: str = Field(min_length=1, max_length=80)
    value: float
    unit: str = Field(default="", max_length=20)


@app.get("/health")
@app.get("/api/health")
def health():
    return {
        "status": "online",
        "service": "chrono-5g-core",
        "version": app.version,
        "timestamp": now(),
    }


@app.get("/api")
def api_info():
    return {
        "name": "Chrono 5G Core",
        "version": app.version,
        "status": "control-plane",
        "storage": "sqlite",
        "audit": "transactional-outbox",
        "architecture": {
            "control": "Chrono 5G Core API",
            "5g_core": "Open5GS integration target",
            "edge": "Chrono Edge",
            "backbone": "Chrono Backbone",
        },
    }


@app.get("/api/nodes")
def get_nodes():
    records = read_records("nodes")
    return {"count": len(records), "nodes": records}


@app.post("/api/nodes")
def register_node(node: Node):
    record = node.model_dump()
    record["registered_at"] = now()
    return store_record(
        "nodes", node.node_id, record, "CHRONO_5G_NODE_REGISTERED"
    )


@app.get("/api/networks")
def get_networks():
    records = read_records("networks")
    return {"count": len(records), "networks": records}


@app.post("/api/networks")
def create_network(network: Network):
    record = network.model_dump()
    record["created_at"] = now()
    return store_record(
        "networks", network.network_id, record,
        "CHRONO_5G_NETWORK_CREATED",
    )


@app.get("/api/subscribers")
def get_subscribers():
    records = read_records("subscribers")
    return {"count": len(records), "subscribers": records}


import hmac
import shlex
from datetime import timedelta

from fastapi.exceptions import RequestValidationError

HEX32 = r"^[0-9A-Fa-f]{32}$"


@app.exception_handler(RequestValidationError)
async def sin_eco(request: Request, exc: RequestValidationError):
    """No devolver lo enviado: podría contener claves de SIM."""
    errores = [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse({"detail": errores}, status_code=422)


class SubscriberAlta(Subscriber):
    k: str | None = Field(default=None, pattern=HEX32, repr=False)
    opc: str | None = Field(default=None, pattern=HEX32, repr=False)


class SubscriberBaja(StrictModel):
    imsi: str = Field(pattern=r"^[0-9]{5,15}$")


def open5gs_activo() -> bool:
    return os.getenv("CHRONO_OPEN5GS_ENABLED") == "1"


def dbctl(*args: str) -> bool:
    """True si terminó bien. Lanza TimeoutExpired si no se sabe qué pasó."""
    cmd = shlex.split(os.getenv("CHRONO_DBCTL", "open5gs-dbctl"))
    try:
        r = subprocess.run([*cmd, *args], capture_output=True, timeout=15, check=False)
    except OSError:
        return False
    return r.returncode == 0


def huella_imsi(imsi: str) -> str:
    llave = DB_PATH.parent / "imsi.key"
    try:
        fd = os.open(llave, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.write(fd, os.urandom(32))
        os.close(fd)
    except FileExistsError:
        pass
    return "h1:" + hmac.new(llave.read_bytes(), imsi.encode(), hashlib.sha256).hexdigest()


with connect() as _con:
    _con.execute("""CREATE UNIQUE INDEX IF NOT EXISTS idx_imsi_unico
        ON records(sensitive_hash)
        WHERE collection='subscribers' AND substr(sensitive_hash,1,3)='h1:'""")


def guardar_sub(record_id: str, record: dict, evento: str | None = None):
    with connect() as con:
        con.execute(
            "UPDATE records SET payload=? WHERE collection='subscribers' AND record_id=?",
            (json.dumps(record), record_id),
        )
        if evento:
            queue_audit(con, evento, {"record_id": record_id, "collection": "subscribers"})


def borrar_sub(record_id: str, evento: str | None = None):
    with connect() as con:
        con.execute(
            "DELETE FROM records WHERE collection='subscribers' AND record_id=?",
            (record_id,),
        )
        if evento:
            queue_audit(con, evento, {"record_id": record_id, "collection": "subscribers"})


@app.post("/api/subscribers")
def register_subscriber(subscriber: SubscriberAlta):
    activo = open5gs_activo()
    if activo and not (subscriber.k and subscriber.opc and len(subscriber.imsi) == 15):
        raise HTTPException(422, "Con Open5GS se requiere IMSI de 15 dígitos, k y opc")

    record = subscriber.model_dump(exclude={"imsi", "k", "opc"})
    record["imsi_masked"] = "*" * (len(subscriber.imsi) - 4) + subscriber.imsi[-4:]
    record["registered_at"] = now()
    record["provisioning"] = "pendiente" if activo else "solo_registro"

    try:
        with connect() as con:
            con.execute(
                """INSERT INTO records
                   (collection, record_id, payload, sensitive_hash, created_at)
                   VALUES ('subscribers', ?, ?, ?, ?)""",
                (subscriber.subscriber_id, json.dumps(record),
                 huella_imsi(subscriber.imsi), now()),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "El identificador o el IMSI ya está registrado")

    if activo:
        try:
            ok = dbctl("add", subscriber.imsi, subscriber.k, subscriber.opc)
        except subprocess.TimeoutExpired:
            raise HTTPException(504, "Open5GS no respondió: queda pendiente, dar de baja y repetir")
        if not ok:
            borrar_sub(subscriber.subscriber_id)
            raise HTTPException(502, "Open5GS rechazó el alta")
        record["provisioning"] = "activo"

    guardar_sub(subscriber.subscriber_id, record, "CHRONO_5G_SUBSCRIBER_REGISTERED")
    deliver_audit()
    return record


@app.post("/api/subscribers/{subscriber_id}/baja")
def remove_subscriber(subscriber_id: str, data: SubscriberBaja):
    with connect() as con:
        row = con.execute(
            """SELECT payload, sensitive_hash FROM records
               WHERE collection='subscribers' AND record_id=?""",
            (subscriber_id,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "No existe")

    anterior = hashlib.sha256(data.imsi.encode()).hexdigest()
    if row["sensitive_hash"] not in (huella_imsi(data.imsi), anterior):
        raise HTTPException(403, "El IMSI no corresponde a ese suscriptor")

    record = json.loads(row["payload"])
    estado = record.get("provisioning", "solo_registro")
    if estado == "pendiente":
        edad = datetime.now(timezone.utc) - datetime.fromisoformat(record["registered_at"])
        if edad < timedelta(seconds=60):
            raise HTTPException(409, "Alta en curso, espera un minuto")
    if estado != "solo_registro":
        if not open5gs_activo():
            raise HTTPException(503, "Activa Open5GS para dar de baja esta SIM")
        try:
            ok = dbctl("remove", data.imsi)
        except subprocess.TimeoutExpired:
            ok = False
        if not ok:
            raise HTTPException(502, "Open5GS no confirmó la baja: sigue registrada")

    borrar_sub(subscriber_id, "CHRONO_5G_SUBSCRIBER_REMOVED")
    deliver_audit()
    return {"subscriber_id": subscriber_id, "removed": True}


@app.get("/api/telemetry")
def get_telemetry():
    records = read_records("telemetry")
    return {"count": len(records), "telemetry": records}


@app.post("/api/telemetry")
def receive_telemetry(data: Telemetry):
    record = data.model_dump()
    record["received_at"] = now()

    return store_record(
        "telemetry",
        f"{data.node_id}:{data.metric}:{now()}",
        record,
        "CHRONO_5G_TELEMETRY_RECEIVED",
    )


@app.get("/api/audit/status")
def audit_status():
    with connect() as con:
        rows = con.execute(
            """SELECT status, COUNT(*) AS total
               FROM audit_outbox GROUP BY status"""
        ).fetchall()

    return {
        "ledger_enabled": os.getenv("CHRONO_LEDGER_ENABLED") == "1",
        "outbox": {row["status"]: row["total"] for row in rows},
    }


@app.post("/api/audit/deliver")
def audit_deliver():
    delivered = deliver_audit()
    return {"delivered": delivered, **audit_status()}
