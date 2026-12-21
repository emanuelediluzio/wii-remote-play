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
| Sync server (`sync/sync_server.py`, `sync/store.py`) | home computer | ✅ works (tested with the saves of a real NAND backup) |
| Sync client (`sync/client.py`) | used by the launcher, and to fake the Wii in tests | ✅ works |
| Launcher (`launcher/remote_play.py`) | the computer you play on | ✅ flow works with a fake Dolphin · ⏳ real window |
| Wii sync homebrew (`wii-sync/`) | the Wii | 🧱 skeleton |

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

GameCube (Nintendont) saves live on the USB drive as `saves/ID4.raw`
memory cards; Dolphin can use raw cards directly. TODO.

## Wake ↔ sync

- The wake mail's `NANDBOOTINFO` must boot **wii-sync**, installed as a
  forwarder channel (e.g. title `00010001-57525053`, "WRPS"): KD only boots
  NAND titles. Run the wake server with `--title-id` set to it.
- After a sync started by a wake, wii-sync calls `STM_ShutdownToIdle()` so the
  Wii goes back to the yellow LED and keeps polling.
- Expect 1–3 minutes for "Waking your Wii…": KD polls at most once a minute
  (confirmed in Dolphin) and the console has to boot. If the Wii is already
  on with wii-sync open, it is immediate (TODO: wii-sync could stay open and
  poll the sync server instead of exiting).

## Not in scope

- Copying games from the Wii: its network does 1–2 MB/s. Games come from
  your own library on the computer (e.g. wii-store's).
- Full NAND dumps: only BootMii can make them and it needs the console's
  buttons. Keep one taken by hand as a safety net.

## TODO

**First real run**
- [ ] wii-sync: NAND access for other titles' saves (AHBPROT patch or cIOS)
- [ ] wii-sync: `nand_scan`, `nand_read`, backup to SD, `nand_write_title`
- [ ] wii-sync: HTTP + JSON (reuse wii-store's `http.c` / `ws_json.c`), `sync_run`
- [ ] forwarder channel for wii-sync and `--title-id` on the wake server
- [ ] hardware test: wake → sync up → Dolphin → sync down → standby

**Then**
- [ ] launcher window: full-screen loading screen, game picker with covers
- [ ] status page on the sync server: devices, last sync, conflicts with a "keep this one" button
- [ ] GameCube saves (Nintendont raw cards ↔ Dolphin)
- [ ] Sunshine app entry that runs the launcher, so Moonlight shows "Play on my Wii"
- [ ] iPhone (DolphiniOS): same sync protocol, different client
- [ ] authentication before anything leaves the LAN/tailnet
