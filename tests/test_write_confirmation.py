"""Verifica il comportamento dello sniffer con e senza conferma Modbus."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from custom_components.modbus_sniffer.hub import ModbusSnifferHub
from custom_components.modbus_sniffer.parser import compute_crc


def frame(payload: str) -> bytes:
    data = bytes.fromhex(payload)
    return data + compute_crc(data).to_bytes(2, "little")


class WriteConfirmationTest(IsolatedAsyncioTestCase):
    def setUp(self):
        self.hub = ModbusSnifferHub(None, "udp", "localhost", 7777)
        self.dispatch = self.enterContext(
            patch("custom_components.modbus_sniffer.hub.async_dispatcher_send")
        )

    def feed(self, data):
        self.hub.handle_datagram(data, ("gateway", 7777))

    async def test_fc06_rejected_write_preserves_last_confirmed_value(self):
        accepted = frame("0B 06 01 91 01 72")
        rejected = frame("0B 06 01 91 00 64")
        self.feed(accepted)
        self.assertEqual(self.hub.get_register(11, 401), 370)
        self.assertIsNone(self.hub.get_register(11, 401, confirmed=True))
        self.feed(accepted + rejected + frame("0B 86 03"))
        self.assertEqual(self.hub.get_register(11, 401), 100)
        self.assertEqual(self.hub.get_register(11, 401, confirmed=True), 370)
        self.assertEqual(self.dispatch.call_count, 3)
        self.feed(rejected)
        self.assertEqual(self.hub.get_register(11, 401, confirmed=True), 370)

    async def test_fc16_matches_unit_address_and_quantity_across_chunks(self):
        request = frame("0B 10 01 FA 00 02 04 00 02 00 0B")
        ack = frame("0B 10 01 FA 00 02")
        for other in ("0C 10 01 FA 00 02", "0B 10 01 FB 00 02", "0B 10 01 FA 00 01"):
            self.feed(request + frame(other))
            self.assertIsNone(self.hub.get_register(11, 506, confirmed=True))
        self.feed(request + frame("0B 90 03") + ack)
        self.assertIsNone(self.hub.get_register(11, 507, confirmed=True))
        for byte in request + ack:
            self.feed(bytes([byte]))
        self.assertEqual(self.hub.get_register(11, 506, confirmed=True), 2)
        self.assertEqual(self.hub.get_register(11, 507, confirmed=True), 11)

    async def test_stale_write_and_broadcast_do_not_confirm(self):
        request = frame("0B 06 01 91 01 72")
        self.feed(request)
        self.hub._pending_writes[11].timestamp -= 6
        self.feed(request)
        self.assertIsNone(self.hub.get_register(11, 401, confirmed=True))
        broadcast = frame("00 06 01 91 00 64")
        self.feed(broadcast + broadcast)
        self.assertEqual(self.hub.get_register(0, 401), 100)
        self.assertIsNone(self.hub.get_register(0, 401, confirmed=True))

    async def test_read_response_updates_both_modes(self):
        self.feed(frame("0B 03 00 05 00 01") + frame("0B 03 02 00 3E"))
        self.assertEqual(self.hub.get_register(11, 5), 62)
        self.assertEqual(self.hub.get_register(11, 5, confirmed=True), 62)
