# Remote Play: design

Goal: from anywhere, press **Play on my Wii**, see a loading screen, and land
in your game with the progress from your real Wii. You actually play in
Dolphin on the home computer (streamed with Sunshine/Moonlight, or on the
computer itself); saves go back to the Wii, so tonight on the couch you
continue where you left off.

## Pieces

| Piece | Where | Status |
|---|---|---|
| Wake server (`server/wii_wake_server.py`) | home computer | ✅ written · HMAC verified in Dolphin · 🧪 wake on hardware |
| Sync server + status page (`sync/`) | home computer | ✅ tested |
| Launcher with loading-screen window (`launcher/`) | the computer you play on | ✅ tested with a fake Dolphin · 🧪 real games |
| Wii sync homebrew (`wii-sync/`) | the Wii | ✅ full round trip in Dolphin · 🧪 NAND permissions on hardware |

```
 Launcher ──(1) /wake──► Sync server ──/arm──► Wake server ◄── check.cgi ── Wii (standby)
    │                        ▲                                    boot mail ──►  wakes up,
    │                        └──── (2) wii-sync: plan/upload ◄───────────────── runs wii-sync
    ├─(3) plan/download ─────┘
    ├─(4) Dolphin -u <dir> -b -e <game>
    ├─(5) plan/upload (new saves)
    └─(6) /wake again ──► Wii wakes, wii-sync downloads, writes NAND, back to standby
```

## Saves

A save is the `data` folder of a title on the NAND:
`/title/00010000/<4-char game ID in hex>/data/...` (discs), `00010001`
(WiiWare/VC), `00010004` (disc channels). Dolphin's `<user>/Wii` folder uses the
same layout, so files are copied as they are: no conversion.

Every save set is stored as a numbered version (files deduplicated by SHA-1).
Each device keeps a *base*, the last version it was in sync with:

| device vs base | head vs base | action |
|---|---|---|
| same as head | – | nothing |
| changed | unchanged | **upload** → new version |
| unchanged | changed | **download** (old folder backed up first) |
| changed | changed | **conflict**: both copies kept, the user picks one (`/resolve`) |

GameCube (Nintendont) saves are raw memory cards, `saves/<ID4>.raw` on the USB
or SD drive. They sync as `gc/<ID4 hex>`; the launcher gives Dolphin the same
card in slot A.

Deleting a save is not synced: it comes back at the next round. If the two
sides differ, open the status page (`http://<home>:8091/`) and pick one.

## Writing to the Wii

- Before writing, the old folder is copied to
  `apps/wii-remote-play/backups/` on the drive. No copy, no write.
- A file whose size did not change is overwritten in place (it keeps its owner
  and permissions). Other files are prepared in `/tmp` first.
- Titles that are not on the Wii are skipped.
- Reading and writing other games' saves needs a permission patch of the
  running IOS (`perms.c`, needs AHBPROT). **Not tried on a real Wii yet.**

## Wake ↔ sync

- The wake mail's `NANDBOOTINFO` can only boot a NAND title, so wii-sync needs
  a **hidden title** (00010008-57525053) holding wii-sync itself. Build it from
  your own NAND dump with `tools/make_channel.py` (the dol is
  `make -C wii-sync CHANNEL=1 TARGET=channel BUILD=build-channel`), install the
  WAD with a WAD manager and a fresh NAND backup at hand, and pass the title ID
  to the wake server with `--title-id 0001000857525053`. Hidden titles do not
  appear in the Wii Menu, so there is no banner that could break it. The WAD
  booted and synced in Dolphin; **it has not been installed on a console**, and
  the real-mode entry (`source/stub.S`) is unproven there. This repo does not
  ship a WAD.
- The server remembers that a wake was requested; when wii-sync finishes, it is
  told to go back to standby (yellow LED). A manual start stays on.
- Expect 1–3 minutes for "Waking your Wii...": KD polls at most once a minute
  (seen in Dolphin) and the console has to boot.

## From the sofa or the phone (Sunshine / Moonlight)

Add an application in Sunshine whose command is the launcher; Moonlight then
shows **Play on my Wii**:

```
python3 /path/to/wii-remote-play/launcher/remote_play.py \
  --server http://127.0.0.1:8091 --dolphin-user /path/to/dolphin-user --library /path/to/library
```

## Tested in Dolphin 2609b (December 2026)

`wii-sync/boot.dol` from CI, on a copy of a real NAND (`-e boot.dol`, SD card
folder sync for the config and backups), against the real sync and wake servers:

- first run: 14 save sets read from the NAND and uploaded, no errors;
- after changing two saves on the "computer" side: both received and written
  to the NAND (one overwritten in place, one rebuilt through `/tmp`), old
  folders backed up to the SD card first;
- after a remote wake request the app powers off to standby (Dolphin quits).

Not covered by Dolphin: the AHBPROT permission patch (not applied there), real
permission checks, waking from standby, GameCube cards on a real drive.

## Not in scope

- Copying games from the Wii: its network does 1–2 MB/s. Games come from
  your own library on the computer (e.g. wii-store's).
- Full NAND dumps: only BootMii can make them and it needs the console's
  buttons. Keep one taken by hand as a safety net.

## TODO

**Needs the real Wii**
- [ ] fresh NAND backup (BootMii)
- [ ] does the boot mail wake it from standby?
- [ ] does the permission patch let wii-sync read and write saves?
- [ ] install the hidden title, then the full round: wake → sync → play → sync → standby

**Later**
- [ ] `.rvz`/`.gcz` in the launcher library
- [ ] new sub-folders inside a save (skipped today)
- [ ] iPhone (DolphiniOS): same protocol, different client
- [ ] authentication before anything leaves the LAN/tailnet
