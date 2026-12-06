# Modbus Sniffer per Home Assistant
Questo repository contiene un'integrazione custom per Home Assistant che permette di ricevere in tempo reale i frame Modbus sniffati da un convertitore EW11 (in modalità sniffer UDP) e trasformarli in sensori Home Assistant.
## Come funziona
- L'EW11 invia i pacchetti Modbus grezzi via UDP sull'host dove viene eseguita l'integrazione
- L'integrazione apre un listener UDP (predefinito `0.0.0.0:7777`) e ricostruisce i frame Modbus RTU validi.
- Le letture delle holding register (funzione 0x03) e le scritture singole/multiple (0x06/0x10) vengono convertite in aggiornamenti di stato.
- I sensori definiti in configurazione ricevono i valori aggiornati in push, senza necessità di polling.
## Installazione
1. Copia la cartella `custom_components/modbus_sniffer` dentro la cartella `custom_components` della tua installazione Home Assistant.
2. Riavvia Home Assistant per caricare il nuovo componente.
## Configurazione via UI
1. Vai su **Impostazioni → Dispositivi e servizi → Aggiungi integrazione** e cerca "Modbus Sniffer".
2. Inserisci host e porta UDP su cui l'EW11 recapita i pacchetti (default `0.0.0.0:7777`).
3. (Facoltativo) Seleziona la creazione automatica dei sensori di esempio.
4. Dopo la configurazione iniziale puoi aprire le **Opzioni** dell'integrazione per aggiungere, rimuovere o azzerare i sensori tramite l'interfaccia grafica.

## Consumo e durata per fase dell'Audax

Nella configurazione iniziale o in **Impostazioni → Dispositivi e servizi → Modbus Sniffer → Configura**, scegli **Sensore di potenza elettrica** e salva. Seleziona l'entità di un misuratore dedicato all'Audax che pubblica la potenza istantanea in W o kW.

Per ciascuna fase del registro `0x003F` (riscaldamento, raffreddamento, sbrinamento, solo circolatore e OFF) l'integrazione aggiunge quattro entità:

- **Consumo oggi** e **Tempo oggi** in kWh e ore, azzerati a mezzanotte nel fuso orario di Home Assistant.
- **Consumo totale** e **Tempo totale** in kWh e ore, conservati durante i riavvii. Le entità cumulative alimentano le statistiche a lungo termine per confrontare giorni, settimane e mesi.

Per vedere quanto è durata la fase di sbrinamento oggi, apri **Tempo Sbrinamento oggi**. La stima del consumo usa l'ultima lettura valida di potenza fino al campione successivo. Se il misuratore diventa indisponibile, continua il conteggio delle ore. Dopo un minuto senza letture del registro di stato, entrambi i conteggi si sospendono fino alla prossima lettura. Il conteggio parte dall'attivazione.

### Riepilogo sbrinamenti

L'integrazione mostra **Cicli sbrinamento oggi**, **Durata media sbrinamento oggi** in minuti e **Consumo ultimo sbrinamento** in kWh. Ogni ciclo viene assegnato al giorno in cui termina. Se attraversa la mezzanotte, la media include la sua durata completa. Il consumo dell'ultimo ciclo resta visibile fino alla conclusione di quello successivo.

Il riepilogo include i cicli con inizio e fine osservati sul bus. Se manca la potenza durante un tratto del ciclo, la durata resta valida e il consumo del ciclo risulta sconosciuto. I riepiloghi completati vengono conservati durante i riavvii.

### Card per la plancia

Apri la plancia in modifica, scegli **Aggiungi scheda → Manuale** e incolla il contenuto della [card Audax](example/card_audax_consumi.yaml). Se l'hai già aggiunta, sostituisci il suo YAML con quello aggiornato. La card rileva automaticamente le entità di Modbus Sniffer e mostra i contatori di oggi e il riepilogo sbrinamenti. Se hai più Audax, imposta la variabile `audax` nel codice della card al nome del dispositivo o all'ID di una delle sue entità. [Documentazione della scheda Markdown](https://www.home-assistant.io/dashboards/markdown/)

**Quota dei consumi di oggi** divide l'energia elettrica dello sbrinamento per la somma dei kWh attribuiti oggi a tutte e cinque le fasi, compreso OFF. La card mostra `—` se il totale è zero o un contatore giornaliero è indisponibile.

## Quando aggiornare i sensori

Nella configurazione iniziale e nelle **Opzioni** trovi **Aggiorna le scritture solo dopo conferma**. In YAML la stessa opzione si chiama `confirm_writes` e si applica ai sensori del blocco.

- **Disattivata** (predefinita). Il sensore assume subito il valore di ogni richiesta di scrittura osservata, anche se l’unità la rifiuta.
- **Attivata**. Il sensore si aggiorna quando lo sniffer riceve anche la risposta corretta dell’unità, entro cinque secondi. Una scrittura rifiutata, un broadcast o una risposta mancante lasciano il valore precedente. Per FC06 richiesta ed eco sono identiche sul filo: due frame identici consecutivi per la stessa unità possono essere indistinguibili da una ritrasmissione se si perdono pacchetti.

Le letture FC03 aggiornano i sensori alla risposta in entrambe le modalità.

## Configurazione di esempio
Aggiungi alla sezione `sensor:` del tuo `configuration.yaml` un blocco come il seguente (adatta nomi, scaling e state map alle tue esigenze):
```yaml
sensor:
  - platform: modbus_sniffer
    udp_port: 7777  # porta su cui l'EW11 invia i pacchetti
    confirm_writes: true
    sensors:
      - name: Temperatura esterna
        register: 0x0001
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
      - name: Temperatura ritorno
        register: 0x0003
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
      - name: Temperatura mandata
        register: 0x0004
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
      - name: Temperatura impianto calcolata
        register: 0x0030
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
      - name: Stato pompa
        register: 0x003F
        state_map:
          1: "Raffreddamento"
          2: "Riscaldamento"
          7: "Sbrinamento"
          21: "OFF"
          22: "Solo circolatore"
      - name: Temperatura refrigerante sullo scambiatore
        register: 0x0005
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
      - name: Setpoint di riscaldamento richiesto
        register: 0x0191
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
      - name: Frequenza compressore
        register: 0x0017
        scale: 0.1
        precision: 1
        unit_of_measurement: "Hz"
        device_class: frequency
        state_class: measurement
      - name: Velocità circolatore
        register: 0x0055
        precision: 0
        unit_of_measurement: "%"
        state_class: measurement
      - name: Temperatura batteria parte alta
        register: 0x000C
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
        state_class: measurement
      - name: Temperatura batteria parte bassa
        register: 0x000B
        scale: 0.1
        precision: 1
        unit_of_measurement: "°C"
        device_class: temperature
        state_class: measurement
```
> ℹ️  L'aggiunta tramite UI e quella YAML possono coesistere: i sensori creati via Opzioni verranno caricati automaticamente, mentre il blocco YAML consente di definire ulteriori sensori avanzati.
### Opzioni supportate per ogni sensore
- `register`: indirizzo della holding register (decimale o esadecimale `0x....`).
- `unit_id`: opzionale, per filtrare solo i frame Modbus di un determinato slave.
- `scale`: fattore moltiplicativo applicato al valore grezzo (default 1.0).
- `offset`: valore sommato dopo lo scaling (default 0.0).
- `precision`: numero di cifre decimali per l'arrotondamento; `null` per lasciare il valore originale.
- `state_map`: mapping numerico→stringa per ottenere uno stato testuale.
- Nella UI inserisci lo `state_map` come coppie `codice=descrizione` separate da virgole o da nuove righe.
- `unit_of_measurement`, `device_class`, `state_class`, `icon`, `force_update`, `device`: opzioni standard dei sensori Home Assistant.
### Registri IMMERGAS AUDAX già osservati
| Registro | Indirizzo | Descrizione | Note |
| -------- | --------- | ----------- | ---- |
| 1        | `0x0001`  | Temperatura esterna | Intero a 16 bit con segno, scala 0,1 °C. Ad esempio, `0xFFF6` vale −1,0 °C. |
| 3        | `0x0003`  | Temperatura ritorno | Scala 0.1°C |
| 4        | `0x0004`  | Temperatura mandata | Scala 0.1°C |
| 5        | `0x0005`  | Temperatura refrigerante sullo scambiatore | Scala 0,1 °C, confermata sul pannello |
| 11       | `0x000B`  | Temperatura batteria parte bassa | Intero con segno in decimi di grado. `0xFFFB` vale −0,5 °C. |
| 12       | `0x000C`  | Temperatura batteria parte alta | Intero con segno in decimi di grado. `0x0037` vale +5,5 °C. |
| 23       | `0x0017`  | Frequenza compressore | Frequenza effettiva, scala 0,1 Hz |
| 48       | `0x0030`  | Temperatura impianto calcolata | Scala 0.1°C |
| 63       | `0x003F`  | Stato impianto | `1=Raffreddamento`, `2=Riscaldamento`, `7=Sbrinamento`, `21=OFF`, `22=Solo circolatore` |
| 85       | `0x0055`  | Velocità circolatore | Percentuale, scala 1 |
| 401      | `0x0191` | Setpoint di riscaldamento richiesto | Scala 0.1°C |

Il profilo Audax 0.6.0 include anche aspirazione e uscita compressore (9–10), inverter e surriscaldamento (14–16), frequenze massima e richiesta (21–22), ventole (27–28), controllo acqua (51–52), ingresso ON/OFF e flussostato (101 e 105), ore PdC e versione scheda (372 e 654). I registri diagnostici, tra cui 23 e 85, si aggiornano quando il pannello li interroga. Home Assistant mostra l’ultimo campione ricevuto. [Valori verificati sul pannello](appunti.md#riscontri-fotografici-del-4-dicembre-2026)

La versione 0.7.0 porta il profilo predefinito a 70 sensori. Il registro 44 mostra la modalità richiesta dal pannello, mentre il 63 riporta lo stato della macchina. Dalla versione 0.8.0, 37 dei 43 registri grezzi hanno un nome descrittivo. La dicitura «probabile» indica le attribuzioni ancora da confermare sulla Audax. I sei indirizzi 801, 802, 807, 808, 809 e 811 mantengono il nome «Registro N (grezzo)». Tutti e 43 mostrano il valore intero da 0 a 65535. [Riscontri per indirizzo](appunti.md#identificazione-dei-43-registri-grezzi) Per esempio, un valore di 65535 corrisponde alla parola `0xFFFF`. Anche i parametri osservati nelle scritture sono sensori di sola lettura in Home Assistant. Il momento di aggiornamento segue l’opzione di conferma delle scritture.

Al riavvio dopo l’aggiornamento, Home Assistant aggiunge i nuovi registri alle installazioni da interfaccia che usano il profilo predefinito. In **Opzioni → Aggiungi i sensori predefiniti mancanti** puoi completare anche un elenco personalizzato. I sensori già configurati conservano le proprie impostazioni. Per aggiungere registri a una configurazione YAML, inseriscili nell’elenco `sensors` del file.
## Diagnostica
- Imposta il logger `custom_components.modbus_sniffer` su livello `debug` per vedere i frame riconosciuti:
```yaml
logger:
  default: warning
  logs:
    custom_components.modbus_sniffer: debug
```
- I frame non riconosciuti o i CRC errati vengono scartati;
