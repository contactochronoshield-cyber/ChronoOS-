import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from latido import PACKET_SIZE, Beat, Receiver, Sender, encode


class LatidoTest(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.rx = Receiver()
        self.rx.register(b"N001", self.key.public_key())

    def packet(self, seq=1, key=None, node=b"N001"):
        return encode(Beat(node, seq, 1000, True, 0, 80, b"12345678"), key or self.key)

    def rejects(self, packet, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.rx.accept(packet)

    def test_valid_and_small(self):
        self.assertEqual(PACKET_SIZE, 90)
        self.assertEqual(self.rx.accept(self.packet()).battery, 80)

    def test_tampered(self):
        data = bytearray(self.packet())
        data[16] ^= 1
        self.rejects(bytes(data), "firma")

    def test_wrong_key_does_not_advance_state(self):
        self.rejects(self.packet(99, Ed25519PrivateKey.generate()), "firma")
        self.assertEqual(self.rx.accept(self.packet(1)).seq, 1)

    def test_replay_and_unknown_node(self):
        packet = self.packet()
        self.rx.accept(packet)
        self.rejects(packet, "repetido")
        self.rejects(self.packet(node=b"N999"), "registrado")

    def test_truncated(self):
        self.rejects(self.packet()[:-1], "tamaño")

    def test_failover_and_ordered_queue(self):
        state, got = {"up": False}, []

        def broken(_):
            raise OSError

        def radio(packet):
            if state["up"]:
                got.append(packet)
            return state["up"]

        sender = Sender([("fibra", broken), ("lora", radio)])
        self.assertEqual(sender.send(b"a"), [])
        state["up"] = True
        self.assertEqual(sender.send(b"b"), ["lora", "lora"])
        self.assertEqual(got, [b"a", b"b"])


if __name__ == "__main__":
    unittest.main()
