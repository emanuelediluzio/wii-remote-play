# Appunti tecnici

Raccolta di quanto documentato dalla community (soprattutto WiiBrew, wiki modificabile da chiunque). **Niente di questo è ancora stato verificato su hardware da questo progetto.**

## 1. Cosa gira in standby (luce gialla)

- `STM_IdleMode` (`/dev/stm/immediate`, ioctl `0x2004`) spegne la Wii in giallo "lasciando IOS in esecuzione per servire gli eventi WC24".
- La CPU **Broadway (PowerPC) è spenta**; **Starlet (ARM) con IOS resta attivo**.
- Il modulo **KD** (`/dev/net/kd`) in standby fa download HTTP(S), invia/riceve posta ed esegue script.
- KD **non risulta in ascolto** su connessioni in entrata: fa polling verso i server.

Fonti: [/dev/stm/immediate](https://wiibrew.org/wiki//dev/stm/immediate), [/dev/net/kd](https://wiibrew.org/wiki//dev/net/kd), [WiiConnect24](https://wiibrew.org/wiki/WiiConnect24)

## 2. Ioctl di `/dev/stm/immediate`

| Ioctl | Nome | Effetto |
|---|---|---|
| `0x2001` | STM_HotReset | reset |
| `0x2003` | STM_Shutdown | spegnimento (LED rosso) |
| `0x2004` | STM_IdleMode | standby (LED giallo), IOS resta attivo |
| `0x2005` | **STM_Wakeup** | riaccende ciò che l'idle aveva spento, poi hot reset |
| `0x3001` | STM_GetState | dice se si è in idle |
| `0x6001` | STM_LEDFlash | lampeggio LED (usato da KD per la posta) |
| `0x6002` | STM_LEDMode | illuminazione dello slot |

## 3. WC24 title booting

Funzione mai usata da Nintendo, documentata su WiiBrew.

- Funziona **solo con mail WC24 HTTP(S)**, non con e-mail normali (KD ignora `X-Wii-Cmd`/`X-Wii-AppID` nelle e-mail dirette).
- Richiede il flag **`wakeup` ≠ 0** in `nwc24msg.cfg`.
- L'allegato `NANDBOOTINFO` viene scritto in NAND **solo in standby**. Se la Wii è accesa, la mail resta e KD ritenta finché non va in idle.
- Elaborata la boot mail, la mail viene cancellata e KD chiama **subito `STM_Wakeup`**.
- Il sysmenu avvia il titolo indicato. **Solo titoli in NAND, non dischi.** Se il titolo non esiste, la Wii si spegne.
- Gate: alla ricezione di una boot mail KD aumenta di 24 h un timestamp in `misc.bin` (offset `0x38`), confrontato con l'ora UTC durante `KD_Download`/`KD_CheckMail`. Il sysmenu lo azzera quando usa il title booting. Comportamento esatto da verificare.

### Header richiesti

```
X-Wii-Cmd: 00020002
X-Wii-AppID: 1-AF1BF516-4842
```

- `X-Wii-Cmd`: deve avere il bit `0x20000` e `(valore & 0xFFFFFF) - 0x20001 <= 1` → valori validi `00020001`, `00020002`.
- `X-Wii-AppID`: `parametro-titleidLow-groupId`. Il wiki dice che il sysmenu ignora la mail se il primo campo è `1`, ma l'esempio usa proprio `1`: **incoerenza da chiarire con test**.

### NANDBOOTINFO

- Il titolo da avviare è indicato come nel normale title booting del sysmenu: `argv[0]` = title ID in esadecimale ASCII.
- `NANDBOOTINFO.titletype` deve essere `8`.
- Il layout binario completo non è ancora raccolto qui (la pagina WiiBrew dedicata risponde 404). Il checksum è simile a quello di `nwc24msg.cfg`.

## 4. `/shared2/wc24/nwc24msg.cfg`

| Offset | Dim. | Campo |
|---|---|---|
| `0x000` | 4 | magic `WcCf` (`0x57634366`) |
| `0x004` | 4 | versione (8 negli IOS di release) |
| `0x008` | 8 | friend code / NWC24 ID |
| `0x010` | 4 | contatore generazione ID |
| `0x014` | 4 | 1 = non registrato, 2 = registrato |
| `0x018` | 0x40 | dominio e-mail (con `@`) |
| `0x058` | 0x20 | passwd |
| `0x078` | 0x24 | mlchkid (solo per check.cgi) |
| `0x09C` | 0x280 | 5 URL da 0x80 byte (account, check, receive, delete, send) |
| `0x31C` | 0xDC | riservato |
| `0x3F8` | 4 | **flag wakeup** (≠0 abilita il title booting) |
| `0x3FC` | 4 | **checksum** |

**Checksum**: somma di tutte le word da 4 byte dei primi 1020 byte, `& 0xFFFFFFFF`. Endianness non dichiarata: la Wii è big-endian e il tool lo verifica sul file reale prima di scrivere.

Nota: né KD né il sysmenu modificano mai il flag `wakeup`, quindi va impostato a mano.

Fonte: [nwc24msg.cfg](https://wiibrew.org/wiki//shared2/wc24/nwc24msg.cfg)

## 5. Protocollo di polling della posta

### check.cgi (POST)

```
mlchkid=<ID>&chlng=<CHALLENGE>
```

Risposta:

```
cd=100
msg=Success
res=<HMAC-SHA1 sul challenge, algoritmo non noto>
mail.flag=<FLAG>
interval=5
```

- `mail.flag != 0` → la Wii prosegue con `receive.cgi`.
- `interval` è l'intervallo di polling (unità non documentata, probabilmente minuti).
- **Da capire**: se KD verifica `res`. RiiConnect24 funziona, quindi o non è verificato o è stato capito: guardare il codice di [Mail-Go](https://github.com/RiiConnect24/Mail-Go).

### receive.cgi (POST)

```
mlid=w<friendcode>&passwd=<PASSWORD>&maxsize=<MAX>
```

Formato della risposta non documentato su WiiBrew: va preso dal codice di Mail-Go.

### Ioctl KD utili (`/dev/net/kd/request`)

| Ioctl | Nome | Note |
|---|---|---|
| `4` / `5` | KD_Get/SetTimeTriggers | minuti dell'ora in cui partono download e controllo posta |
| `0xA` | NWC24iCheckMailNow | forza il controllo posta |
| `0xC` | NWC24iReceiveMailNow | forza la ricezione |
| `0x21` | **KD_SetNextWakeup** | secondi al prossimo `STM_Wakeup` |
| `0x28` | NWC24iRequestShutdown | flag di shutdown |

`KD_SetNextWakeup` è interessante: un homebrew potrebbe programmare un'accensione a orario prima di mettere la Wii in standby.

## 6. Implementazioni open source da studiare

- [RiiConnect24/Mail-Go](https://github.com/RiiConnect24/Mail-Go): server di posta (Go)
- [RiiConnect24/Kaitai-Files](https://github.com/RiiConnect24/Kaitai-Files): formati binari, incluso `nwc24msg.ksy`
- [RiiConnect24/Flowcharts](https://github.com/RiiConnect24/Flowcharts): flussi check/send/receive/delete
- [RiiConnect24/Mail-Patcher-old](https://github.com/RiiConnect24/Mail-Patcher-old): patcher di `nwc24msg.cfg` (C)

## 7. Verifiche su un dump reale (dicembre 2026)

Fatte con `tools/nand_extract.py` su un dump BootMii (`nand.bin` con ECC + `keys.bin`):

- **Layout di `nwc24msg.cfg` confermato**: magic `WcCf`, versione 8, URL nei 5 slot nell'ordine account/check/receive/delete/send.
- **Checksum confermato**: somma delle word **big-endian** dei primi 1020 byte. Il valore salvato coincide con quello calcolato.
- Flag `wakeup` = `0`, come previsto.
- Esiste **`nwc24msg.cbk`**, copia identica di `nwc24msg.cfg`. Probabilmente è un backup che KD usa se il `.cfg` è corrotto: **vanno modificati entrambi**.
- **`misc.bin` offset `0x38` = 0**: la boot mail non è mai stata usata, quindi il gate di 24 h è aperto.
- Su quella console gli URL di posta erano ancora quelli originali Nintendo, quindi la Wii Mail non era stata patchata. Nota: `check.cgi` è in **HTTP semplice**, mentre `receive.cgi` è HTTPS.
- L'**Homebrew Channel** è installato in NAND come `00010001-4C554C5A` (`LULZ`): è il candidato naturale come titolo da avviare.

## 8. Dal codice di RiiConnect24 e yellows8

- **Mail-Go (RiiConnect24)**: il patcher di `nwc24msg.cfg` imposta già `TitleBooting = 1` e usa URL in **HTTP semplice**. La risposta di `check.cgi` contiene `res = HMAC-SHA1(chiave fissa, chlng + "\n" + mlid + "\n" + mail.flag + "\n" + interval)`, con la chiave pubblica nel loro codice. `mail.flag` vale 33 zeri se non c'è posta, altrimenti un valore diverso. `receive.cgi` restituisce un multipart con `cd`, `msg`, `mailnum`, `mailsize`, `allnum` e poi le mail.
- **NANDBOOTINFO**: layout e packing degli argomenti presi da `libogc/wiilaunch.c`. Checksum = somma delle word big-endian dopo la prima, verificato su un file reale.
- **libwc24/wc24app (yellows8)**: la boot mail veniva consegnata come **entry di download WC24 di tipo msgboard** (`WC24_TYPE_MSGBOARD`, flag `RSA_VERIFY_DISABLE`, frequenza fino a 1 minuto), cioè un URL che KD scarica da solo, anche in standby. wc24app ha anche le opzioni per attivare il flag `wakeup` e azzerare il timestamp in `misc.bin`. **wc24boottitle** (`00010008-WCBT`) è un titolo nascosto pensato apposta per essere avviato dal title booting.
- Gli script server originali di yellows8 (`wc24testboot.php` e simili) non sono più online né archiviati: il formato esatto della mail resta da ricostruire.

## 9. Domande aperte

1. ~~KD verifica l'HMAC `res` di check.cgi?~~ Sì: vedi sezione 10.
2. Formato esatto della risposta di receive.cgi e di come va allegato `NANDBOOTINFO`.
3. ~~Layout binario di `NANDBOOTINFO`.~~ Risolto (libogc `wiilaunch.c`, sezione 8).
4. Il primo campo di `X-Wii-AppID`: `1` o altro?
5. Il gate di 24 h in `misc.bin`: quante accensioni al giorno?
6. Ogni quanto fa polling KD in pratica (`interval` e time triggers)?

## 10. Test in Dolphin 2609b (dicembre 2026)

Setup: NAND del backup estratta in una cartella utente separata (`Dolphin -u <dir>`),
`keys.bin` copiato in `Wii/keys.bin`, `nwc24msg.cfg` e `.cbk` modificati con
`tools/nwc24msg.py` (wakeup = 1, check/receive/delete → `http://127.0.0.1:8080`),
server avviato e armato, Wii Menu avviato con `-n 0000000100000002`.

Risultati:
- Il Wii Menu apre `/dev/net/kd` e lo scheduler di Dolphin chiama `check.cgi`
  **una volta al minuto** (`m_mail_span` = 1 di default).
- La risposta del nostro server **passa la verifica HMAC**. Il codice di Dolphin
  (`NetKDRequest.cpp`, `KDCheckMail`) dice che la Wii vera fa lo stesso controllo:
  `HMAC-SHA1(chiave, "<chlng>\nw<id:016>\n<mail.flag>\n<interval>")`, esadecimale
  minuscolo, confronto con `strncmp`. Il formato coincide con il nostro.
- `mail.flag` viene confrontato con i primi 22 caratteri del flag salvato nella
  send list: "c'è posta" = flag diverso da quello salvato.

Limiti di Dolphin (non testabili qui):
- `IOCTL_NWC24_SAVE_MAIL_NOW` non è implementato: Dolphin non chiama mai
  `receive.cgi`, quindi la boot mail non viene ricevuta.
- `STM_IDLE` chiude l'emulazione e `STM_WAKEUP` non fa nulla: niente standby.
- Ricezione della mail, standby e accensione si provano solo sulla console.

## 11. Test su una Wii vera (22-23 dicembre 2026)

- **Posta normale:** scaricata e confermata (`delete.cgi`), ma `wc24recv.mbx` non cambia e la console non si accende. Provati più mittenti e formati.
- **Lista dei download:** una voce di tipo 2 (bacheca) in `nwc24dl.bin` fa comparire un messaggio in bacheca e, con `X-Wii-Cmd: 00020002` e l'allegato `NANDBOOTINFO`, **accende la console**. Ordini ritirati dopo 2,5, 5 e 8 minuti.
- **NANDBOOTINFO** sulla NAND dopo l'accensione è identico a quello inviato. Il menu Wii lo ignora sia con `apptype` 0x81 sia con 0x80; il motivo non è noto.
- **Timer di 24 ore** (`misc.bin`, 0x38): zero dopo la prima accensione. Tre accensioni nello stesso giorno.
- **Priiloader** con `wii-bootpick` come "Installed File": ordine riconosciuto → canale di sincronizzazione; accensione normale → menu Wii.
- **Giro completo senza toccare niente:** accensione, 21 salvataggi controllati, 0 errori, ritorno in standby (luce gialla).
