"""Simulación de caída de redes. No usa radios reales."""
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from latido import PACKET_SIZE, Beat, Receiver, Sender, encode

up = {"fibra": True, "5g": True, "lora": True}
key = Ed25519PrivateKey.generate()
receiver = Receiver()
receiver.register(b"N001", key.public_key())


def link(name):
    def transmit(packet):
        if not up[name]:
            return False
        beat = receiver.accept(packet)
        estado = "OK" if beat.intact else "ALTERADO"
        print(f"  [{name:5}] latido #{beat.seq} integridad={estado} alerta={beat.alert}")
        return True
    return name, transmit


sender = Sender([link("fibra"), link("5g"), link("lora")])
steps = [
    ("Todo funciona", {}, 0),
    ("Se cae la fibra", {"fibra": False}, 0),
    ("Se cae el 5G, pasa a LoRa", {"5g": False}, 7),
    ("Sin ningún enlace: queda en cola", {"lora": False}, 7),
    ("Vuelve LoRa: se entrega lo pendiente", {"lora": True}, 0),
]
print(f"Tamaño de cada latido: {PACKET_SIZE} bytes")
for seq, (title, change, alert) in enumerate(steps, 1):
    up.update(change)
    print(title)
    packet = encode(Beat(b"N001", seq, int(time.time()), True, alert, 90, bytes(8)), key)
    if not sender.send(packet):
        print(f"  en cola: {len(sender.queue)}")
