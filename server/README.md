# server

`wii_wake_server.py` è un server WC24 minimale da far girare sul Linux di casa. Usa solo Python 3.8+ e la libreria standard.

```bash
python3 server/wii_wake_server.py --friend-code <16 cifre della tua Wii> --port 8080
```

Quando è **armato**, alla prossima richiesta della Wii consegna una **boot mail** con allegato `NANDBOOTINFO` (di default avvia l'Homebrew Channel), poi si disarma da solo.

## Controllo

Da casa o dalla tailnet (Tailscale):

```bash
curl -X POST http://<linux>:8080/arm      # accendi al prossimo controllo
curl -X POST http://<linux>:8080/disarm   # annulla
curl http://<linux>:8080/status
```

> Il server non ha autenticazione: esponilo solo sulla rete di casa e sulla tailnet, mai su internet.

## Le due strade

| | Strada A: lista dei download WC24 | Strada B: server di posta |
|---|---|---|
| Endpoint | `GET /bootmail` | `POST /cgi-bin/check.cgi`, `receive.cgi`, `delete.cgi` |
| Sulla Wii | una riga in `nwc24dl.bin`, aggiunta da `wii-waketask` | URL di `nwc24msg.cfg` puntati qui |
| Polling | ogni 2 minuti richiesti, fino a circa 12 osservati | intervallo dato da `check.cgi`, non sempre rispettato |
| Sveglia una Wii vera? | ✅ **sì** | ❌ no: la posta viene scaricata e poi scartata |

Usa `--list-only`: gli ordini escono solo dalla strada A e la posta normale risponde sempre "nessun messaggio".

Perché la Wii torni in standby dopo la sincronizzazione, arma passando dal server di sincronizzazione (`POST /api/v1/wake`, porta 8091), non direttamente da qui.
