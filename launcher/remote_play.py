#!/usr/bin/env python3
"""wii-remote-play — "Play on my Wii" launcher.

What the player sees is a loading screen, then their game opens with the
progress from their real Wii. Under the hood:

  1. Waking your Wii...       arm the wake server through the sync server and
                              wait for the Wii's sync homebrew to check in
  2. Fetching your saves...   sync Dolphin's NAND folder (device "dolphin")
  3. Starting the game...     Dolphin -u <user dir> -b -e <game>
  4. Saving your progress...  when Dolphin closes, upload the new saves
  5. Sending them home...     wake the Wii again so it pulls the new saves

Games come from your own library on this computer (e.g. the wii-store
library). Only saves travel to and from the Wii.

    python3 launcher/remote_play.py --server http://192.168.1.10:8091 \
        --dolphin-user ~/wii-remote-play/dolphin --library ~/wii/library --id RMCP01
"""
from __future__ import annotations

import argparse
import itertools
import json
import platform
import shutil
import struct
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sync"))
from client import Server, sync  # noqa: E402

WII_MAGIC, GC_MAGIC = 0x5D1C9EA3, 0xC2339F3D


# ------------------------------------------------------- loading screen --

class LoadingScreen:
    """Terminal version. TODO: a real window (full-screen, Wii-style
    artwork, progress bar) — keep the same step()/done()/fail() calls."""

    def __init__(self):
        self._msg, self._stop = "", threading.Event()
        self._t = None

    def step(self, msg: str) -> None:
        self._end()
        self._msg, self._stop = msg, threading.Event()
        self._t = threading.Thread(target=self._spin, daemon=True)
        self._t.start()

    def _spin(self) -> None:
        for c in itertools.cycle("⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"):
            if self._stop.wait(0.1):
                return
            print(f"\r {c} {self._msg}   ", end="", flush=True)

    def _end(self, mark: str = "✓") -> None:
        if self._t:
            self._stop.set()
            self._t.join()
            print(f"\r {mark} {self._msg}   ")
            self._t = None

    def done(self) -> None:
        self._end("✓")

    def fail(self, why: str) -> None:
        self._end("!")
        print(f"   {why}")

    def log(self, line: str) -> None:
        pass   # per-title details; TODO: show in a collapsible panel


# ---------------------------------------------------------------- helpers --

def find_dolphin(explicit: str | None) -> str:
    if explicit:
        return explicit
    if platform.system() == "Darwin":
        return "/Applications/Dolphin.app/Contents/MacOS/Dolphin"
    return shutil.which("dolphin-emu") or shutil.which("Dolphin") or "dolphin-emu"


def disc_id(path: Path) -> str | None:
    base = 0x200 if path.suffix.lower() == ".wbfs" else 0
    try:
        with path.open("rb") as f:
            f.seek(base)
            h = f.read(0x20)
    except OSError:
        return None
    if len(h) < 0x20:
        return None
    if struct.unpack(">I", h[0x18:0x1C])[0] != WII_MAGIC and \
       struct.unpack(">I", h[0x1C:0x20])[0] != GC_MAGIC:
        return None
    return h[:6].decode("ascii", "replace")


def find_game(library: Path, game_id: str) -> Path | None:
    for p in library.rglob("*"):
        if p.suffix.lower() in (".iso", ".wbfs", ".rvz", ".ciso", ".gcz") and p.is_file():
            # TODO: .rvz/.gcz headers are compressed; use `dolphin-tool header`.
            if p.suffix.lower() in (".iso", ".wbfs") and disc_id(p) == game_id:
                return p
    return None


def save_title(game_id: str) -> str:
    """Disc game ID -> NAND save title (00010000/<hex of the first 4 chars>)."""
    return "00010000/" + game_id[:4].encode().hex()


def server_status(srv: Server) -> dict:
    return srv.get_json("/api/v1/status")


def wake_and_wait(srv: Server, ui: LoadingScreen, timeout: int) -> bool:
    """Arm the wake server and wait for the Wii sync homebrew to report in."""
    t0 = time.time()
    try:
        srv.post("/api/v1/wake", {})
    except OSError as e:
        ui.fail(f"could not arm the wake server: {e}")
        return False
    while time.time() - t0 < timeout:
        seen = server_status(srv).get("devices", {}).get("wii", {}).get("last_seen", 0)
        if seen > t0:
            return True
        time.sleep(5)
    return False


# ------------------------------------------------------------------- main --

def main() -> None:
    ap = argparse.ArgumentParser(description="Play on my Wii (via Dolphin, saves synced with the console)")
    ap.add_argument("--server", required=True, help="sync server, e.g. http://192.168.1.10:8091")
    ap.add_argument("--dolphin-user", required=True, type=Path, help="Dolphin user folder dedicated to remote play")
    ap.add_argument("--dolphin", help="Dolphin executable (default: per OS)")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--game", type=Path, help="disc image to play")
    g.add_argument("--id", help="game ID to look up in --library, e.g. RMCP01")
    ap.add_argument("--library", type=Path, help="folder with your backups")
    ap.add_argument("--no-wake", action="store_true", help="use the saves already on the server")
    ap.add_argument("--wake-timeout", type=int, default=300)
    a = ap.parse_args()

    ui = LoadingScreen()
    srv = Server(a.server)
    nand = a.dolphin_user / "Wii"
    backups = a.dolphin_user / "wrp-backups"
    nand.mkdir(parents=True, exist_ok=True)

    game = a.game
    if a.id:
        if not a.library:
            ap.error("--id needs --library")
        game = find_game(a.library, a.id)
        if not game:
            sys.exit(f"{a.id} not found in {a.library}")
    gid = disc_id(game) or ""
    only = {save_title(gid)} if gid else None   # sync just this game's save

    print("\n  Wii Remote Play\n")
    if not a.no_wake:
        ui.step("Waking your Wii...")
        if wake_and_wait(srv, ui, a.wake_timeout):
            ui.done()
        else:
            ui.fail("the Wii did not answer: using the last saves on the server")

    ui.step("Fetching your saves...")
    res = sync(srv, "dolphin", nand, backups, only, log=ui.log)
    if any(r.startswith("conflict") for r in res.values()):
        ui.fail("this save changed both here and on the Wii: open the status page to choose")
        sys.exit(1)
    ui.done()

    ui.step(f"Starting {game.name}...")
    proc = subprocess.Popen([find_dolphin(a.dolphin), "-u", str(a.dolphin_user), "-b", "-e", str(game)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(3)
    ui.done()
    print("   Have fun! Close Dolphin when you are done.\n")
    proc.wait()

    ui.step("Saving your progress...")
    res = sync(srv, "dolphin", nand, backups, only, log=ui.log)
    ui.done()

    if any(r == "uploaded" for r in res.values()) and not a.no_wake:
        ui.step("Sending your progress home to the Wii...")
        try:
            srv.post("/api/v1/wake", {})
            ui.done()
            print("   The Wii will pick it up at its next check.")
        except OSError as e:
            ui.fail(f"could not wake the Wii ({e}); it will sync next time it is on")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
