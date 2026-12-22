"""Chrono Latido: prueba de vida e integridad, firmada y diminuta (90 bytes).

El mensaje viaja por el primer enlace que confirme la entrega. Si ninguno
responde, queda en cola y se reenvía en orden.
Requiere: cryptography.
"""
import struct
from collections import deque
from dataclasses import dataclass

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

# magia, versión, nodo, secuencia, hora, íntegro, alerta, batería, hash del ledger
BODY = struct.Struct(">2sB4sIIBBB8s")
MAGIC, VERSION, SIGNATURE_SIZE = b"CL", 1, 64
PACKET_SIZE = BODY.size + SIGNATURE_SIZE


@dataclass(frozen=True)
class Beat:
    node_id: bytes      # 4 bytes
    seq: int
    timestamp: int
    intact: bool
    alert: int          # 0 = sin alerta
    battery: int        # 0-100
    ledger_head: bytes  # primeros 8 bytes del último hash de Chrono Ledger


def encode(beat: Beat, key: Ed25519PrivateKey) -> bytes:
    if len(beat.node_id) != 4 or len(beat.ledger_head) != 8:
        raise ValueError("node_id debe tener 4 bytes y ledger_head 8")
    if not 0 <= beat.battery <= 100:
        raise ValueError("batería fuera de rango")
    body = BODY.pack(MAGIC, VERSION, beat.node_id, beat.seq, beat.timestamp,
                     int(beat.intact), beat.alert, beat.battery, beat.ledger_head)
    return body + key.sign(body)


class Receiver:
    """Verifica firma y rechaza repeticiones. El estado vive en memoria."""

    def __init__(self):
        self.keys: dict[bytes, Ed25519PublicKey] = {}
        self.last: dict[bytes, Beat] = {}

    def register(self, node_id: bytes, key: Ed25519PublicKey):
        self.keys[node_id] = key

    def accept(self, packet: bytes) -> Beat:
        if len(packet) != PACKET_SIZE:
            raise ValueError("tamaño inválido")
        body, signature = packet[:BODY.size], packet[BODY.size:]
        magic, version, node, seq, ts, intact, alert, battery, head = BODY.unpack(body)
        if magic != MAGIC or version != VERSION:
            raise ValueError("formato desconocido")
        if node not in self.keys:
            raise ValueError("nodo no registrado")
        try:
            self.keys[node].verify(signature, body)
        except InvalidSignature:
            raise ValueError("firma inválida") from None
        if node in self.last and seq <= self.last[node].seq:
            raise ValueError("mensaje repetido o antiguo")
        beat = Beat(node, seq, ts, bool(intact), alert, battery, head)
        self.last[node] = beat
        return beat


class Sender:
    """links: lista de (nombre, función) en orden de prioridad.

    La función recibe los bytes y devuelve True solo si hubo confirmación.
    """

    def __init__(self, links, max_queue=1000):
        self.links = links
        self.queue: deque[bytes] = deque(maxlen=max_queue)

    def send(self, packet: bytes) -> list[str]:
        """Encola, vacía lo posible y devuelve el enlace usado por cada envío."""
        self.queue.append(packet)
        return self.flush()

    def flush(self) -> list[str]:
        used = []
        while self.queue:
            name = self._try(self.queue[0])
            if name is None:
                break
            self.queue.popleft()
            used.append(name)
        return used

    def _try(self, packet):
        for name, transmit in self.links:
            try:
                if transmit(packet):
                    return name
            except OSError:
                continue
        return None
