#!/usr/bin/env python3
"""Legge e modifica /shared2/wc24/nwc24msg.cfg della Wii.

Sperimentale. Layout da https://wiibrew.org/wiki//shared2/wc24/nwc24msg.cfg

Comandi:
  info        <file>                 mostra i campi e verifica il checksum
  set-wakeup  <file> <0|1>           imposta il flag wakeup (0x3F8)
  set-url     <file> <slot> <url>    imposta un URL (slot 0..4)

Prima di scrivere crea <file>.bak e si rifiuta di procedere se il checksum
originale non torna (formato inatteso).
"""
import shutil
import struct
import sys

SIZE = 0x400
MAGIC = b"WcCf"
OFF_WAKEUP = 0x3F8
OFF_CHECKSUM = 0x3FC
OFF_URLS = 0x9C
URL_LEN = 0x80
URL_SLOTS = ["account", "check", "receive", "delete", "send"]


def checksum(data: bytes) -> int:
    """Somma delle word big-endian dei primi 1020 byte, & 0xFFFFFFFF."""
    words = struct.unpack(">255I", data[:OFF_CHECKSUM])
    return sum(words) & 0xFFFFFFFF


def load(path: str) -> bytearray:
    with open(path, "rb") as f:
        data = bytearray(f.read())
    if len(data) != SIZE:
        sys.exit(f"errore: dimensione {len(data)} byte, attesi {SIZE}")
    if data[:4] != MAGIC:
        sys.exit(f"errore: magic {bytes(data[:4])!r}, atteso {MAGIC!r}")
    return data


def stored_checksum(data: bytes) -> int:
    return struct.unpack_from(">I", data, OFF_CHECKSUM)[0]


def cstr(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("ascii", "replace")


def info(path: str) -> None:
    data = load(path)
    version, = struct.unpack_from(">I", data, 0x4)
    fc, = struct.unpack_from(">Q", data, 0x8)
    reg, = struct.unpack_from(">I", data, 0x14)
    wakeup, = struct.unpack_from(">I", data, OFF_WAKEUP)
    stored, calc = stored_checksum(data), checksum(data)
    print(f"versione       : {version}")
    print(f"friend code    : {fc:016d}")
    print(f"registrato     : {'si' if reg == 2 else 'no'} ({reg})")
    print(f"dominio mail   : {cstr(data[0x18:0x58])}")
    for i, name in enumerate(URL_SLOTS):
        off = OFF_URLS + i * URL_LEN
        print(f"url {i} {name:<8} : {cstr(data[off:off + URL_LEN])}")
    print(f"flag wakeup    : {wakeup}")
    status = "OK" if stored == calc else "NON TORNA"
    print(f"checksum       : salvato {stored:08X}, calcolato {calc:08X} -> {status}")


def write(path: str, data: bytearray) -> None:
    struct.pack_into(">I", data, OFF_CHECKSUM, checksum(data))
    shutil.copy2(path, path + ".bak")
    with open(path, "wb") as f:
        f.write(data)
    print(f"scritto {path} (backup in {path}.bak), checksum {checksum(data):08X}")


def require_valid(data: bytes) -> None:
    if stored_checksum(data) != checksum(data):
        sys.exit("errore: il checksum originale non torna, non modifico nulla")


def set_wakeup(path: str, value: str) -> None:
    data = load(path)
    require_valid(data)
    struct.pack_into(">I", data, OFF_WAKEUP, int(value, 0))
    write(path, data)


def set_url(path: str, slot: str, url: str) -> None:
    data = load(path)
    require_valid(data)
    i = int(slot)
    if not 0 <= i < len(URL_SLOTS):
        sys.exit("errore: slot deve essere 0..4")
    raw = url.encode("ascii")
    if len(raw) >= URL_LEN:
        sys.exit(f"errore: URL troppo lungo (max {URL_LEN - 1} caratteri)")
    off = OFF_URLS + i * URL_LEN
    data[off:off + URL_LEN] = raw.ljust(URL_LEN, b"\0")
    write(path, data)


def main(argv: list) -> None:
    commands = {"info": (info, 1), "set-wakeup": (set_wakeup, 2), "set-url": (set_url, 3)}
    if len(argv) < 2 or argv[1] not in commands or len(argv) - 2 != commands[argv[1]][1]:
        sys.exit(__doc__)
    fn, _ = commands[argv[1]]
    fn(*argv[2:])


if __name__ == "__main__":
    main(sys.argv)
