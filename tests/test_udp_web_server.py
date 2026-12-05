import unittest
from unittest.mock import patch

import udp_web_server as server


def rtu(payload):
    data = bytes.fromhex(payload)
    return data + server.compute_crc(data).to_bytes(2, "little")


class RegisterMonitorTest(unittest.TestCase):
    def setUp(self):
        self.monitor = server.RegisterMonitor()

    def feed(self, data, peer=("gateway", 7777)):
        frames, _ = server.split_modbus_frames(data)
        return self.monitor.observe(data, frames, peer, "2026-12-04 10:00:00")

    def test_split_read_isolated_by_source_and_unit(self):
        request = rtu("0B 03 00 03 00 03")
        response = rtu("0B 03 06 FF F6 00 70 00 90")
        self.assertEqual(self.feed(request), [])
        self.assertEqual(self.feed(response, ("other", 7777)), [])
        self.assertEqual(self.feed(rtu("0C 03 06 FF F6 00 70 00 90")), [])
        updates = self.feed(response)
        self.assertEqual([(u["register"], u["value"]) for u in updates],
                         [(3, "-1,0 °C"), (4, "11,2 °C"), (5, "14,4 °C")])

    def test_writes_require_matching_confirmation(self):
        single = rtu("0B 06 01 91 01 72")
        self.assertEqual(self.feed(single + rtu("0B 86 03") + single), [])
        self.assertEqual(self.feed(single)[0]["value"], "37,0 °C")
        multi = rtu("0B 10 00 3F 00 01 02 00 07")
        ack = rtu("0B 10 00 3F 00 01")
        self.assertEqual(self.feed(multi + rtu("0B 10 00 40 00 01") + ack), [])
        self.assertEqual(self.feed(multi + ack)[0]["value"], "Sbrinamento (7)")

    def test_expired_and_mismatched_reads_do_not_update(self):
        req = rtu("0B 03 00 01 00 01")
        response = rtu("0B 03 02 00 91")
        with patch.object(server.time, "monotonic", side_effect=[10, 16]):
            self.feed(req)
            self.assertEqual(self.feed(response), [])
        self.assertEqual(self.feed(req + rtu("0B 03 04 00 91 00 95")), [])

    def test_corrupt_frames_remain_raw_only(self):
        read = rtu("0B 03 02 00 91")
        write = rtu("0B 06 01 91 01 72")
        bad_read = read[:-1] + bytes([read[-1] ^ 1])
        bad_write = write[:-1] + bytes([write[-1] ^ 1])
        self.assertEqual(server.extract_fc03_reads([("t", bad_read)]), [])
        self.assertEqual(server.extract_fc06_writes([("t", bad_write)]), [])
        self.assertEqual(len(server.extract_fc06_writes([("t", bad_write + write)])), 1)
        self.assertEqual(self.feed(rtu("0B 03 00 01 00 01") + bad_read + read), [])
        with patch.object(server, "broadcast") as send, patch("builtins.print"):
            server.process_incoming_payload(bad_write, ("gateway", 7777))
            packet = send.call_args.args[0]
            self.assertFalse(packet["crc_ok"])
            self.assertEqual(packet["hex"], server.format_bytes(bad_write))
            self.assertEqual(packet["register_updates"], [])
