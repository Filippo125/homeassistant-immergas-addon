"""Utility per l'analisi dei frame Modbus provenienti dallo sniffer UDP."""
from __future__ import annotations

from typing import Iterable, Iterator, List, Optional, Sequence, Tuple


def compute_crc(data: bytes) -> int:
    """Calcola il CRC Modbus RTU del blocco dati."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def _candidate_frame_lengths(data: bytes, idx: int) -> Sequence[int]:
    """Lunghezze RTU possibili per richiesta, risposta o eccezione."""
    func = data[idx + 1]
    remaining = len(data) - idx
    if func & 0x80:
        return (5,)
    if func in (5, 6):
        return (8,)
    if func in (1, 2, 3, 4):
        if remaining >= 3:
            count = data[idx + 2]
            if 1 <= count <= 250 and (func in (1, 2) or count % 2 == 0):
                return (8, 5 + count)
        return (8,)
    if func in (15, 16):
        if remaining >= 7:
            count = data[idx + 6]
            if 1 <= count <= 246 and (func == 15 or count % 2 == 0):
                return (9 + count, 8)
        return (8,)
    return range(4, min(256, remaining) + 1)


def split_modbus_frames(data: bytes) -> Tuple[List[bytes], bytes]:
    """Divide un pacchetto grezzo in frame Modbus validi e resto non riconosciuto."""
    frames: List[bytes] = []
    idx = 0
    partial = len(data)
    while idx + 1 < len(data):
        remaining = len(data) - idx
        for length in _candidate_frame_lengths(data, idx):
            if length > remaining:
                partial = min(partial, idx)
                continue
            frame = data[idx : idx + length]
            if compute_crc(frame[:-2]) == int.from_bytes(frame[-2:], "little"):
                frames.append(frame)
                idx += length
                partial = len(data)
                break
        else:
            idx += 1
    return frames, data[min(idx, partial):]


def parse_fc03_request(frame: bytes) -> Optional[Tuple[int, int, int]]:
    """Estrae (unit_id, start_addr, quantity) da una richiesta FC03."""
    if len(frame) < 8:
        return None
    unit = frame[0]
    func = frame[1]
    if func & 0x7F != 3 or func & 0x80:
        return None
    payload = frame[2:-2]
    if len(payload) != 4:
        return None
    start_addr = int.from_bytes(payload[0:2], "big")
    quantity = int.from_bytes(payload[2:4], "big")
    return unit, start_addr, quantity


def parse_fc03_response(frame: bytes) -> Optional[Tuple[int, Sequence[int]]]:
    """Estrae (unit_id, lista valori) da una risposta FC03."""
    if len(frame) < 5:
        return None
    unit = frame[0]
    func = frame[1]
    if func & 0x7F != 3 or func & 0x80:
        return None
    payload = frame[2:-2]
    if not payload:
        return None
    byte_count = payload[0]
    if not 2 <= byte_count <= 250 or byte_count % 2 or len(payload) != 1 + byte_count:
        return None
    data_bytes = payload[1 : 1 + byte_count]
    values: List[int] = []
    for idx in range(0, len(data_bytes), 2):
        chunk = data_bytes[idx : idx + 2]
        if len(chunk) == 2:
            values.append(int.from_bytes(chunk, "big"))
    if not values:
        return None
    return unit, values


def parse_fc06(frame: bytes) -> Optional[Tuple[int, int, int]]:
    """Estrae (unit_id, register, value) da un frame FC06 valido."""
    if len(frame) < 8:
        return None
    unit = frame[0]
    func = frame[1]
    if func & 0x7F != 6:
        return None
    payload = frame[2:-2]
    if len(payload) < 4:
        return None
    register = int.from_bytes(payload[0:2], "big")
    value = int.from_bytes(payload[2:4], "big")
    return unit, register, value


def parse_fc16_request(frame: bytes) -> Optional[Tuple[int, int, Sequence[int]]]:
    """Estrae (unit_id, start_addr, valori) da una richiesta FC16."""
    if len(frame) < 9:
        return None
    unit = frame[0]
    func = frame[1]
    if func & 0x7F != 16 or func & 0x80:
        return None
    payload = frame[2:-2]
    if len(payload) < 5:
        return None
    start_addr = int.from_bytes(payload[0:2], "big")
    quantity = int.from_bytes(payload[2:4], "big")
    byte_count = payload[4]
    if not 1 <= quantity <= 123 or byte_count != 2 * quantity or len(payload) != 5 + byte_count:
        return None
    values = [
        int.from_bytes(payload[i:i + 2], "big")
        for i in range(5, len(payload), 2)
    ]
    return unit, start_addr, values


def iter_frames(frames: Iterable[bytes]) -> Iterator[bytes]:
    """Iteratore che filtra i frame Modbus RTU validi."""
    for frame in frames:
        if len(frame) >= 4 and compute_crc(frame[:-2]) == int.from_bytes(frame[-2:], "little"):
            yield frame
