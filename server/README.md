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

| | Strada A: entry di download WC24 | Strada B: server di posta |
|---|---|---|
| Endpoint | `GET /bootmail` | `POST /cgi-bin/check.cgi`, `receive.cgi`, `delete.cgi` |
| Sulla Wii | un'entry "msgboard" in `nwc24dl.bin` che punta qui, installabile con **wc24app** di yellows8 | URL di `nwc24msg.cfg` puntati qui (`tools/nwc24msg.py set-url`) |
| Polling | ogni N minuti (fino a 1), anche in standby | intervallo dato da `check.cgi` |
| Riferimento | libwc24/wc24app (yellows8), che usava proprio questa strada per la boot mail | Mail-Go (RiiConnect24) |

La strada A è quella con cui yellows8 ha dimostrato la funzione, quindi è la prima da provare.

## Cosa è ancora un'ipotesi

- MIME type e nome dell'allegato `NANDBOOTINFO`: nessuna fonte li documenta.
- `X-Wii-AppID`: di default usa l'esempio di WiiBrew (`1-AF1BF516-4842`), configurabile con `--appid`.
- `titletype = 8` e `launchcode = 0` in `NANDBOOTINFO`.
