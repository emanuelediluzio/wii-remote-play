<h1 align="center">🎮 wii-wake</h1>

<p align="center">
  <b>Accendere una Wii moddata da remoto, partendo dallo standby WiiConnect24 (luce gialla).</b><br>
  Primo passo verso un "Remote Play" fatto in casa per la Wii.
</p>

<p align="center">
  <img alt="stato" src="https://img.shields.io/badge/stato-ricerca%20%2F%20sperimentale-orange">
  <img alt="console" src="https://img.shields.io/badge/console-Nintendo%20Wii-lightgrey">
  <img alt="licenza" src="https://img.shields.io/badge/licenza-MIT-blue">
</p>

---

> ⚠️ **Progetto sperimentale.** Nessuno (che sappiamo) ha mai documentato questo metodo funzionante su hardware reale. Si modificano file di sistema nella NAND: **fai sempre un backup completo della NAND (BootMii) prima di toccare qualsiasi cosa.**

## 💡 L'idea

La PS5 ha il Remote Play: la lasci in riposo, la accendi dal telefono, giochi. La Wii no. Però:

- In **standby WiiConnect24** (luce gialla) la CPU principale (Broadway) è spenta, ma il processore secondario **Starlet** resta acceso e fa girare **IOS** con il demone **KD**, che controlla periodicamente un server di posta.
- Con **RiiConnect24** la Wii resta online in standby anche oggi.
- Il reverse engineering della Wii documenta una funzione che **Nintendo non ha mai usato**: il **WC24 title booting**. Se la Wii, in standby, riceve una mail WC24 speciale con un allegato `NANDBOOTINFO`, KD chiama `STM_Wakeup` e **la console si accende avviando il titolo indicato**.

Quindi: **se controlliamo il server di posta della Wii, possiamo accenderla mandandole una mail.**

```
 ┌──────────┐   "accendi"   ┌──────────────────────┐   check.cgi (polling)   ┌───────────────┐
 │ Telefono │ ────────────► │ Server WC24 nostro   │ ◄────────────────────── │ Wii in standby│
 │  / PC    │  (Tailscale)  │ (Linux di casa)      │ ──── boot mail ───────► │ (luce gialla) │
 └──────────┘               └──────────────────────┘                         └───────┬───────┘
                                                                                     │ STM_Wakeup
                                                                                     ▼
                                                                       si accende e avvia un canale
                                                                       (Homebrew Channel, USB Loader…)
```

## 🗺️ Roadmap

| # | Fase | Stato |
|---|------|-------|
| 1 | Raccolta della documentazione tecnica ([docs/research.md](docs/research.md)) | ✅ |
| 2 | Tool per leggere/modificare `nwc24msg.cfg` (flag `wakeup`, URL, checksum) ([tools/nwc24msg.py](tools/nwc24msg.py)) | ✅ |
| 3 | Estrazione da dump NAND reale e verifica del checksum ([tools/nand_extract.py](tools/nand_extract.py)) | ✅ |
| 4 | Server WC24 minimale sul Linux di casa ([server/](server/)) | 🧪 da testare sulla Wii |
| 5 | Costruzione della boot mail + allegato `NANDBOOTINFO` ([tools/nandbootinfo.py](tools/nandbootinfo.py)) | 🧪 da testare sulla Wii |
| 6 | **Test su hardware: la Wii si accende?** | ⏳ |
| 7 | Accesso remoto da fuori casa via **Tailscale** (il Linux di casa fa da ponte) | ⏳ |
| 8 | Wii accesa → gestione remota (wiiload, FTP, invio file) | ⏳ |
| 9 | Video + controlli remoti (capture card, Wiimote emulato su ESP32) | 💭 futuro |

## 🧱 Come dovrebbe funzionare (passo per passo)

1. **Wii moddata** con Homebrew Channel, BootMii/Priiloader e RiiConnect24 configurato, standby WiiConnect24 attivo.
2. Con `tools/nwc24msg.py` si modifica `/shared2/wc24/nwc24msg.cfg`:
   - si attiva il flag **`wakeup`** (offset `0x3F8`, di default `0`);
   - si fanno puntare gli URL di posta al **nostro server**;
   - si ricalcola il **checksum** (offset `0x3FC`).
3. Sul Linux di casa gira un piccolo **server WC24** che risponde al polling della Wii.
4. Quando vogliamo accendere la Wii, il server mette in coda una **boot mail** con:
   - `X-Wii-Cmd: 00020001` o `00020002`
   - `X-Wii-AppID: <param>-<titleid low>-<group id>`
   - allegato `NANDBOOTINFO` con il title ID da avviare.
5. Al polling successivo la Wii scarica la mail, KD scrive `NANDBOOTINFO`, chiama `STM_Wakeup` → **la console si accende** e avvia il canale scelto.

### Limiti noti

- ⏱️ **Non è istantaneo**: la Wii non è in ascolto, è lei a controllare il server periodicamente.
- 💿 **Solo titoli installati in NAND**, non dischi. Soluzione: avviare un canale (Homebrew Channel, forwarder di USB Loader GX).
- 📅 C'è un **gate di 24 ore** legato a un timestamp in `misc.bin`: forse limita a un'accensione al giorno, da verificare.
- 🔐 La risposta di `check.cgi` contiene un HMAC (`res`) non del tutto documentato: va capito se la Wii lo verifica.

## 📂 Struttura

```
wii-wake/
├── README.md
├── docs/
│   └── research.md      # appunti tecnici dal reverse engineering (WiiBrew, RiiConnect24)
├── tools/
│   ├── nand_extract.py  # estrae file da un dump NAND di BootMii (sola lettura)
│   ├── nandbootinfo.py  # crea/legge NANDBOOTINFO (il titolo da avviare)
│   └── nwc24msg.py      # legge/modifica nwc24msg.cfg e ricalcola il checksum
├── server/
│   └── wii_wake_server.py  # server WC24: /arm, /bootmail, check/receive/delete.cgi
└── store/               # 🧱 scheletro: store sulla Wii per installare i tuoi backup su USB
```

### 🛒 wii-store (scheletro)
Un'app per Wii che sfoglia la libreria dei tuoi backup sul Linux di casa e
installa i giochi direttamente sulla periferica USB, nel formato di USB Loader GX.
Dettagli, API e TODO in [store/README.md](store/README.md).

## 🔧 Uso del tool (sperimentale)

Prima estrai `nwc24msg.cfg` dalla Wii, per esempio da un dump NAND di BootMii:

```bash
# Estrae il file dal dump (sola lettura, serve: pip install cryptography)
python3 tools/nand_extract.py nand.bin keys.bin get /shared2/wc24/nwc24msg.cfg nwc24msg.cfg

# Mostra il contenuto e verifica il checksum
python3 tools/nwc24msg.py info nwc24msg.cfg

# Attiva il flag wakeup (crea un backup .bak e ricalcola il checksum)
python3 tools/nwc24msg.py set-wakeup nwc24msg.cfg 1
```

> Il tool non modifica nulla se il checksum del file originale non torna: è il segnale che il formato non è quello atteso.

## 📚 Fonti

- [WiiBrew – WiiConnect24 (WC24 title booting)](https://wiibrew.org/wiki/WiiConnect24)
- [WiiBrew – /shared2/wc24/nwc24msg.cfg](https://wiibrew.org/wiki//shared2/wc24/nwc24msg.cfg)
- [WiiBrew – /dev/net/kd](https://wiibrew.org/wiki//dev/net/kd) · [/dev/net/kd/request](https://wiibrew.org/wiki//dev/net/kd/request)
- [WiiBrew – /dev/stm/immediate](https://wiibrew.org/wiki//dev/stm/immediate)
- [WiiBrew – WiiConnect24/Mail](https://wiibrew.org/wiki/WiiConnect24/Mail)
- [RiiConnect24 su GitHub](https://github.com/RiiConnect24) (Mail-Go, Kaitai-Files, Flowcharts)

## ⚖️ Disclaimer

Progetto amatoriale, non affiliato a Nintendo né a RiiConnect24. Usalo solo sulla tua console. Modificare la NAND può causare brick: backup prima di tutto.

## 📄 Licenza

MIT
