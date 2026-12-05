import contextlib
import io
import socket
import threading
import time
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


class RegisterPollingTest(unittest.TestCase):
    def test_poll_requires_explicit_registers_and_valid_settings(self):
        self.assertIsNone(server.parse_args([]).poll)
        args = ["--transport", "tcp", "--poll-registers", "4,0x0191,4"]
        self.assertEqual(server.parse_args(args).poll.registers, (4, 401))
        invalid = [
            ["--poll-interval", "1"], ["--poll-registers", "4"],
            args + ["--poll-interval", "nan"], args + ["--poll-timeout", "0"],
            args + ["--poll-unit", "0"], args + ["--poll-registers", "65536"],
        ]
        for flags in invalid:
            with self.subTest(flags=flags), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    server.parse_args(flags)

    def start_poller(self, gateway, transport, registers):
        config = server.PollConfig(transport, *gateway.getsockname(), 11, registers, 0.1, 0.5)
        stop = threading.Event()
        worker = threading.Thread(target=server.poll_registers, args=(config, stop), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 2)
        self.addCleanup(stop.set)
        return stop

    @patch("builtins.print")
    @patch.object(server, "broadcast")
    def test_udp_cycles_recover_from_timeout_and_publish_known_value(self, broadcast, _print):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as gateway:
            gateway.bind(("127.0.0.1", 0))
            gateway.settimeout(3)
            stop = self.start_poller(gateway, "udp", (3, 4))
            request, old_peer = gateway.recvfrom(256)
            self.assertEqual(request, rtu("0B 03 00 03 00 01"))
            request, peer = gateway.recvfrom(256)
            self.assertEqual(request, rtu("0B 03 00 04 00 01"))
            self.assertNotEqual(peer, old_peer)
            gateway.sendto(rtu("0B 03 02 00 01"), old_peer)
            gateway.sendto(rtu("0B 03 02 01 68"), peer)
            request, peer = gateway.recvfrom(256)
            cycle_start = time.monotonic()
            self.assertEqual(request, rtu("0B 03 00 03 00 01"))
            gateway.sendto(rtu("0B 83 02"), peer)
            request, peer = gateway.recvfrom(256)
            self.assertEqual(request, rtu("0B 03 00 04 00 01"))
            gateway.sendto(rtu("0B 03 02 01 68"), peer)
            request, peer = gateway.recvfrom(256)
            self.assertGreaterEqual(time.monotonic() - cycle_start, 0.08)
            stop.set()
            gateway.sendto(rtu("0B 83 02"), peer)
            samples = broadcast.call_args_list[0].args[0]["register_updates"]
            self.assertEqual([(s["register"], s["value"]) for s in samples], [(4, "36,0 °C")])
            self.assertTrue(broadcast.call_args_list[1].args[0]["is_exception"])

    def test_tcp_fragmented_response_and_custom_address_in_history(self):
        completed = threading.Event()
        packets = []

        def capture(data, peer):
            packets.append(data)
            completed.set()

        with socket.socket() as gateway, patch.object(server, "process_incoming_payload", capture):
            gateway.bind(("127.0.0.1", 0))
            gateway.listen()
            gateway.settimeout(3)
            stop = self.start_poller(gateway, "tcp", (637,))
            conn, _ = gateway.accept()
            with conn, conn.makefile("rb") as reader:
                conn.settimeout(2)
                self.assertEqual(reader.read(8), rtu("0B 03 02 7D 00 01"))
                response = rtu("0B 03 02 00 33")
                conn.sendall(response[:4])
                time.sleep(0.01)
                conn.sendall(response[4:])
                self.assertTrue(completed.wait(2))
                stop.set()
        rows = server.extract_fc03_reads([("t", packets[0])])
        self.assertEqual([(r["address_dec"], r["value_dec"]) for r in rows], [(637, 51)])

    def test_poll_rejects_bad_crc_wrong_unit_and_wrong_length(self):
        config = server.PollConfig("udp", "localhost", 7777, 11, (3,), 1, 1)
        sender, receiver = socket.socketpair(type=socket.SOCK_DGRAM)
        with sender, receiver:
            for frame in (rtu("0B 03 02 00 01")[:-1] + b"\x00",
                          rtu("0C 03 02 00 01"), rtu("0B 03 04 00 01 00 02")):
                sender.send(frame)
                with self.assertRaises(ValueError):
                    server.read_poll_response(receiver, config)
