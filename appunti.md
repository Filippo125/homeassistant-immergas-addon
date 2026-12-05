# Registri osservati sulla Immergas Audax 12

## Cattura del 27 settembre 2025

Il file comprende 8.447 righe dalle 08:12:44 alle 10:38:58, con interruzioni. Ricomponendo i frame in ordine, tutti i 135.023 byte appartengono a 8.429 coppie richiesta-risposta con CRC valido, tutte dell’unità 11. Sono 4.971 letture FC03, 3.208 scritture singole FC06 e 250 scritture multiple FC16. Le risposte positive restituiscono o confermano valori per 41 indirizzi distinti. Altri 702 scambi riguardano un singolo indirizzo con scrittura rifiutata. I conteggi seguenti considerano ogni transazione una sola volta. [Cattura originale](packets_log.csv)

Il libretto Immergas descrive le voci del display. La tabella JBus Carrier AquaSnap Plus 30AWH, appendice 7, offre un confronto per indirizzo, scala e direzione. La corrispondenza tra i modelli resta un’ipotesi da verificare sul pannello della macchina installata. [Manuale Immergas Audax, pp. 39–41](https://webdav.immergas.com/webdav.usr/ro-guest/service.ba1811242196b1998c8d6ce2196f2a12/PdfImmergas/Libretti%20Istruzioni/LI_3.027811.pdf#page=39) · [Tabella parametri Carrier 30AWH](https://en.ahi-carrier.gr/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=64)

## I sei sensori Home Assistant della prima cattura

La riproduzione offline delle righe attraverso il parser e i metodi di ricezione UDP dell’hub restituisce, per tutti e sei gli indirizzi, l’intera sequenza di valori ottenuta dalla decodifica indipendente. La verifica riguarda i valori ricevuti dal software. Il log è privo di letture del pannello sincronizzate.

| Registro | Letture | Valori con la scala attuale | Valutazione |
| --- | ---: | --- | --- |
| 1 · `0x0001` | 706 | 14,5–18,5 °C | Temperatura esterna molto probabile. Concordano gli appunti di impianto e il parametro Carrier OAT. La cattura copre solo temperature positive. |
| 3 · `0x0003` | 711 | 15,4–30,9 °C | Ritorno molto probabile. Corrisponde all’acqua in ingresso nella tabella Carrier e si distingue dalla mandata in entrambe le modalità. |
| 4 · `0x0004` | 711 | 15,6–35,7 °C | Mandata molto probabile. Sulle letture simultanee dei due registri, abbinate all’ultimo stato letto entro 5 s, la mediana di mandata meno ritorno è +4,6 °C in stato 2 (245 campioni) e −2,5 °C in stato 1 (44 campioni). |
| 5 · `0x0005` | 699 | 11,3–27,2 °C | Temperatura refrigerante sullo scambiatore, confermata dalle foto del 4 dicembre. Nella prima configurazione il sensore si chiamava “Setpoint mandata”. Gli appunti originali riportavano circa 19,5 °C e una visualizzazione di 20 °C, senza identificazione della voce. |
| 48 · `0x0030` | 12 | 35,0 → 34,0 → 30,0 °C | Set di mandata attivo molto probabile. Tutte le letture coincidono con l’ultima scrittura a 401. Il manuale Immergas descrive la temperatura impianto calcolata come mandata richiesta al generatore. L’indirizzo decimale è 48. |
| 63 · `0x003F` | 703 | 1 × 47, 2 × 259, 21 × 326, 22 × 71 | Probabile modalità del compressore. 1 e 2 concordano con i cicli termici e con le modalità freddo e caldo del manuale Immergas. Il manuale prevede 7 per lo sbrinamento nella voce modalità, ma il codice non compare nella cattura. Le etichette attuali di 21 e 22 richiedono verifica. |

Alle 09:30:21, 09:30:35 e 09:30:53 il registro 48 vale rispettivamente 35, 34 e 30 °C. Le letture più vicine precedenti del registro 5, distanti al massimo 5 s, valgono 27,0, 27,1 e 27,1 °C. Alle 09:31:11 lo stato passa da 2 a 22, con richiesta di caldo ancora attiva, e torna a 2 alle 09:35:46. Lo stato 22 è quindi compatibile con una pausa del riscaldamento. Per 21 e 22 una tabella Riello di confronto usa i significati «richiesta di freddo soddisfatta» e «richiesta di caldo soddisfatta» per modalità affini, a indirizzi diversi. Il log Audax da solo non identifica l’attività del circolatore. [Manuale Riello NXH P, p. 80](https://www.riello.com/international/products/heat-pumps-and-chillers?action=download&id=20197106-9895d5b4932dab9b98a4e085fcc93f68#page=80)

## Altri registri per Home Assistant

Le denominazioni proposte sotto derivano dalla tabella Carrier e dalle risposte della Audax. Le scritture indicano i valori inviati dal controllore e confermati dall’unità. [Tabella Carrier](https://en.ahi-carrier.gr/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=64)

| Registro | Traffico e valore osservato | Interpretazione da verificare |
| --- | --- | --- |
| 401 · `0x0191` | 700 scritture, 300 / 340 / 350 | Setpoint acqua in riscaldamento, scala 0,1 °C. È il candidato più solido. La corrispondenza con 48 è verificata durante il riscaldamento. |
| 44 · `0x002C` | 699 scritture, 0 / 1 / 2 | Modalità richiesta dal pannello. 0 arresto, 1 freddo, 2 caldo. Alle 10:35:19 viene scritto 1 e alle 10:35:51 il registro 63 passa a 1. Comando e stato possono divergere durante la transizione. |
| 101 · `0x0065` | 697 letture, 0 / 1 | Stato dell’ingresso on/off. Passa a 1 alle 09:13:04 e alle 10:35:16, poco prima delle richieste di caldo e freddo. |
| 407 · `0x0197` | 702 scritture, sempre 120 | Probabile setpoint acqua in raffrescamento, 12,0 °C. Manca una seconda impostazione per confermarlo. |
| 102 · `0x0066` | 697 letture, sempre 0 | Candidato ingresso di selezione caldo/freddo. Rimane costante anche quando il pannello richiede un cambio di modalità. |
| 344 e 350 · `0x0158`, `0x015E` | 698 letture ciascuno, sempre 0 | Possibili codice errore inverter e primo allarme attivo, rispettivamente. Nessun esempio di allarme valorizzato. |
| 372 · `0x0174` | 12 letture, sempre 36768 | Possibile contatore ore compressore. Confrontare con il totale del pannello e con un incremento dopo ulteriore funzionamento. |
| 654 · `0x028E` | 12 letture, sempre 34 | Possibile versione software. Verificare sul pannello anche il formato (es. 3.4). |
| 202, 203, 206 · `0x00CA`, `0x00CB`, `0x00CE` | 255 e 1 su 698 letture, 65186 su 12 letture | Possibili stato di gestione ACS, richiesta dal bollitore e temperatura accumulo. Il terzo valore equivale a −35,0 °C come intero a 16 bit con segno e scala 0,1. Servono riscontro sulla presenza della sonda e confronto con la temperatura reale prima di usare questa misura. |

### Parametri di configurazione

Tutti questi valori sono scritture confermate e rimangono costanti durante la cattura. Le descrizioni sono ipotesi ricavate dai numeri di parametro Carrier, anche dove il manuale lascia vuoto il campo indirizzo JBus. [Appendice parametri Carrier](https://en.ahi-carrier.gr/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=67)

| Registri decimali | Osservazione e possibile funzione |
| --- | --- |
| 41, 321 | Profilo di occupazione (2) e abilitazione test (0). |
| 506–507, 521, 527, 573 | Possibili configurazioni delle uscite 8 e 9, tipo di interfaccia, parametro di accesso assistenza e logica della pompa aggiuntiva. |
| 581–583, 586–588 | Probabili parametri delle curve climatiche caldo e freddo. Interpretando con segno i limiti di temperatura esterna si ottengono −30 / +30 °C e +10 / +46 °C. Entrambi i selettori valgono 0xFFFF. |
| 703, 719–720 | Possibili priorità ACS, tipo di sonda accumulo e correzione della sua misura. |
| 761–764 | Possibile configurazione della comunicazione. Il valore 11 del parametro 762 coincide con l’indirizzo effettivo dell’unità in tutta la cattura. |
| 807, 809, 811 | Valori costanti 0, 1 e 8, senza identificazione affidabile. |

**Scrittura rifiutata su 406 (`0x0196`).** Tutte le 702 richieste FC06 con valore 100 ricevono l’eccezione `86 03` (valore non ammesso). Il manuale Carrier associa il parametro al setpoint ACS, con minimo 30 °C. La cattura dimostra soltanto il tentativo a 10,0 °C se si applica quella scala. Nel replay l’hub pubblica il valore della richiesta prima di conoscere l’esito. Per questo indirizzo produrrebbe 702 aggiornamenti senza alcuna conferma.

## Riscontro sul pannello

Per verificare la sonda 5, tenere aperta la voce del refrigerante sullo scambiatore e annotare ora e valore in almeno due momenti del ciclo. Per gli stati 21 e 22, confrontare nello stesso istante modalità, frequenza compressore e stato o velocità del circolatore. Per il setpoint freddo, cercare nel log la prossima variazione effettuata dal pannello e confrontarla con 407. La frequenza compressore è un ulteriore candidato a `0x0017` nella tabella Carrier (decimi di Hz). La cattura attuale non contiene letture di quell’indirizzo.

## Cattura del 4 dicembre 2026

Il secondo file `packets_log.csv`, fornito separatamente, contiene 13.272 righe dalle 11:25:11 alle 12:39:35 secondo l’orologio del log. Impronta SHA-256 `a3bf10f20907f5278ed8f94b997cfab1f81a539a8e19086d0c7972b4e66c34ac`. Tutti i 212.067 byte si ricompongono in 13.241 coppie richiesta-risposta con CRC valido sull’unità 11. Si osservano 36 indirizzi con valori letti o scritture confermate, tutti già presenti a settembre. Per i cinque sensori predefiniti interrogati, il replay del parser e dell’hub restituisce le stesse 1.116 letture per sensore della decodifica indipendente. Il sesto, 48, non viene interrogato.

| Registro | Riscontro in dicembre |
| --- | --- |
| 1 · `0x0001` | 0,5–9,0 °C. Sale da 0,5 °C alle 11:45:51 a 8,0 °C quattro secondi dopo e a 9,0 °C alle 11:46:06. La coincidenza con la fine dello sbrinamento suggerisce un effetto locale o un comportamento del controllore. Servirebbe una sonda esterna indipendente per distinguerli. |
| 3 e 4 · `0x0003–4` | Ritorno 32,0–35,1 °C e mandata 22,9–37,2 °C. Per le letture abbinate all’ultimo stato entro 5 s, la mediana di mandata meno ritorno è +2,1 °C in stato 2 (1.000 coppie) e −6,1 °C in stato 7 (39 coppie). |
| 5 · `0x0005` | 6,2–33,0 °C. Alle 11:44:29, durante il codice 7, vale 6,2 °C, mentre ritorno e mandata sono 33,7 e 25,3 °C nello stesso frame e il setpoint scritto su 401 resta a 37,0 °C. Ulteriore evidenza a favore di una misura del circuito frigorifero. La voce del pannello è stata identificata nelle foto serali. |
| 48 · `0x0030` | Nessuna lettura durante i 74 minuti. La validazione del set attivo si basa sulla cattura di settembre. Un sensore passivo basato solo su 48 non riceverebbe aggiornamenti in questo intervallo. |
| 63 · `0x003F` | Sequenza 2 → 7 → 22 → 2. Il codice 7 compare 42 volte dalle 11:43:05 alle 11:45:44. L’inversione del salto termico sostiene la mappatura “sbrinamento”. Seguono due letture di 22 alle 11:45:52 e 11:45:56 e la ripresa del 2 alle 11:45:59. La richiesta di caldo su 44 rimane 2. Il significato specifico di 22 e l’attività del circolatore restano aperti. |

Il registro 401 segue la sequenza 37 → 35 → 36 → 37 °C. I cambi iniziano alle 11:46:41, 11:47:41 e 11:48:41, dopo lo sbrinamento. Il registro 407 rimane a 120. Il registro 406 riceve 1.116 tentativi di scrittura del valore 100, tutti rifiutati con eccezione 03 e tutti riportati come aggiornamenti dall’hub nel replay. Per 206, 321, 372 e 654, oltre a 48, manca un nuovo riscontro in questa cattura.

## Potenza elettrica e termica dal bus

Nelle due catture le letture FC03 coprono complessivamente 15 indirizzi distinti dell’unità 11. Nessuna lettura identificata fornisce la potenza elettrica attiva, la potenza termica o la portata istantanea. La presenza dei dati nelle schermate diagnostiche può essere verificata registrando il traffico mentre si consulta il pannello e annotando orario, voce, unità di misura e valore visualizzato.

- **Potenza elettrica assorbita.** La tabella di confronto Carrier 30AWH riporta due contatori di energia in kWh ai registri 388 e 389 (`0x0184` e `0x0185`), rispettivamente per caldo e freddo. Entrambi sono assenti dalle letture catturate. Se osservati e validati sulla Audax, gli incrementi permetterebbero di stimare la potenza media del modo monitorato su un intervallo noto. Per ottenere la potenza istantanea dell’intera macchina serve invece identificarne la misura sul bus. [Manuale Carrier 30AWH, tabella RUNTIME2](https://ahi-carrier.ro/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=64)
- **Potenza termica resa all’acqua.** Per acqua senza glicole, la stima in kW è circa 1,16 × portata in m³/h × (mandata − ritorno) in °C. Il segno indica il verso dello scambio, anche in sbrinamento. I registri 4 e 3 forniscono le temperature. Manca una portata quantitativa in L/min o m³/h oppure una lettura diretta in kW. Il manuale Audax descrive lo stato del flussostato e la velocità del circolatore; queste grandezze da sole non determinano la portata. [Manuale Immergas Audax, pp. 40–41](https://webdav.immergas.com/webdav.usr/ro-guest/service.ba1811242196b1998c8d6ce2196f2a12/PdfImmergas/Libretti%20Istruzioni/LI_3.027811.pdf#page=40)

### Cattura del 4 dicembre 2026, dalle 13:36:58 alle 14:11:26

In `packets_log (2).csv` le 6.145 righe si ricompongono in 6.130 coppie richiesta-risposta con CRC valido, tutte dell’unità 11. Le 3.618 transazioni FC03 coprono gli stessi 11 registri letti nella precedente cattura di dicembre. Nessuna lettura interessa i candidati contatori di energia `0x0184` e `0x0185`. Non emergono nuovi indirizzi nemmeno nelle scritture.

Lo stato resta 2 (riscaldamento) in tutte le 517 letture, con setpoint richiesto di 36,0 °C. Sulle 517 coppie simultanee, la mandata varia fra 35,7 e 36,0 °C, il ritorno fra 33,5 e 33,8 °C e la differenza mediana è +2,2 °C. Per l’acqua questo equivale a circa 2,55 kW per ogni m³/h di portata effettiva. La cattura non fornisce la portata né una misura identificata dell’assorbimento elettrico.

### Estensione del 4 dicembre 2026 fino alle 17:48:20

`packets_log (3).csv` inizia con una copia byte per byte di `packets_log (2).csv`. Le 38.729 righe aggiuntive, dalle 14:11:27 alle 17:48:20, contengono 38.635 coppie richiesta-risposta dell’unità 11 con CRC valido. Le 22.849 letture FC03 coprono 39 indirizzi, di cui 24 mai letti nelle catture analizzate in precedenza. Gli indirizzi nuovi, in decimale, sono 8–12, 14–16, 21–23, 27–28, 45, 51–52, 64, 85, 91, 105–106, 801–802 e 808.

| Registro | Osservazione sul bus (orari del file) | Interpretazione da verificare sul pannello |
| --- | --- | --- |
| 11 · `0x000B` | Quattro letture fra le 17:46:47 e le 17:46:58, tutte `0xFFFB` (−0,5 °C). | Temperatura batteria esterna, parte bassa (P011, TE). |
| 12 · `0x000C` | Negli stessi quattro frame, sempre `0x0037` (+5,5 °C). | Temperatura batteria esterna, parte alta (P012, TL). |
| 21, 22 · `0x0015–16` | 17:47:20–17:47:32. Il primo resta a 600, il secondo passa da 405 a 477. | Possibili frequenze massima e richiesta del compressore. Con la scala Carrier di 0,1 Hz sarebbero 60,0 Hz e 40,5–47,7 Hz. |
| 23 · `0x0017` | 17:46:47–17:46:59. Quattro campioni grezzi, 0 → 18 → 18 → 53, durante la transizione del registro 63 da 22 a 2. | Possibile frequenza effettiva del compressore. Frequenza e assorbimento in kW sono grandezze distinte. |
| 85 · `0x0055` | Cinque letture fra le 17:47:21 e le 17:47:34, tutte a 100. | Probabile velocità percentuale del circolatore. |
| 105 · `0x0069` | Quattro letture fra le 17:47:03 e le 17:47:16, tutte a 1. | Probabile contatto del flussostato. Il valore indica uno stato binario. |

Il manuale Immergas descrive le voci del pannello. Indirizzi e scale della tabella sopra derivano dal confronto con il Carrier 30AWH. I candidati contatori energetici 388 e 389 restano assenti. Nei nuovi dati manca sia una misura identificata di potenza elettrica attiva sia una portata volumetrica che permetta di calcolare la potenza termica con mandata e ritorno. [Menu diagnostici Immergas Audax](https://webdav.immergas.com/webdav.usr/ro-guest/service.ba1811242196b1998c8d6ce2196f2a12/PdfImmergas/Schede%20Tecniche/ST_3.027810.pdf#page=17) · [Tabella Carrier 30AWH](https://ahi-carrier.ro/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=62)

Compare inoltre una temperatura esterna negativa. Il minimo del registro 1 è 0xFFEC, pari a −2,0 °C come intero a 16 bit con segno e scala 0,1. La versione 0.3.0 del sensore applica la scala al valore senza segno e per quel campione calcola 6.551,6 °C.

La versione 0.3.1 interpreta con segno le parole dei sensori di temperatura Audax prima di applicare scala e offset. Il pannello mostrava −1 °C secondo l’osservazione dell’utente. Il registro 1 restituisce esattamente −1,0 °C (`0xFFF6`) in 36 campioni, con la prima lettura alle 17:26:34 e l’ultima alle 17:37:48. Il minimo di −2,0 °C compare in 31 campioni fra le 17:28:03 e le 17:30:02. L’ultima lettura, alle 17:48:18, è −0,5 °C (`0xFFFB`). Gli orari sono quelli del CSV. L’osservazione sul pannello non ha un orario associato.

## Riscontri fotografici del 4 dicembre 2026

Le 24 foto da `IMG_1831.HEIC` a `IMG_1854.HEIC` coprono le 19:21:19–19:23:33 italiane. La sequenza dei menu e delle risposte FC03 dell’unità 11 coincide aggiungendo un’ora agli orari di `packets_log (4).csv`. Gli orari qui sotto sono quelli delle foto. Gli indirizzi sono decimali e i valori del bus sono espressi dopo l’applicazione della scala.

| Registro | Voce sul pannello | Bus e riscontro fotografico |
| --- | --- | --- |
| 1, 3, 4 | Esterna, ritorno, mandata | Alle 19:21:31 il bus indica −0,5, 33,6 e 36,9 °C. Il pannello arrotonda a −1, 34 e 37 °C (1833). |
| 5 | Temperatura refrigerante sullo scambiatore | 29,1 °C alle 19:22:52 e 29 °C sul pannello un secondo dopo (1845). Nello stesso secondo il set attivo su 48 vale ancora 38,0 °C. |
| 48, 401 | Temperatura impianto calcolata e setpoint di riscaldamento richiesto | Il pannello mostra 38 °C (1833, 1844). Alle 19:22:56 il controllore scrive 37,0 °C su 401 e legge 37,0 °C su 48. |
| 9, 10 | Aspirazione e uscita compressore | −1,5 e 91,0 °C sul bus, −2 e 91 °C sul pannello (1844). |
| 11, 12 | Batteria bassa e alta | −5,5 e +2,0 °C sul bus, −6 e +2 °C sul pannello (1845–1846). |
| 14, 15, 16 | Temperatura inverter, surriscaldamento e surriscaldamento target | 22,0, 4,0 e 0,0 °C dopo l’aggiornamento della pagina (1851). I registri 15 e 16 esprimono differenze di temperatura. |
| 21, 22, 23 | Frequenza massima, richiesta ed effettiva del compressore | 60,0 e 56,4 Hz in «Info ausiliarie» (1851), 59,9 Hz in «Parametri di lavoro» (1846). Scala 0,1 Hz per tutti e tre. |
| 27, 28, 85 | Ventola superiore, ventola inferiore e circolatore | 780, 820 e 100% (1852–1853). Il pannello riporta le velocità delle ventole senza unità. |
| 51, 52 | Punto di controllo acqua e temperatura acqua di controllo | 37,0 e 37,6 °C sia sul pannello sia sul bus alle 19:23:29 (1853). |
| 101, 105 | Ingresso ON/OFF e flussostato | Entrambi a 1 con i due stati «On» sul pannello (1848). |
| 372, 654 | Ore di funzionamento PdC e versione software scheda | 129 h e versione 34 sul bus e sul pannello (1834). La versione 1.04 sulla riga successiva riguarda il display. |

**Aggiornamento delle diagnosi.** Alle 19:23:17 la pagina appena aperta mostra ancora inverter a 16 °C e frequenza richiesta di 47,7 Hz (1850), valori dell’interrogazione delle 18:47 italiane. Le risposte delle 19:23:18 riportano 22 °C e 56,4 Hz, visibili alle 19:23:20 (1851). Lo stesso ritardo spiega i 40 °C in uscita compressore all’apertura di «Parametri di lavoro» (1843) e i 91 °C dopo l’aggiornamento (1844). Per i registri diagnostici lo sniffer riceve campioni quando il pannello interroga la pagina. Tra due visite Home Assistant conserva l’ultimo valore ricevuto.

**Potenza.** Il 75% è un parametro di configurazione (1836) e i 12 kW sono la taglia dell’unità (1854). Alle 19:23:20 si misurano 37,6 °C in mandata e 34,1 °C al ritorno, con ΔT di 3,5 °C. Per calcolare la potenza termica manca la portata volumetrica. Il flussostato e la percentuale del circolatore descrivono presenza di flusso e velocità. La potenza elettrica istantanea resta da identificare.

### Potenza elettrica misurata con la pinza

Lo storico Home Assistant `history (4).csv` contiene 645 stati del canale `sensor.0xa4c1382cd161064c_power_b`. I timestamp con suffisso `Z` sono in UTC. La tabella usa l’ora italiana del 4 dicembre (UTC+1). L’esportazione contiene solo entità, stato e orario. Per il confronto si assume che gli stati numerici della pinza siano espressi in watt. Nell’intervallo delle foto gli 11 campioni vanno da 3.571,4 a 3.835,2 W.

| Foto e ora italiana | Lettura del pannello o del bus | Campione della pinza più vicino | Distanza dalla foto |
| --- | --- | --- | --- |
| 1846 · 19:22:59 | Frequenza effettiva 59,9 Hz sul pannello | 3.804,5 W alle 19:22:55,157 | 3,8 s prima |
| 1851 · 19:23:20 | Frequenza richiesta 56,4 Hz sul pannello. Mandata e ritorno sul bus 37,6 e 34,1 °C | 3.805,7 W alle 19:23:17,107 | 2,9 s prima |
| 1853 · 19:23:29 | Circolatore 100%, ventole 780 e 820 sul pannello | 3.571,4 W alle 19:23:28,092 | 0,9 s prima |

Dopo l’ultima foto, la pinza passa da 3.566,2 W alle 19:23:39,967 a 464,2 W alle 19:23:50,068. Il registro 63 passa da 2 a 21 alle 19:23:52 e a 22 alle 19:23:59. Alle 19:24:01 la pinza misura 404,1 W. Alla ripresa, il registro torna a 2 alle 19:26:39 e la potenza sale da 647,4 W alle 19:26:34,766 a 1.627 W alle 19:26:56,724. La sequenza associa il codice 22 a una fase di basso assorbimento in questo ciclo. Per attribuire i circa 400 W ai singoli carichi servirebbero misure separate.

### Confronto con l’intero storico della pinza del 4 dicembre

Tra le 19:00:00 e le 20:58:26 italiane, `history (4).csv` contiene 645 campioni. Il log Modbus arriva alle 20:51:45 e copre 608 campioni (94,3%). I 37 successivi dispongono della sola misura della pinza. Nell’intervallo comune l’assorbimento va da 247,7 a 4.455,5 W, assumendo i watt come unità del canale B. Nel confronto si usa, per ogni campione e per ciascun registro, la risposta temporalmente più vicina entro 5 s. Ogni campione conta una volta per registro. I valori delle pagine diagnostiche scadono ai fini del confronto dopo questa finestra.

Nell’intervallo comune si contano 19.928 transazioni richiesta-risposta con CRC valido. Le 11.818 letture FC03 coprono 44 indirizzi. Di questi, 35 restituiscono sempre lo stesso valore. Fra i nove variabili, solo esterna (1), ritorno (3), mandata (4), refrigerante (5) e stato (63) hanno letture distribuite lungo l’intervallo. Gli altri quattro sono surriscaldamento (15), set attivo (48), temperatura acqua di controllo (52) e flussostato (105). Le scritture confermate coprono altri 26 indirizzi. Solo il parametro 321 e il setpoint 401 cambiano. I 1.664 tentativi rifiutati sul registro 406 sono esclusi. I candidati contatori energetici 388 e 389 sono assenti.

| Stato letto su 63 | Campioni della pinza abbinati | Mediana | Minimo–massimo |
| --- | ---: | ---: | ---: |
| 2 · riscaldamento | 544 | 3.411 W | 248–3.845 W |
| 7 · sbrinamento | 45 | 2.530 W | 381–4.456 W |
| 21 | 1 | 464 W | 464 W |
| 22 | 17 | 403 W | 401–647 W |

Le righe sommano a 607. Per un campione manca una lettura di 63 entro 5 s. Le mediane descrivono i campioni osservati e comprendono le transizioni. Il picco di 4.455,5 W cade alle 19:54:34,785, durante uno dei tre sbrinamenti.

**Verifica di una stima indiretta.** Alle 19:14:30 e alle 20:43:50 il bus riporta le stesse temperature nello stesso frame, 34,3 °C in mandata e 31,8 °C al ritorno, con stato 2. I campioni della pinza distano meno di 2 s dai rispettivi frame e valgono 3.641,5 e 1.891,3 W. Una stima lineare basata sul solo ΔT, calibrata sulla prima metà temporale e verificata sulla seconda, ha un errore assoluto medio di 825 W. Il registro 23 fornisce solo sei letture tra le 19:22:44 e le 19:23:02, tutte a 59,9 Hz. In quei 18 secondi la pinza misura circa 3,80 kW. Per verificare una relazione Hz–W servono campioni sincronizzati a più frequenze e in più modalità.

Nessun registro osservato fornisce una misura identificabile della potenza elettrica assorbita o una conversione in watt validata sullo storico. La pinza resta la fonte di misura per Home Assistant.

## Identificazione dei 43 registri grezzi

Il profilo 0.8.0 assegna un nome a 37 dei 43 registri introdotti come grezzi. Il valore esposto in Home Assistant è ancora la parola originale a 16 bit senza segno. Le conversioni sotto servono a confrontarla con il display. Il libretto della Audax descrive le voci e i valori del pannello. La tabella di un modello affine, Carrier 30AWH, permette di confrontare le funzioni per indirizzo. Dove si dispone solo di questa analogia, o il codice osservato ammette più interpretazioni, il nome in Home Assistant riporta «probabile». [Libretto Immergas Audax, pp. 39–41](https://webdav.immergas.com/webdav.usr/ro-guest/service.ba1811242196b1998c8d6ce2196f2a12/PdfImmergas/Libretti%20Istruzioni/LI_3.027811.pdf#page=39) · [Carrier 30AWH, §7.1, pp. 62–67](https://ahi-carrier.gr/wp-content/uploads/2021/05/IOM_30AWH_HO.pdf#page=62)

### Voci riscontrate sulla macchina

Gli orari sono italiani. Il CSV riporta le letture un’ora prima. I numeri delle foto identificano i file IMG della sequenza del 4 dicembre.

| Registro | Nome e valore grezzo | Riscontro |
| --- | --- | --- |
| 8 | Temperatura di saturazione in aspirazione · 65136 | Nel blocco 8–12 della pagina «Parametri di lavoro», Carrier associa 8 alla saturazione e 9 all’aspirazione. La foto 1845 mostra rispettivamente trattini e −2 °C. Il primo valore corrisponderebbe a −40,0 °C con segno e scala 0,1. La foto indica un dato indisponibile. |
| 45 | Modalità effettiva del sistema · 2 | La foto 1846 mostra modalità 2. La pagina interroga 45 insieme alla frequenza 23. La tabella Carrier distingue richiesta (44), modalità sistema (45) e modalità compressore (63). |
| 91, 202 | Stato integrazione e stato sanitario · entrambi 255 | La foto 1847 mostra −1 per entrambe le funzioni disabilitate. Il byte basso vale 0xFF. I due indirizzi si distinguono grazie ai gruppi Carrier dedicati all’integrazione e al sanitario. |
| 102, 203 | Ingresso caldo/freddo · 0; richiesta sanitario · 1 | La foto 1848 mostra 0 e On. La tabella Carrier assegna agli stessi indirizzi l’ingresso di selezione e la richiesta dal bollitore. Quest’ultima indica lo stato del segnale anche quando il sanitario è disabilitato. |
| 206 | Temperatura accumulo sanitario · 65186 | La pagina «Informazioni» interroga il registro. La foto 1834 mostra trattini alla voce sanitario e la 1836 mostra il servizio disabilitato. La tabella Carrier identifica la sonda. Il grezzo equivarrebbe a −35,0 °C e in questa cattura non fornisce una misura valida dell’accumulo. |
| 344, 350 | Anomalia inverter e primo allarme attivo · entrambi 0 | Foto 1849, entrambi i codici a zero. La distinzione fra i due indirizzi viene dalla tabella Carrier. Manca un esempio di guasto attivo. |
| 381, 601 | Richiesta azzeramento contatore PdC · 0; tipo di integrazione elettrica · 0 | Nella pagina «Integrazione» della foto 1842 compaiono «Reset cont. PdC: No» e «Integrazione elettrica: Nessuna». Le funzioni Carrier di azzeramento e selezione dell’integrazione permettono di distinguerle. |
| 514, 602, 604 | Temperatura minima di integrazione · 65336; attesa integrazione riscaldamento · 30; temperatura integrazione contemporanea · 65466 | I tre registri vengono letti fra le 19:22:37 e le 19:22:39, subito dopo l’apertura del menu nella foto 1842. Le due parole con segno valgono −200 e −70, cioè −20 e −7 °C in decimi di grado. L’attesa è di 30 min. |
| 762 | Indirizzo unità JBus · 11 | Il valore coincide con l’indirizzo dell’unità che risponde nei frame. Anche la tabella Carrier riporta questa funzione a 0x02FA. |

### Attribuzioni probabili

| Registro | Funzione candidata | Evidenza e limite |
| --- | --- | --- |
| 41, 321 | Profilo di occupazione e abilitazione test rapido | Carrier associa 41 al profilo e 321 al test. Il primo vale 2 e il secondo assume 0 e 1 nel log serale. Le foto non mostrano un cambio controllato. |
| 64 | Codice di stato del sistema | 0 nel menu «Stato», coerente con la foto 1847. Il manuale Audax descrive i codici di stato operativo; Carrier denomina 64 forzatura della capacità. Servirebbe un codice diverso da zero fotografato nella stessa pagina. |
| 106 | Stato ingresso digitale DI5 | Carrier indica il quinto ingresso configurabile. La foto 1848 mostra l’ingresso riduzione Off e il registro vale 0. Carrier prevede anche un altro indirizzo per lo stato logico di riduzione, quindi resta aperta l’assegnazione fisica su questa Audax. |
| 407 | Setpoint acqua in raffrescamento della scheda | 120 equivale a 12 °C secondo la tabella Carrier. La foto 1832 mostra 8 °C per il set di zona e la 1840 mostra 12 °C per il massimo. La macchina era in riscaldamento. |
| 506, 507, 521, 527, 573 | Funzione uscite digitali DO8 e DO9, tipo interfaccia utente, codice accesso assistenza, logica pompa aggiuntiva | Le scritture sono confermate. DO8 e DO9 valgono 2 e 11, il tipo interfaccia 0 e la logica pompa 1. I nomi derivano dai numeri di parametro Carrier, che per queste righe lascia vuota la colonna indirizzo JBus. Manca una pagina Audax che mostri ogni voce. |
| 581–583, 586–588 | Selettore curva e limiti esterni minimo/massimo della scheda, rispettivamente per caldo e freddo | I selettori valgono 65535. Applicando il formato Carrier, gli estremi sono −30/+30 °C e +10/+46 °C. Le foto 1839 e 1840 mostrano −5/+20 °C e +20/+35 °C per le curve di zona. L’associazione proposta riguarda la scheda. |
| 703, 719, 720 | Priorità ACS, tipo sonda accumulo e correzione della sonda | Scritture 1, 1 e 50, compatibili con i parametri Carrier. Nella foto 1836 il sanitario è disabilitato. Manca una verifica con bollitore in servizio. |
| 761, 763, 764 | Abilitazione controllo JBus, codice velocità seriale e codice formato seriale | Nel blocco 761–764 si leggono dalle scritture 1, 11, 0, 3. La foto 1838 riporta controllo PdC abilitato, 9600 baud, nessuna parità e due bit di stop. L'indirizzo 762 trova riscontro nei frame; per gli altri tre manca una seconda configurazione che verifichi la codifica. |

### Registri con nome generico

Alla foto 1854 il pannello mostra tipo reversibile, taglia 12 kW e alimentazione 230 V. In quello stesso secondo si leggono 801 = 2, 802 = 11 e 808 = 0. Il gruppo è associabile alla pagina della scheda. Il libretto elenca le tre voci senza collegare i codici ai singoli indirizzi. I registri 807, 809 e 811 sono invece scritti rispettivamente a 0, 1 e 8 anche durante altre pagine. Nessuno dei sei dispone di un’associazione individuale sufficientemente verificata.
