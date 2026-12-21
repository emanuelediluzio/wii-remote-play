<h1 align="center">🎮 Wii Remote Play</h1>

<p align="center">
  <b>Press "Play on my Wii" anywhere and continue your game with your real Wii's progress.</b><br>
  Wakes a modded Wii from standby, syncs its saves with Dolphin, and sends your progress back home.
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-research%20%2F%20experimental-orange">
  <img alt="console" src="https://img.shields.io/badge/console-Nintendo%20Wii-lightgrey">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-blue">
</p>

---

> ⚠️ **Experimental project.** Nobody (as far as we know) has documented this method working on real hardware yet. It modifies system files in the NAND: **always make a full NAND backup (BootMii) before touching anything.**

## 🕹️ How Remote Play works

1. **Wake** — the launcher asks the home server to wake the Wii from WiiConnect24 standby (see below).
2. **Fetch** — the Wii runs the sync homebrew and uploads the saves that changed.
3. **Play** — the launcher copies them into Dolphin and opens your game (from your own library on the computer).
4. **Send home** — when you close Dolphin, the new saves go to the server and the Wii is woken again to write them back, then returns to standby.

All behind a loading screen. Saves are versioned on the server; if a save changed on both sides, both copies are kept and you choose. Design, API and TODO: [docs/remote-play.md](docs/remote-play.md).

```bash
# home computer
python3 server/wii_wake_server.py --friend-code <16 digits> --title-id <wii-sync channel>
python3 sync/sync_server.py --wake-url http://127.0.0.1:8080

# where you play: opens a window with your games
python3 launcher/remote_play.py --server http://<home>:8091 \
    --dolphin-user ~/wii-remote-play/dolphin --library ~/wii/library
```

## 💡 Waking the Wii

The PS5 has Remote Play: leave it in rest mode, wake it from your phone, play. The Wii doesn't. However:

- In **WiiConnect24 standby** (yellow LED), the main CPU (Broadway) is off, but the secondary processor **Starlet** stays powered on and runs **IOS** with the **KD** daemon, which periodically polls a mail server.
- With **RiiConnect24**, the Wii can still stay online in standby today.
- Wii reverse engineering documents a feature that **Nintendo never used**: **WC24 title booting**. If the Wii, while in standby, receives a special WC24 mail with a `NANDBOOTINFO` attachment, KD calls `STM_Wakeup` and **the console powers on and boots the specified title**.

So: **if we control the Wii's mail server, we can wake it up by sending it an email.**

```
 ┌──────────┐   "wake up"    ┌──────────────────────┐   check.cgi (polling)   ┌───────────────┐
 │  Phone   │ ─────────────► │ Our WC24 Server      │ ◄────────────────────── │ Wii in standby│
 │   / PC   │   (Tailscale)  │ (home Linux box)     │ ──── boot mail ───────► │ (yellow LED)  │
 └──────────┘                └──────────────────────┘                         └───────┬───────┘
                                                                                      │ STM_Wakeup
                                                                                      ▼
                                                                        powers on & launches a channel
                                                                        (Homebrew Channel, USB Loader…)
```

## 🗺️ Roadmap

| # | Phase | Status |
|---|-------|--------|
| 1 | Technical documentation gathering ([docs/research.md](docs/research.md)) | ✅ |
| 2 | Tool to read/edit `nwc24msg.cfg` (`wakeup` flag, URLs, checksum) ([tools/nwc24msg.py](tools/nwc24msg.py)) | ✅ |
| 3 | Extraction from a real NAND dump and checksum verification ([tools/nand_extract.py](tools/nand_extract.py)) | ✅ |
| 4 | Minimal WC24 server on home Linux machine ([server/](server/)) | 🧪 needs Wii testing |
| 5 | Boot mail builder + `NANDBOOTINFO` attachment ([tools/nandbootinfo.py](tools/nandbootinfo.py)) | 🧪 needs Wii testing |
| 6 | **Hardware test: does the Wii wake up?** | ⏳ |
| 7 | `check.cgi` + HMAC accepted by Dolphin's WiiConnect24 emulation ([research §10](docs/research.md)) | ✅ |
| 8 | Save sync server with versions and conflicts ([sync/](sync/)) | ✅ |
| 9 | "Play on my Wii" launcher for Dolphin ([launcher/](launcher/)) | ✅ window with loading screen |
| 10 | Wii sync homebrew ([wii-sync/](wii-sync/)) | ✅ in Dolphin · 🧪 needs Wii testing |
| 11 | Remote access outside the LAN via **Tailscale** (home Linux as subnet router) | ⏳ |
| 12 | Loading-screen window, Sunshine/Moonlight entry, iPhone client | 💭 |

## 🧱 How It Should Work (Step by Step)

1. **Modded Wii** with Homebrew Channel, BootMii/Priiloader, RiiConnect24 configured, and WiiConnect24 standby enabled.
2. Using `tools/nwc24msg.py`, edit `/shared2/wc24/nwc24msg.cfg`:
   - enable the **`wakeup`** flag (offset `0x3F8`, default `0`);
   - point the mail URLs to **our server**;
   - recalculate the **checksum** (offset `0x3FC`).
3. A lightweight **WC24 server** runs on the home Linux machine and answers the Wii's polling requests.
4. When we want to wake the Wii, the server queues a **boot mail** with:
   - `X-Wii-Cmd: 00020001` or `00020002`
   - `X-Wii-AppID: <param>-<titleid low>-<group id>`
   - `NANDBOOTINFO` attachment containing the target title ID.
5. On the next poll, the Wii downloads the mail, KD writes `NANDBOOTINFO` and calls `STM_Wakeup` → **the console powers on** and launches the chosen channel.

### Known Limitations

- ⏱️ **Not instant**: the Wii doesn't listen for incoming connections; it polls the server periodically.
- 💿 **NAND-installed titles only**, not discs. Workaround: boot a channel (Homebrew Channel, USB Loader GX forwarder).
- 📅 There is a **24-hour gate** tied to a timestamp in `misc.bin`: it may limit wakeups to once per day (needs verification).
- 🔐 The `check.cgi` response is signed (HMAC `res`) and the Wii verifies it; our server's signature is accepted by Dolphin's emulation of the same check.

## 📂 Structure

```
wii-remote-play/
├── README.md
├── docs/
│   ├── remote-play.md   # Remote Play design, sync protocol, TODO
│   └── research.md      # technical notes from reverse engineering (WiiBrew, RiiConnect24)
├── tools/
│   ├── nand_extract.py  # extracts files from a BootMii NAND dump (read-only)
│   ├── nandbootinfo.py  # creates/reads NANDBOOTINFO (the title to boot)
│   └── nwc24msg.py      # reads/edits nwc24msg.cfg and recalculates the checksum
├── server/
│   └── wii_wake_server.py  # WC24 server: /arm, /bootmail, check/receive/delete.cgi
├── sync/
│   ├── sync_server.py   # versioned save store + /wake
│   ├── store.py         # versions, per-device bases, conflicts
│   └── client.py        # syncs a NAND-layout folder (Dolphin's Wii/ folder)
├── launcher/
│   └── remote_play.py   # loading screen → sync → Dolphin → sync back → wake
└── wii-sync/            # homebrew: reads/writes saves on the NAND and memory cards
```

## 🔧 Tool Usage (Experimental)

First, extract `nwc24msg.cfg` from your Wii, for example from a BootMii NAND dump:

```bash
# Extract the file from the dump (read-only, requires: pip install cryptography)
python3 tools/nand_extract.py nand.bin keys.bin get /shared2/wc24/nwc24msg.cfg nwc24msg.cfg

# Show contents and verify checksum
python3 tools/nwc24msg.py info nwc24msg.cfg

# Enable the wakeup flag (creates a .bak backup and recalculates the checksum)
python3 tools/nwc24msg.py set-wakeup nwc24msg.cfg 1
```

> The tool will refuse to modify anything if the original file's checksum doesn't match: that indicates the format isn't as expected.

## 📚 Sources

- [WiiBrew – WiiConnect24 (WC24 title booting)](https://wiibrew.org/wiki/WiiConnect24)
- [WiiBrew – /shared2/wc24/nwc24msg.cfg](https://wiibrew.org/wiki//shared2/wc24/nwc24msg.cfg)
- [WiiBrew – /dev/net/kd](https://wiibrew.org/wiki//dev/net/kd) · [/dev/net/kd/request](https://wiibrew.org/wiki//dev/net/kd/request)
- [WiiBrew – /dev/stm/immediate](https://wiibrew.org/wiki//dev/stm/immediate)
- [WiiBrew – WiiConnect24/Mail](https://wiibrew.org/wiki/WiiConnect24/Mail)
- [RiiConnect24 on GitHub](https://github.com/RiiConnect24) (Mail-Go, Kaitai-Files, Flowcharts)

## ⚖️ Disclaimer

Hobbyist project, not affiliated with Nintendo or RiiConnect24. Use only on your own console. Modifying NAND files can brick your Wii: always back up first.

## 📄 License

MIT
