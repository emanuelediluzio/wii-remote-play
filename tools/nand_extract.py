#!/usr/bin/env python3
"""Estrae un file da un dump NAND di BootMii (nand.bin + keys.bin).

Uso:
  nand_extract.py <nand.bin> <keys.bin> ls  [percorso]
  nand_extract.py <nand.bin> <keys.bin> get <percorso> <destinazione>

Esempio:
  nand_extract.py nand.bin keys.bin get /shared2/wc24/nwc24msg.cfg nwc24msg.cfg

Solo lettura: il dump non viene mai modificato.
Formato: https://wiibrew.org/wiki/Hardware/NAND e https://wiibrew.org/wiki/SFFS
Richiede il pacchetto `cryptography`.
"""
import struct
import sys

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

PAGE_DATA = 0x800
PAGE_SPARE = 0x40
PAGES_PER_CLUSTER = 8
CLUSTER_SIZE = PAGE_DATA * PAGES_PER_CLUSTER  # 0x4000
NUM_CLUSTERS = 0x8000
SUPERBLOCK_FIRST = 0x7F00
SUPERBLOCK_CLUSTERS = 16
FAT_OFFSET = 0x0C
FST_OFFSET = FAT_OFFSET + NUM_CLUSTERS * 2
FST_ENTRIES = 0x17FF
FST_ENTRY_SIZE = 0x20
NAND_KEY_OFFSET = 0x158  # nel keys.bin di BootMii
FAT_LAST = 0xFFFB  # >= indica fine catena / cluster speciali


class Nand:
    def __init__(self, nand_path: str, keys_path: str):
        self.f = open(nand_path, "rb")
        self.f.seek(0, 2)
        size = self.f.tell()
        raw_pages = NUM_CLUSTERS * PAGES_PER_CLUSTER
        if size >= raw_pages * (PAGE_DATA + PAGE_SPARE):
            self.page_size = PAGE_DATA + PAGE_SPARE  # dump con ECC
        elif size >= raw_pages * PAGE_DATA:
            self.page_size = PAGE_DATA  # dump senza ECC
        else:
            sys.exit(f"errore: dimensione del dump inattesa ({size} byte)")
        with open(keys_path, "rb") as k:
            keys = k.read()
        self.key = keys[NAND_KEY_OFFSET:NAND_KEY_OFFSET + 16]
        self._load_superblock()

    def cluster(self, n: int) -> bytes:
        out = bytearray()
        for p in range(PAGES_PER_CLUSTER):
            self.f.seek((n * PAGES_PER_CLUSTER + p) * self.page_size)
            out += self.f.read(PAGE_DATA)
        return bytes(out)

    def _load_superblock(self) -> None:
        best = None
        for i in range(SUPERBLOCK_FIRST, NUM_CLUSTERS, SUPERBLOCK_CLUSTERS):
            head = self.cluster(i)[:8]
            if head[:4] != b"SFFS":
                continue
            gen = struct.unpack(">I", head[4:8])[0]
            if best is None or gen > best[1]:
                best = (i, gen)
        if best is None:
            sys.exit("errore: nessun superblocco SFFS trovato")
        start, self.generation = best
        self.sb = b"".join(self.cluster(start + j) for j in range(SUPERBLOCK_CLUSTERS))

    def fat(self, n: int) -> int:
        return struct.unpack_from(">H", self.sb, FAT_OFFSET + n * 2)[0]

    def entry(self, i: int) -> dict:
        off = FST_OFFSET + i * FST_ENTRY_SIZE
        name, mode, attr, sub, sib, size = struct.unpack_from(">12sBBHHI", self.sb, off)
        return {
            "name": name.split(b"\0", 1)[0].decode("ascii", "replace"),
            "type": mode & 3,  # 1 file, 2 cartella
            "sub": sub,
            "sib": sib,
            "size": size,
        }

    def children(self, i: int):
        c = self.entry(i)["sub"]
        while c != 0xFFFF and c < FST_ENTRIES:
            e = self.entry(c)
            yield c, e
            c = e["sib"]

    def lookup(self, path: str) -> int:
        idx = 0  # radice
        for part in [p for p in path.split("/") if p]:
            for c, e in self.children(idx):
                if e["name"] == part:
                    idx = c
                    break
            else:
                sys.exit(f"errore: '{part}' non trovato in {path}")
        return idx

    def read_file(self, idx: int) -> bytes:
        e = self.entry(idx)
        if e["type"] != 1:
            sys.exit("errore: non è un file")
        out = bytearray()
        c = e["sub"]
        while c < FAT_LAST and len(out) < e["size"]:
            dec = Cipher(algorithms.AES(self.key), modes.CBC(b"\0" * 16)).decryptor()
            out += dec.update(self.cluster(c)) + dec.finalize()
            c = self.fat(c)
        return bytes(out[:e["size"]])


def main(argv: list) -> None:
    if len(argv) < 4:
        sys.exit(__doc__)
    nand = Nand(argv[1], argv[2])
    cmd = argv[3]
    if cmd == "ls":
        path = argv[4] if len(argv) > 4 else "/"
        for _, e in nand.children(nand.lookup(path)):
            kind = "d" if e["type"] == 2 else "-"
            print(f"{kind} {e['size']:>10}  {e['name']}")
    elif cmd == "get" and len(argv) == 6:
        data = nand.read_file(nand.lookup(argv[4]))
        with open(argv[5], "wb") as f:
            f.write(data)
        print(f"estratti {len(data)} byte in {argv[5]} (superblocco gen {nand.generation})")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
