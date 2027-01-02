# AX25Chat - een Pi opzetten

Met deze procedure zet je een Raspberry Pi (Zero 2W of 4) op als AX25Chat-station: een eigen
wifi-hotspot, Direwolf als modem en je set via USB. Daarna open je op je telefoon of laptop
**http://10.42.0.1**.

Wat je nodig hebt:

- Raspberry Pi Zero 2W (onderweg) of Pi 4 (shack), met voeding en een SD-kaart van minstens 16 GB
- een set met USB-aansluiting: IC-9700, IC-7300, FT-818 met SCU-17, of een set met een DigiRig
  (bijv. GM-340, UV-5R of Yaesu FTM-200D)
- voor de eerste installatie: internet via wifi of netwerkkabel
- de juiste **USB-kabel** tussen set (of DigiRig/SignaLink) en Pi: zie [Kabels](#kabels)

## Stap 1 - SD-kaart maken

1. Start de **Raspberry Pi Imager** op je pc.
2. Kies je Pi en **Raspberry Pi OS Lite (64-bit)**.
3. Bij *OS-instellingen bewerken*:
   - een gebruikersnaam en wachtwoord (bijv. `ax25chat`)
   - **SSH aan**
   - je thuis-wifi (voor de installatie)
   - tijdzone **Europe/Amsterdam**, toetsenbord **us**
4. Schrijf de kaart en zet hem in de Pi.

## Stap 2 - Aansluiten en opstarten

1. Sluit de set aan via USB, met de kabel uit [Kabels](#kabels) (bij een DigiRig: de DigiRig aan de Pi en de kabel van de DigiRig naar de set).
2. Zet de set aan en start de Pi. De eerste start duurt een paar minuten.
3. Log in vanaf je pc: `ssh ax25chat@<naam>.local` (of zoek het adres op in je router).

## Stap 3 - Installeren

Typ op de Pi:

```bash
bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installeer.sh)
```

De installatie vraagt:

- je **roepnaam met SSID** (bijv. `PD3PAM-7`)
- een **wachtwoord voor de hotspot** (Enter = de Pi kiest er een; schrijf het op)
- een **wachtwoord voor de beheerpagina** (gebruiker `beheer`, tabbladen Radio en Status)

Herstart daarna: `sudo reboot`. Na de herstart staat de hotspot **AX25Chat-&lt;roepnaam&gt;** aan;
de Pi zit dan niet meer op je thuis-wifi.

## Stap 4 - Instellen via de webpagina

1. Verbind je telefoon of laptop met de wifi **AX25Chat-&lt;roepnaam&gt;**. Android meldt "geen internet":
   kies *Verbonden blijven*.
2. Open **http://10.42.0.1** en ga naar het tabblad **Radio** (gebruiker `beheer`).
3. **Station**: controleer je roepnaam en kies de frequentie uit de lijst: de voorkeuzelijst (2 m, 70 cm en HF, zie
   [Voorkeuzelijst](#voorkeuzelijst-bekende-packetfrequenties)) en je eigen Mijn frequenties. Heeft de set geen
   CAT (DigiRig), of gebruik je een frequentie die nergens in de lijst staat? Kies *Zelf instellen op de set*.
   **Mode** (alleen met CAT): *Automatisch* zet de set in FM-D (op HF in USB-D). Kies je een frequentie met een eigen
   mode (uit Mijn frequenties of de voorkeuzelijst), dan geldt die mode en doet deze keuzelijst niet mee. Packet met 1200 baud op 2 m is
   FM-D; kies USB-D alleen als het tegenstation SSB-packet gebruikt. Op een **FT-817/818/857/897** heet FM-D
   **PKT**: AX25Chat zet de set dan in PKT, nooit in gewone FM (dan komt het geluid niet van de datapoort). Draait
   iemand aan de set, dan zet de Pi frequentie en mode binnen een minuut terug.
   **Mijn frequenties**: voeg frequenties van stations, bakens en BBS'en bij jou in de buurt toe, elk met mode en
   snelheid (bijv. 144,775 USB-D, of 438,175 FM-D 9600 baud). Ze staan daarna in de lijst bij Station. Met
   Mode en Modem op *Automatisch* neemt de Pi de mode en snelheid van die frequentie over. 9600 baud werkt alleen
   met een set die daarvoor een aansluiting heeft; HF alleen met een HF-set (IC-7300, FT-818).
   Staat een frequentie zowel in de voorkeuzelijst als bij Mijn frequenties, dan gelden mode, snelheid en naam van
   Mijn frequenties.
4. **Zoek mijn set**. Lees eerst de oranje waarschuwing (antenne of dummyload). De menu-instellingen voor jouw set
   (bij een Icom bijv. *USB SEND* = OFF) staan na het zoeken bij het voorstel, onder *Instellingen op de set*. De Pi toont
   wat hij gevonden heeft. Geef de set een naam (bijv. *UV-5R onderweg*) en tik op **Gebruiken en bewaren**.
   Wordt je set niet (goed) gevonden? Stuur het **zoeklog** naar de maker, zie
   [Zoeklog](#zoeklog-als-je-set-niet-gevonden-wordt).
5. **Luistertest**: open de ruisonderdrukking (squelch) van de set en tik op *Luistertest*.
   Het advies zegt of het ontvangstniveau te zacht, goed of overstuurd is, en waar je het regelt; zie
   [Ontvangstniveau afstellen](#ontvangstniveau-afstellen-luistertest).
6. **Testuitzending**: tik op *Opslaan + testuitzending*. De set moet kort gaan zenden. Luister op een
   tweede ontvanger: schoon packet-geluid, niet vervormd. Pas het zendniveau aan en test opnieuw.
7. Optioneel: **APRS-baken** (je positie op de kaart), zie [APRS-baken](#aprs-baken-je-positie-op-de-kaart).

### Voorkeuzelijst (bekende packetfrequenties)

In de lijst bij Station staan altijd een aantal bekende packetfrequenties, met de mode en snelheid die er gebruikt
worden. Zo hoef je ze niet zelf in te tikken:

| Groep | Frequentie (dial) | Mode | Baud | Waarvoor |
|---|---|---|---|---|
| 2 m | 144,800 | automatisch (FM-D) | 1200 | APRS |
| 2 m | 144,850 - 144,950 (12,5 kHz-stappen) | automatisch (FM-D) | automatisch (1200) | packet in Nederland; 144,900 is de standaard |
| 70 cm | 438,175 | FM-D | 9600 | 9600 baud packet (alleen sets met een 9k6-aansluiting) |
| HF | 14,1025 | USB-D | 300 | 20 m packet (getest door PD3PAM met het station op 14,103) |
| HF | 10,1476 | USB-D | 300 | 30 m HF-APRS, de bekendste HF-APRS-frequentie |
| HF | 7,0476 | USB-D | 300 | 40 m packet (Europa; weinig verkeer) |
| HF | 3,6103 | USB-D | 300 | 80 m packet (vooral Duitsland) |
| CB 27 MHz | 27,235 (kanaal 24) | FM-D | 1200 | CB-packet, **alleen luisteren** (zie hieronder) |
| CB 27 MHz | 27,245 (kanaal 25) | FM-D | 1200 | CB-packet, **alleen luisteren** |
| CB 27 MHz | 27,395 (kanaal 39) | FM-D | 1200 | CB-packet, **alleen luisteren** |

De HF-waarden zijn **dial**-frequenties voor USB-D met de tonen 1600/1800 Hz: het signaal zelf ligt 1,7 kHz hoger
(10,1476 → 10,1493). Ze komen uit lijsten van G6GVI, M1GEO en SA7SKY (nagezocht 27-11-2026); op 20 m en 40 m
noemen die lijsten niet allemaal precies dezelfde waarde. Zie het daarom als een richtwaarde:

- **Op HF eenmalig afstemmen.** Hoor je packet maar komt er niets in de Monitor, schuif dan de dial bij tot de tonen
  rond 1600/1800 Hz staan (zie *Afstemmen bij 300 baud* bij de IC-7300). Dankzij de 9 decoders van Direwolf mag je
  ongeveer 120 Hz naast zitten. Heb je de goede dial gevonden, zet hem dan bij **Mijn frequenties**: die gaat voor
  de voorkeuzelijst en klopt daarna altijd.
- **Op 2 m en 70 cm (FM)** hoef je niets te checken: daar klopt de frequentie meteen.

#### CB 27 MHz: alleen luisteren

Ook op de CB-band (11 m, 27 MHz) wordt packet gebruikt, op FM met 1200 baud. Kanaal 24 (27,235) en kanaal 39
(27,395) worden genoemd als packetkanalen; in Duitsland zijn kanaal 24 en 25 (27,245) de bekende datakanalen
(nagezocht 29-11-2026). Daarom staan ze in de voorkeuzelijst, in een eigen groep **CB 27 MHz (alleen luisteren)**.

**Zenden op CB doet AX25Chat niet.** In Nederland mag je op CB alleen zenden met een goedgekeurde CB-set, en niet
met een amateurset zoals de IC-7300 of IC-9700. Je amateurroepnaam hoort op CB ook niet thuis. Luisteren mag wel.
Staat Station op een CB-frequentie, dan:

- staat in de balk bovenaan (en in de kop van de app) **luisteren** achter frequentie · mode · baud;
- komen alle pakketten die je hoort gewoon in de **Monitor** en op de **Kaart**;
- weigert AX25Chat alles wat zendt: een chatbericht of CQ, een ack op een APRS-bericht, verbinden met een BBS en de
  testuitzending. Je krijgt dan de melding dat je een amateurfrequentie moet kiezen om te zenden;
- gaat het APRS-baken alleen de lucht in als het met CAT even naar zijn eigen amateurfrequentie kan (144,800 of
  10,1476). Op 27 MHz zelf zendt het baken nooit.

Om op CB te luisteren met de IC-7300: kies bij Station een CB-kanaal; de set gaat met CAT naar die frequentie in
FM-D en Direwolf luistert op 1200 baud. De IC-9700 kan niet op 27 MHz. Andere CB-kanalen kun je zelf
toevoegen in `voorkeuze.json` of bij **Mijn frequenties**: AX25Chat neemt naast de amateurbanden de CB-kanalen 1 t/m
40 aan (26,965 - 27,405). De Duitse kanalen 41 t/m 80 (26,565 - 26,955) kan dat niet: die zijn in Nederland niet
voor CB vrijgegeven.

Heb je AX25Chat al eerder gebruikt? Dan staat er al een eigen `voorkeuze.json` en zie je de CB-groep pas na
**Terug naar standaard**, of als je de regels zelf toevoegt (zie hieronder).

**Zelf aanpassen.** De voorkeuzelijst staat in het bestand `voorkeuze.json` in de map met instellingen:

| Waar | Pad |
|---|---|
| Pi | `~/ax25chat/voorkeuze.json` |
| Linux-PC | `~/.local/share/ax25chat/voorkeuze.json` |
| Windows | `%APPDATA%\AX25Chat\voorkeuze.json` |

Je kunt hem op twee manieren aanpassen:

1. Op de webpagina: tabblad **Radio → Mijn frequenties → Voorkeuzelijst**. Daar staat het bestand in een tekstvak.
   Pas het aan en tik op **Opslaan**. Is de tekst geen geldige JSON (een komma of aanhalingsteken vergeten), dan
   wordt er niets opgeslagen en zegt de pagina wat er mis is. Een regel met een foute frequentie, mode of
   snelheid wordt overgeslagen en gemeld; de rest geldt wel. **Terug naar standaard** zet de lijst van AX25Chat terug.
2. Met een teksteditor (op de Pi via ssh: `nano ~/ax25chat/voorkeuze.json`). Laad daarna het tabblad Radio opnieuw.
   Is het bestand stuk, dan gebruikt AX25Chat de standaardlijst en staat de fout in rood onder Voorkeuzelijst.
   Gooi je het bestand weg, dan zet AX25Chat de standaardlijst er weer neer.

Elke frequentie staat op één regel, in een groep (de kopjes in de keuzelijst bij Station):

```json
{"naam": "HF (300 baud, USB-D)", "frequenties": [
  {"mhz": "14,1025", "mode": "USB-D", "baud": "300", "naam": "20 m packet"},
  {"mhz": "10,1476", "mode": "USB-D", "baud": "300", "naam": "30 m HF-APRS"}
]}
```

- `mhz`: met een komma of punt, hoogstens 4 cijfers achter de komma, en in een amateurband (160 m t/m 70 cm) of
  in de CB-band 26,965 - 27,405 (alleen luisteren).
- `mode`: `FM-D`, `USB-D`, `LSB-D`, `FM`, of leeg (`""`) voor automatisch (FM-D, op HF USB-D).
- `baud`: `300`, `1200`, `9600`, of leeg voor automatisch (HF 300, anders 1200).
- `naam`: optioneel, komt achter de frequentie in de lijst.

144,800 (APRS) blijft altijd in de lijst, ook als je hem weghaalt: het APRS-baken heeft hem nodig. Een andere
frequentie in deze lijst met de naam *APRS* verandert het baken **niet**. Woon je buiten Europa, vul dan bij
**Radio → APRS-baken → APRS-frequentie op 2 m** je eigen APRS-frequentie in; die blijft dan altijd in de lijst (zie
[Andere APRS-frequentie](#andere-aprs-frequentie-buiten-europa)). Bijwerken van
AX25Chat laat je eigen `voorkeuze.json` staan; nieuwe standaardfrequenties krijg je dan pas na **Terug naar standaard**.
Haal je een frequentie weg die nu bij Station gekozen is, dan meldt Station dat en kies je een andere.

### De webpagina gebruiken: menu, meldingen en laden

- **Menu**: tik in de balk op **Radio**, **Set** of **Status**. Er klapt een lijstje open met de onderdelen van die
  pagina (Radio: Station, Mijn frequenties, APRS-baken, Tekstbaken, Kaart; Set: In 5 stappen, Huidige set, Zoek mijn
  set, Setprofielen, Mijn sets, Luistertest, Testuitzending, Handmatig instellen, PTT testen; Status: Diensten, Wifi-hotspot,
  Bijwerken, Log van Direwolf, Raspberry Pi). Alles over de set zelf staat sinds win-v0.37 op een eigen tabblad
  **Set**, zodat Radio sneller opent. Oude links (bijv. `/radio#zoek`) springen vanzelf naar Set. Tik op een onderdeel en de pagina springt er meteen naartoe. Tik ergens anders of druk op Esc om
  het lijstje te sluiten. Dit werkt op de PC en op de telefoon (op de telefoon is het lijstje schermbreed).
- **Frequentie in de balk**: rechtsboven in de blauwe balk staat op elke pagina de frequentie, mode en snelheid
  waar AX25Chat nu op staat, bijv. **144,925 MHz · FM-D · 1200 baud** (op een smal telefoonscherm korter:
  *144,925 · FM-D · 1200 Bd*). Zo zie je ook als je op afstand werkt meteen waar je zit, zonder naar Status te gaan.
  Wissel je van frequentie (bij Station, in de app, of via een BBS uit je lijst), dan past de balk zich binnen een
  paar seconden vanzelf aan, ook in een ander venster of op een andere telefoon. Het is de frequentie die je hebt
  gekozen: met CAT zet AX25Chat de set daar ook op (het korte uitstapje van het baken naar 144,800 zie je niet).
  Zonder CAT is het de frequentie die je zelf op de set moet zetten; bij *Zelf instellen op de set* staat er
  *freq. op de set* met alleen de snelheid. De snelheid is die van Direwolf (Modem bij de set, of automatisch die
  van de frequentie). Wil je zien wat de set echt doet (S-meter, vermogen), kijk dan bij Status of op het tabblad Set.
- **Frequentie kiezen vanuit de balk** (alleen op de PC, Linux en Windows; op de Pi wissel je met de app of via
  Radio → Station): klik op de frequentie rechtsboven in de balk (het pijltje ▾ laat
  zien dat het kan). Er klapt een lijst open, net als de keuzelijst bij Radio → Station: bovenaan **Mijn frequenties**,
  daaronder de voorkeuzelijst (2 m, 70 cm, HF, CB) en onderaan *Zelf instellen op de set* en *Frequenties
  beheren…* (dat brengt je naar Radio → Mijn frequenties). Kies je een frequentie, dan wisselt AX25Chat meteen, zonder
  Opslaan en zonder je pagina te verlaten: je blijft dus gewoon in de chat. Het gaat precies zoals bij Station →
  Opslaan: met CAT zet AX25Chat de set op de nieuwe frequentie en mode, Direwolf krijgt de juiste snelheid
  (bijv. 300 baud op HF, 9600 op 438,175) en de balk past zich aan. De mode volgt altijd de gekozen frequentie: een keuze in
  de balk zet *Mode* bij Station op *Automatisch*. Heeft de frequentie een eigen mode (bijv. *438,175 · FM-D*), dan
  wordt het die; zonder eigen mode volgt hij de band (2 m en 70 cm FM-D, HF USB-D). Je hoeft dus geen extra regel
  *144,925 · FM-D* te maken. Wil je op een frequentie toch een andere mode, geef hem dan die mode bij Mijn frequenties. Bovenaan de pagina komt een korte melding:
  - groen *Gewisseld naar 144,775 · FM-D · 1200 Bd.* (met CAT; verdwijnt na een paar seconden);
  - oranje *Opgeslagen … Je set heeft geen CAT: zet hem zelf op deze frequentie.* (zonder CAT moet je zelf aan de
    knop draaien);
  - oranje bij een CB-kanaal: AX25Chat luistert alleen en zendt daar niet.

  AX25Chat weigert te wisselen (rode melding, de balk blijft op de oude frequentie) als je **verbonden bent met een BBS
  of node** (verbreek eerst op het tabblad BBS, anders valt de verbinding weg) of als het **APRS-baken net zendt**
  (probeer het over een paar seconden opnieuw). Voeg je een frequentie toe bij Mijn frequenties, dan staat hij na het verversen van de pagina ook in de
  lijst in de balk.
- **Over…** (rechts in de balk) opent een venstertje met de naam en versie van AX25Chat, de makers, het
  e-mailadres voor vragen, de licentie (EUPL-1.2), de link naar GitHub en de onderdelen van anderen die AX25Chat
  gebruikt (Direwolf, Hamlib, Leaflet, de kaarten van PDOK en OpenStreetMap). Sluiten met *Sluiten* of Esc. De knop
  **Probleem melden…** gaat naar [Probleem melden](#probleem-melden-vanaf-win-v076) op het tabblad Status.

  AX25Chat is gratis en blijft dat. Wil je toch iets bijdragen, dan staat in Over… de regel **Doneren** met de link
  *Doneren via PayPal*. Die opent in je gewone browser; je betaalt bij PayPal zelf, aan
  *Innovative Electronics & Datasystems* (Gert, PD3PAM). AX25Chat ziet niet of je iets geeft
  en vraagt er nooit om. Bij een Pi op zijn eigen hotspot heeft je telefoon meestal geen internet; open de link dan thuis.
- **Thema (licht of donker, en kleur)**: helemaal rechts in de balk staat een rondje dat half gevuld is (op de PC met het
  woord *Thema*). Tik erop en kies:
  - **Systeem volgen** (standaard): licht of donker zoals je telefoon of PC zelf is ingesteld. Staat je telefoon in
    de donkere modus, dan is AX25Chat donker; staat Windows of Linux op licht, dan is AX25Chat licht.
  - **Licht**: altijd witte achtergrond met donkere letters.
  - **Donker**: altijd donkere achtergrond met lichte letters, rustig voor de ogen 's avonds of in de auto.

  Onder de streep kies je de **kleur**: **Blauw** (standaard), **Groen**, **Oranje**, **Paars** of **Antraciet**
  (donkergrijs), dezelfde kleuren als in DDAC-Exporter. De kleur geldt voor de balk bovenaan, de knoppen, de links en
  het gekozen tabblad. Elke kleur heeft een lichte en een donkere uitvoering, dus licht/donker en kleur combineer je
  vrij (bijvoorbeeld Donker + Oranje). Achtergrond en letters veranderen niet mee, en ook de kleuren die iets
  betekenen blijven gelijk: groen is goed, rood is fout, oranje is let op. Op de kaart blijven de stations blauw.

  De keuze geldt meteen, zonder de pagina te verversen, en wordt **per browser** onthouden (in een cookie): je kunt
  de PC licht houden en de telefoon donker. Ook het eigen AX25Chat-venster op Linux en Windows onthoudt de keuze na
  afsluiten. De kaart zelf (de kaarttegels) blijft altijd licht, zodat wegen en plaatsnamen goed leesbaar blijven.
  Het vinkje in het lijstje laat zien wat je nu gekozen hebt (één bij licht/donker, één bij de kleur). In de
  Android-app kies je dit bij
  **Instellingen → Weergave** (zie Android-app).
- **Meldingen**: tik je op *Opslaan* (of een andere knop) in een onderdeel, dan verschijnt de groene (gelukt) of rode
  (fout) melding bovenin **dat onderdeel**, en blijft de pagina daar staan. Je hoeft dus niet meer terug te scrollen.
- **Sneller laden**: de pagina's Radio en Status verschijnen meteen. Wat op een Pi Zero tijd kost, komt een tel later
  vanzelf in beeld: de live gegevens van de set via CAT (frequentie, mode, S-meter), de gehoorde stations (het log van
  Direwolf over 24 uur doorzoeken) en het log op Status. Zolang staat er bijv. *De set wordt uitgelezen…*.
  Daarnaast onthoudt de Pi je inlog 12 uur (alleen in zijn geheugen); het wachtwoord controleren kost op een Pi Zero
  bijna een seconde per pagina. Wijzig je het wachtwoord (`ax25chat_web.py --wachtwoord`), dan moet iedereen opnieuw
  inloggen; na een herstart van de webserver ook.

### Taal kiezen (Nederlands, Engels of Duits)

> Vanaf Windows 0.94 en app 0.16; op Linux en de Raspberry Pi na bijwerken.

Rechts in de balk staat **NL**, **EN** of **DE**. Klik erop en kies *Nederlands*, *English* of *Deutsch*; de pagina
wordt meteen in die taal opgehaald.

- De keuze geldt voor het **hele programma**: ook voor een tweede browser en voor je telefoon op dezelfde AX25Chat.
  Hij staat in `taal.json` bij je instellingen en blijft na een herstart en na bijwerken bewaard.
- Heb je nog niets gekozen, dan blijft een bestaande installatie en een Raspberry Pi in het Nederlands. Een nieuwe
  installatie op een PC neemt de taal van je systeem: Nederlands, Duits, en in alle andere gevallen Engels.
- **Installeren** gaat ook in die taal. Op Windows en Linux volgt het installatieprogramma je systeem (Windows vraagt het
  als je systeem een andere taal heeft); op de Pi is het de eerste vraag, en de webpagina krijgt meteen diezelfde taal.
- **Blijft in het Nederlands**: de logboeken, het zoeklog en de inhoud van een probleemmelding (die lezen wij om je te
  helpen) en deze procedure. Voor Linux, Windows en de app is er wel een handleiding in het Engels en Duits
  (`docs/AX25Chat-Linux-EN.pdf`, `-DE.pdf` enzovoort).
- **De Android-app** heeft een eigen keuze: *Instellingen → Taal* (zie [Android-app](#android-app)). De tabbladen Kaart
  en BBS in de app zijn pagina's van AX25Chat en volgen de keuze in de balk.
- **Wordt nooit vertaald**: wat er over de lucht gaat (berichten, baken, tekstbaken) en de commando's voor nodes en
  BBS'en. Ook wat een node of BBS terugstuurt, zie je zoals het binnenkomt.
- In het Engels staan frequenties met een punt (144.800), in het Nederlands en Duits met een komma. Invullen mag altijd
  met een punt of een komma.

## Kabels

De aansluiting op de set verschilt per set, en de Pi Zero 2W heeft een andere aansluiting dan de
Pi 3, 4 en 5. Gebruik altijd een **datakabel**: een kabel die alleen kan laden werkt niet (de Pi ziet
de set dan niet).

| Set of interface | Aansluiting | Pi 3 / 4 / 5 (USB-A) | Pi Zero 2W (micro-USB) |
|---|---|---|---|
| Icom IC-9700, IC-7300, IC-7100 | USB-B | USB-A naar USB-B ("printerkabel") | micro-USB naar USB-B |
| Icom IC-705 | micro-USB | USB-A naar micro-USB | micro-USB naar micro-USB (OTG-kabel) |
| Yaesu SCU-17 (FT-817/818) | USB-B | USB-A naar USB-B | micro-USB naar USB-B |
| DigiRig Mobile | USB-C | USB-A naar USB-C | micro-USB naar USB-C (OTG-kabel) |
| AIOC (portofoon) | USB-C | USB-A naar USB-C | micro-USB naar USB-C (OTG-kabel) |
| SignaLink USB | USB-B | USB-A naar USB-B | micro-USB naar USB-B |

**Pi Zero 2W:**

- De Zero heeft twee micro-USB-poorten. De buitenste (**PWR IN**, bij de hoek) is alleen voor de voeding.
  De set gaat op de binnenste (**USB**).
- Geen kabel met micro-USB aan één kant? Een **OTG-verloopje** (micro-USB stekker naar USB-A bus) met de
  gewone kabel van de Pi 4-kolom werkt ook.
- Meer dan één apparaat tegelijk (bijv. een set en een USB-stick) kan alleen via een klein **USB-hubje**
  op de USB-poort; liefst een hubje met eigen voeding.

**Storing (RF in de USB-kabel):** houd de kabel kort en klik er aan beide kanten een **ferrietkern**
omheen, zeker bij HF of bij een portofoon dicht bij de antenne. Valt de verbinding weg tijdens het zenden,
dan is dat bijna altijd RF in de kabel of de voeding.

## Sets

### De set instellen in 5 stappen (tabblad Set)

Bovenaan het tabblad **Set** staan de stappen. De stap waar je bent is blauw, de stappen die klaar zijn groen. Na
elke stap springt de pagina naar de volgende, met een korte melding in dat blok (niet bovenaan het scherm):

1. **Zoek mijn set**: AX25Chat zoekt de set via USB. De voorstellen verschijnen in het blok Zoek mijn set zelf.
2. **Gebruiken en bewaren** bij het voorstel dat bij jouw set hoort. Bij een DigiRig of losse USB-geluidskaart kies
   je eerst bij **Welke set hangt eraan?** je set (zie *Sets zonder CAT* hieronder). De pagina springt naar de
   luistertest. Elke set die je zo kiest, komt in het blok **2 Gebruiken** (met *Mijn sets*): daar wissel je later
   met één tik van set (vanaf win-v0.43 heet dat blok zo; eerder *Mijn sets*).
3. **Luistertest** (als je wilt): komt er geluid van de set binnen? Is het goed, dan springt de pagina door naar de
   testuitzending. Is het niet goed, dan blijf je bij de luistertest met het advies.
4. **Testuitzending**: AX25Chat zendt een kort testbericht. Lukt dat, dan springt de pagina naar stap 5.
   Zendt de set niet of hoor je geen geluid, tik dan op **Test dan de PTT** onder de knoppen.
5. **Werkte het?** Ging de set op zenden en klonk het packet-geluid op een tweede ontvanger schoon? Dan is de set
   klaar. Onder *Werkte het niet?* staan de tips (PTT, zendniveau, luistertest). Hier kun je ook je antwoord anoniem
   delen (zie *Je instellingen delen*). Sla je de testuitzending over, dan vraagt AX25Chat het ook bovenaan Set
   (*Werkt je set?*) en, na een poosje chatten, met een strook op Chat.

**Andere USB-seriële apparaten** (bijvoorbeeld een ESP32- of Arduino-bordje, een GPS of een programmeerkabel) mogen
aangesloten blijven. Zoek mijn set probeert eerst de herkende sets (Icom, Yaesu) en daarna pas zo'n losse poort
zonder geluidskaart. Is er dan al een set via CAT gevonden, dan slaat hij die losse poort over (vanaf win-v0.56).
Eerder probeerde hij daar alle modellen en snelheden, elk 4 seconden: met een ESP32 naast de IC-9700 duurde zoeken
zo ruim een minuut. In het zoeklog staat bij die poort *overgeslagen: losse seriële poort, er is al een set gevonden*.

| Set | Wat Zoek mijn set vindt | Let op |
|---|---|---|
| IC-9700 | CAT op poort A, geluid van de set | *MENU > SET > Connectors > USB SEND* op **OFF** (PTT gaat via CAT) |
| IC-705 | CAT op poort A (CI-V), geluid van de set | Nog niet getest. Op Windows eerst de Icom USB-driver installeren; zie [IC-705](#instellingen-op-de-ic-705) |
| IC-7300 | CAT, geluid van de set, modem 300 baud | Alleen HF: kies een HF-frequentie uit de voorkeuzelijst, of zet je eigen bij Mijn frequenties (bijv. 14,105 USB-D 300). APRS-baken: kies *HF 30 m* |
| FT-818 + SCU-17 | CAT op poort A, geluid van de SCU-17 | AX25Chat zet de set in **PKT** (FM-D); niet zelf op FM zetten. Vermogen is niet uit te lezen; max 6 W |
| FT-991 / FT-991A | CAT op de *Enhanced COM Port* (poort A), geluid van de set | Chatten getest door PD3F (12-2026). Sluit eerst Ham Radio Deluxe e.d.; zie [Instellingen op de FT-991](#instellingen-op-de-ft-991--ft-991a) |
| FTDX3000 | CAT op de *Enhanced COM Port*, modem 300 baud | Alleen HF en 6 m: APRS-baken op *HF 30 m*. Menu 037 CAT SELECT op USB; zie [FTDX3000](#instellingen-op-de-ftdx3000) |
| FTX-1 (Field / Optima) | CAT op de *Enhanced COM Port*, geluid van de set | Nog niet getest (PA2CV gaat hem proberen). USB-C aan de zijkant; zie [FTX-1](#instellingen-op-de-ftx-1) |
| GM-340 + DigiRig | DigiRig, PTT via RTS | Kanaal met de packetfrequentie vooraf programmeren. Geen CAT: APRS-baken alleen als de set zelf op 144,800 staat |
| UV-5R + DigiRig | DigiRig, PTT via RTS | TXDELAY 300-400 ms (Handmatig instellen), lage zendstand, squelch laag, WN op WIDE, SAVE/TDR/VOX/R-CTCS/R-DCS uit, zendniveau ~30%, ferriet op de kabel; zie [UV-5R](#instellingen-op-de-baofeng-uv-5r). Geen CAT: APRS-baken alleen als de set zelf op 144,800 staat |
| Quansheng UV-K5 of UV-5R + AIOC | AIOC, PTT via DTR | Vanaf win-v0.83, nog niet met een echte AIOC getest. Geen CAT: frequentie zelf instellen; zie [AIOC](#een-portofoon-aan-een-aioc-quansheng-uv-k5) |
| FTM-200D (en FTM-300/400/500) + DigiRig | DigiRig, PTT via RTS | Kabel op de DATA-aansluiting achter. Menu 67 DATA BAND op de band van packet, gewone FM (geen AMS). Geen CAT: frequentie zelf instellen; zie [Yaesu FTM](#instellingen-op-de-yaesu-ftm-200300400500-digirig) |

### Instellingen op de Baofeng UV-5R

Getest door PD3PAM (7-12-2026, met DigiRig). Zenden ging meteen, ontvangen pas na deze instellingen. Licht het
display van de Baofeng niet op als een ander station zendt, dan gaat de squelch niet open en krijgt de Pi geen geluid.
Licht het wel op (groen) maar staat er niets in de Monitor en geen ontvangen regel in het log van Direwolf, kijk dan
eerst naar menu 5 WN.

| Menu | Instelling | Waarom |
|---|---|---|
| 5 WN | **WIDE** | Op smal (NARR) vervormt een breed packet-signaal zo dat Direwolf niets decodeert, ook al is het niveau goed |
| 3 SAVE | **OFF** | In spaarstand luistert de set met tussenpozen en mist hij (het begin van) een pakket |
| 7 TDR | **OFF** | Dual watch springt heen en weer tussen A en B |
| 4 VOX | **OFF** | De DigiRig regelt het zenden (PTT via RTS) |
| 11 R-CTCS / 12 R-DCS | **OFF** | Met een toon op ontvangst gaat de squelch voor packet niet open |
| 0 SQL | **1** (laag) | Zwakke stations komen dan ook binnen |

Gebruik de set bij voorkeur op **VFO** (knop VFO/MR) met de frequentie ingetikt. Een geheugenkanaal dat met CHIRP is
geprogrammeerd, kan een toon bevatten.

**Niveaus in AX25Chat** (Set → Geluidsniveau en testuitzending):

- **Zendniveau ongeveer 30%.** Bij 50% ging de set steeds kort aan en uit zenden: te veel geluid of RF die terugkomt
  in de DigiRig.
- **Ontvangstniveau ongeveer 10%**, dan *Alleen opslaan*. Volumeknop van de Baofeng laag (een klein stukje open).
  Bij PD3PAM gaf dat (Capture 9) een piek van 55 tot 68% in de luistertest. Zie
  [Ontvangstniveau afstellen](#ontvangstniveau-afstellen-luistertest).

**Ferriet:** zet een ferriet-klemring aan het begin en een aan het eind van de kabel tussen DigiRig en Baofeng
(bij PD3PAM een krulsnoer van ongeveer 100 cm). Dat houdt RF uit de kabel, zodat de PTT niet aan en uit springt.

**Werkt het nog niet?** Laat Direwolf een opname zelf ontleden (via ssh op de Pi):

```
sudo systemctl stop ax25chat-direwolf
arecord -D plughw:CARD=Device,DEV=0 -f S16_LE -r 44100 -c 1 -d 15 /tmp/pak.wav   # laat binnen 15 s een ander station zenden
sudo systemctl start ax25chat-direwolf
atest /tmp/pak.wav
```

`atest` toont de pakketten die in de opname zitten. Vindt hij niets terwijl je packet hoort, dan is het geluid
vervormd (WN, overstuurd) of te zacht.

### Ontvangstniveau afstellen (luistertest)

Zenden gaat goed maar je ontvangt niets? Dan staat het ontvangstniveau vaak verkeerd. Open de ruisonderdrukking
(squelch) van de set, zodat je ruis hoort, en tik op Set → 3 Luistertest → *Luistertest*. Een rondje telt de seconden tot de uitslag. AX25Chat geeft
een van deze uitslagen:

| Uitslag | Piek | Wat doen |
|---|---|---|
| (Bijna) geen geluid | onder 0,5% | Klopt de geluidskaart? Volume van de set open, squelch open |
| **Te zacht** | onder 20% | Volume van de set iets hoger, of het ontvangstniveau (Capture) hoger |
| **Goed** | 20 tot 80% (ideaal rond 50%) | Squelch weer terugzetten, klaar |
| Aan de harde kant | 80 tot 99% | Iets lager zetten |
| **Overstuurd** | 100% | Volume van de set of het ontvangstniveau lager |

Een piek van 50% komt ongeveer overeen met *receive audio level 100* in het log van Direwolf (volle schaal is daar
200). Direwolf raadt aan: squelch open, en dan ruis tussen **30 en 150**; 20 tot 80% piek komt daar ongeveer op uit.
Doe de luistertest opnieuw na elke aanpassing.

**Op Windows** neemt AX25Chat zelf niets op: het leest het niveau dat Direwolf elke 5 seconden meldt (*receive audio
level CH0 ...*). Sinds win-v0.71 wacht de luistertest op **3 meldingen** (hooguit 20 seconden) en neemt hij het
**midden**. Eén meting van ruis springt flink, vooral op HF (fading, storingspieken); het midden van drie is
betrouwbaarder. De grenzen zijn die van Direwolf:

| Uitslag (Windows) | Niveau Direwolf | Wat doen |
|---|---|---|
| (Bijna) geen geluid | onder 5 | Geluidskaart, Audioverbeteringen uit, microfoonprivacy, squelch open |
| **Te zacht** | 5 tot 10 | Eerst het niveau op de set hoger, daarna eventueel Windows |
| **Goed** | 10 tot 150 | Squelch weer terugzetten, klaar |
| Aan de harde kant | 150 tot 190 | Iets lager zetten |
| **Overstuurd** | 190 en hoger | Niveau op de set of in Windows lager |

**De uitslag is kort** (vanaf win-v0.88): één regel met het niveau, daaronder genummerd wat je moet doen. De lange uitleg staat onder
**Meer uitleg**. Op Windows leest AX25Chat daarbij deze instellingen van de geluidskaart van je set. Het leest ze alleen en verandert niets:

- **Audioverbeteringen** (o.a. *Voice Clarity*) bij Invoer en Uitvoer. Staan die bij Invoer aan en is het niveau niet goed, dan vraagt de
  luistertest alleen om ze uit te zetten en opnieuw te testen. Het niveau zegt dan namelijk niets: met een DigiRig gaf Voice Clarity
  aan 8, 0 en 0, en met uit 120, 122 en 123, met het invoervolume allebei de keren op 50 (PD3PAM, 30-12-2026). Heb je nooit iets gekozen, dan staat er dat ze op de
  *standaard van Windows* staan; dat is meestal aan.
  Op een pc of geluidskaart zonder zo'n filter (bijvoorbeeld Windows 11 23H2 met een IC-7300) bestaat de keuze niet, en dan meldt AX25Chat er
  vanaf win-v0.90 ook niets over.
- **Het invoervolume**, zodat je ziet waar het nu op staat.
- **Microfoonprivacy**: of bureaublad-apps de microfoon mogen gebruiken.

De knop **Geluid in Windows openen** opent meteen het scherm van de geluidskaart van je set (vanaf win-v0.89), op de PC waar AX25Chat draait.
Daar staan *Audioverbeteringen* en het volume. Zie je alleen het scherm *Geluid*, klik dan eerst bij *Invoer* op de geluidskaart van de set.
In win-v0.88 en ouder schreven we *Geluidsverbetering*; in de Nederlandse Windows heet het *Audioverbeteringen*. Kan AX25Chat een instelling niet lezen, dan vraagt
het je om zelf te kijken. Microsoft beschrijft niet officieel waar Audioverbeteringen bewaard worden, dus na een Windows-update kan het lezen
veranderen. Zegt AX25Chat iets anders dan Windows zelf, ga dan uit van Windows en laat het ons weten via *Probleem melden*.

Tot en met win-v0.70 gold op Windows 25 tot 90 als goed, en telde één meting. In win-v0.71 tot 0.74 was de ondergrens 30
(zo staat het in de Direwolf-handleiding). Vanaf win-v0.75 is dat **10**: de demodulator van Direwolf regelt zelf
bij (AGC), dus het precieze niveau doet er weinig toe. PA7HS (FT-991A) heeft Windows-opname altijd op 60, omdat
al zijn andere software daar goed mee werkt; dat gaf 26 en heette "te zacht". Wie zijn andere software al goed
heeft staan, hoeft voor AX25Chat niets te veranderen.

**Op HF** (USB-D) is er geen squelch. De luistertest meet dan alleen bandruis, en die is veel zachter dan een
station: de set tilt een signaal met zijn AGC naar een vast niveau, de ruis niet. Bij PA7HS (FT-991A, 14,102 MHz,
Windows 60, DATA OUT LEVEL 50) gaf dat 5 tot 9, tegen 31 tot 33 op 2 m met dezelfde Windows-stand. DATA OUT LEVEL
op 100 gaf pas 12, en zo hoog wil je hem niet voor je andere software. Daarom zijn de grenzen op HF vanaf win-v0.77
lager: onder 2 geen geluid, 2 tot 4 erg zacht, vanaf 4 **goed**. De echte controle op HF is of er pakketten bij
*Gehoorde stations* komen.

**Regel het eerst op de set, daarna pas in Windows.** De opnameschuif van Windows loopt niet gelijkmatig. Bij PA7HS
(FT-991A, HF, 12-2026) gaf Windows 60 / 70 / 80 / 90 / 100 het niveau 2 / 3 / 6 / 13 / 55: de laatste stap is een
veel grotere sprong dan de eerste. DATA OUT LEVEL van 50 naar 100 gaf daar ongeveer 4,5 keer zoveel. Zet dus eerst het
niveau op de set (DATA OUT LEVEL, FM OUT LEVEL, AF Output Level) hoog genoeg, en gebruik Windows om bij te stellen.

**De echte controle** is het niveau van pakketten die binnenkomen: dat staat bij **Gehoorde stations** (*audio
level* in het log). Met de squelch open komt een pakket 2 à 3 keer zachter binnen dan de ruis; rond **50** is daar
goed.

**Waar regel je het?**

- **Set zonder CAT (Baofeng UV-5R, Motorola GM-340, met een DigiRig):** het geluid komt van de luidspreker-/
  oortelefoonuitgang van de set. Die geeft veel meer geluid dan de DigiRig nodig heeft, daarom moet het
  ontvangstniveau (Capture) vaak verrassend laag. De volumeknop van een UV-5R is bovendien heel steil: een klein
  stukje draaien gaat van te zacht naar overstuurd. Zet de volumeknop laag en regel fijn met Capture.
  Getest door PD3PAM (7-12-2026): UV-5R met volumeknop laag en Capture 9 geeft een piek van 55% (goed).
- **Motorola GM-340 (en andere Motorola's zonder CAT):** druk tijdens de luistertest op de **Monitor**-knop, zodat
  de squelch open is; anders komt er (bijna) niets door. Via de achteraansluiting is het geluidsniveau vast en doet de
  volumeknop niets: regel het met Capture. Blijft het ook met Capture op 100% te zacht, kijk dan in de programmering
  (CPS) welk geluid op de achteraansluiting staat en of dat op de pin zit die naar de DigiRig gaat. Via de
  luidsprekeruitgang regel je het met de volumeknop, net als bij een Baofeng.
- **Set zonder CAT via een data-aansluiting (Yaesu FTM-200D/300/400/500, en andere sets met een DATA- of
  packetaansluiting achter):** het geluid op een data-aansluiting heeft een **vast niveau**. De volumeknop doet dan
  niets; regel het met de schuif **Ontvangstniveau** (Capture, of op Windows het opnameniveau). Meet met een echt
  signaal of met de squelch open: het geluid op de data-aansluiting kan achter de squelch zitten, en dan meet je zonder signaal (bijna) niets. Een goed signaal om op te meten is
  144,800 (APRS), daar is bijna altijd wel iets te horen. Bij de FTM-200D gaf pin 5 (*RX 1200*) een laag, vast
  niveau; pin 4 (*RX 9600*) geeft meer niveau, en Direwolf haalt er ook 1200 baud uit. Zie
  [Yaesu FTM](#instellingen-op-de-yaesu-ftm-200300400500-digirig).
- **Icom (IC-7300, IC-9700):** het niveau van de USB-uitgang staat in het menu van de set (*Connectors > USB AF
  Output Level* of *AF Output Level*). De Icom USB Audio CODEC heeft geen opnameschuif.
- **Yaesu (FT-991A, FTDX3000, FTX-1):** het niveau van de data-uitgang staat in het menu, of met Capture als de
  geluidskaart dat heeft. Let op de mode:
  - **FM-packet (2 m, 70 cm, in DATA-FM):** *FM OUT LEVEL* (FT-991A menu ±075). Zet ook *FM PKT PORT SELECT* (±077) op
    **USB** en *FM PKT MODE* (±079) op **1200** (of 9600 als je 9600 baud doet). Zoek op naam: de nummers kunnen per
    firmware iets verschillen.
  - **HF-packet (DATA-USB):** *DATA OUT LEVEL* (FT-991A menu ±073). Die werkt **niet** in FM: draai je daaraan bij
    FM-packet, dan verandert het niveau in de luistertest niet.
    Kijk ook of de set op **WIDE** staat (3000 Hz) en niet op NARROW (500 Hz): met het smalle filter komt er veel
    minder geluid naar de PC en vallen de packettonen half buiten het filter. Vanaf win-v0.70 zet AX25Chat dat zelf
    (zie [FT-991 / FT-991A](#instellingen-op-de-ft-991--ft-991a)).
  - Andere modellen heten het soms *RX DATA LEVEL*.

**Pi en Linux-PC: het ontvangstniveau (Capture)**

- Makkelijkst: de schuif **Ontvangstniveau** op Set → *Geluidsniveau en testuitzending*, daarna *Alleen opslaan*.
  AX25Chat bewaart die waarde en zet hem terug bij elke start van Direwolf. Gebruik je deze schuif, dan wint hij
  het van alsamixer.
- De schuif **Ontvangstniveau** staat ook bij **3 Luistertest**. Daar slaat *Luistertest* de stand eerst op
  en meet dan met die stand. (Tot win-v0.50 sprong de schuif bij de luistertest terug naar de opgeslagen stand, omdat
  alleen *Alleen opslaan* bij 4 hem bewaarde.)
- **Per set:** de schuiven Zendniveau en Ontvangstniveau horen bij de set die in gebruik is. *Alleen opslaan* (of een
  testuitzending) bewaart ze ook in het profiel bij **2 Gebruiken** (Mijn sets). Wissel je van set, dan zet AX25Chat
  de niveaus van die set terug. Een profiel dat je eerder bewaarde, krijgt ze de eerste keer dat je opslaat terwijl
  die set in gebruik is.
- Tot 11-12-2026 ontbrak bij een DigiRig (CM108-geluidskaart) op de Pi en Linux de schuif Ontvangstniveau: AX25Chat
  las de Capture-stand van *Mic* niet goed. Dat is opgelost; werk AX25Chat bij als je de schuif niet ziet.
- Zelf in `alsamixer` (in een terminal of via ssh):
  1. `alsamixer`, druk **F6** en kies de geluidskaart van de set (bij een DigiRig *USB PnP Sound Device* of
     *USB Audio Device*, bij een Icom *USB Audio CODEC*).
  2. Druk **F4** (Capture) en zet *Mic* / *Capture* met de pijltjes omhoog of omlaag.
  3. Druk **F3** (Playback) en zet *Mic* daar op **mute** (`M`, er staat dan *MM*): anders gaat het ontvangen geluid
     meteen weer naar de uitgang, en dus naar de set.
  4. **Esc**, en bewaar het zodat het na een herstart blijft: `sudo alsactl store`.

**Windows:** daar is geen alsamixer. Ga naar *Instellingen, Systeem, Geluid, Invoer*, kies de geluidskaart van de set
en zet het volume. De luistertest op Windows toont het niveau zoals Direwolf het meet: rond 50 is goed, onder 25 te
zacht, boven 90 te hard.

### Instellingen op de IC-7300

Getest door PD3PAM (26-11-2026, HF packet 300 baud).

| Menu | Instelling | Waarom |
|---|---|---|
| MENU > SET > Connectors > MOD Input > **DATA MOD** | **USB** | Anders zoekt de set het geluid bij de microfoon |
| MENU > SET > Connectors > MOD Input > **USB MOD Level** | **50–70%** | Hoe hard het geluid van de Pi binnenkomt |
| MENU > SET > Connectors > **USB SEND** | **OFF** | PTT gaat via CAT; met USB SEND gaat de set soms zomaar zenden |
| MENU > SET > Connectors > CI-V > **CI-V USB Port** | **Unlink from [REMOTE]** | Anders vindt Zoek mijn set de CAT niet |
| RF POWER | bijv. **45 W** | Packet belast de eindtrap minder dan FT8, maar ga niet voluit |

**Afstellen op de ALC-meter**: zend een testuitzending (tabblad Set) en kijk naar de ALC. Die mag net een
beetje uitslaan, niet tot het einde: dan wordt je signaal vervormd. Te weinig, ook met USB MOD Level hoog?
Zet dan op de Pi het afspeelvolume van de geluidskaart hoger: `alsamixer`, F6, kies *USB Audio CODEC*.

**Afstemmen bij 300 baud (HF)**: AX25Chat werkt met de tonen 1600 en 1800 Hz. Met de set op USB-D komt een
station dus binnen op dial + 1,7 kHz (dial 14,103,0 → signaal op 14,104,7). Op HF zit lang niet iedereen precies
goed, daarom luistert Direwolf met 9 decoders, 30 Hz uit elkaar: een station dat tot ongeveer 120 Hz naast
1600/1800 zit, wordt toch gelezen. In direwolf.conf staat dat als `MODEM 300 1600:1800 9@30 A`.
Hoor je packet maar verschijnt er niets in de Monitor, kijk dan op de audioscope (MENU > AUDIO) waar de tonen
zitten. Liggen ze verder weg dan ±120 Hz, schuif dan de dial bij tot ze rond 1600/1800 Hz staan. Het
ontvangstniveau (*receive audio level* in Status → Log) is goed tussen ongeveer 30 en 150; het niveau van een
ontvangen pakket (*audio level* bij Gehoorde stations) rond 50.

### Instellingen op de IC-9700

Getest door PD3PAM: CAT, frequentie en mode (FM-D en USB-D op 2 m). De geluidsinstellingen zijn
dezelfde als bij de IC-7300, maar zijn op de IC-9700 nog niet apart nagelopen.

| Menu | Instelling | Waarom |
|---|---|---|
| MENU > SET > Connectors > MOD Input > **DATA MOD** | **USB** | Anders zoekt de set het geluid bij de microfoon |
| MENU > SET > Connectors > MOD Input > **USB MOD Level** | **50%** als begin | Afstellen zoals hieronder |
| MENU > SET > Connectors > **USB SEND** | **OFF** | PTT gaat via CAT (Pi, Linux en vanaf win-v0.9 ook Windows). Stond hij voor Windows op **USB (B) RTS**: dat blijft werken, AX25Chat gebruikt dan RTS op poort B |
| MENU > SET > Connectors > CI-V > **CI-V USB Port** | **Unlink from [REMOTE]** | Anders vindt Zoek mijn set de CAT niet |
| MENU > SET > Connectors > CI-V > **CI-V Address** | **A2h** (standaard) | AX25Chat gaat uit van het standaardadres |

**Eén preset voor Pi en Windows?** Vanaf win-v0.9 zendt AX25Chat ook op Windows via CAT, dus *USB SEND* op
**OFF** is overal goed. Gebruik je voor Windows nog **USB (B) RTS** (zoals vóór win-v0.9 nodig was), dan werkt dat
ook. Let dan op bij **Zoek mijn set**: die probeert alle poorten, ook B, en bij het openen van een poort kan RTS kort
hoog worden zodat de set even zendt. Zet *USB SEND* dan even op OFF voordat je op Zoek mijn set tikt (of zorg voor
een antenne of dummyload), en daarna weer terug.

**Afstellen**: in FM-D let je niet op de ALC, maar op de zwaai (deviatie): stel USB MOD Level zo in dat het
tegenstation (of een tweede ontvanger) je zonder vervorming hoort; begin rond 50%. In USB-D geldt hetzelfde
als bij de IC-7300: ALC net een beetje laten uitslaan. 9600 baud (438,175) is met de IC-9700 nog niet getest.

### Instellingen op de IC-705

Nog niet getest met een echte IC-705 (vanaf win-v0.46 herkent Zoek mijn set hem). De IC-705 kan HF, 6 m, 2 m en
70 cm, dus AX25Chat zet hem op 2 m in FM-D en op HF in USB-D (300 baud). Anders dan de IC-7300 en IC-9700 heeft hij
geen hubje met losse chips in de set: één USB-kabel (micro-USB) geeft twee COM-poorten (*Serial Port A (CI-V)* en
*Serial Port B*) en de *USB Audio CODEC*. Zoek mijn set kijkt welke geluidskaart en poorten in hetzelfde USB-apparaat
zitten, probeert CAT op poort A en slaat poort B over als A antwoordt.

- **Windows:** installeer eerst de *IC-705 USB Driver* van Icom. Zonder die driver zijn er geen COM-poorten en
  vindt Zoek mijn set alleen een geluidskaart (dan lijkt het een set zonder CAT).
- Kies bij een voorstel nooit de geluidskaart van een **dock of USB-scherm** (*DisplayLink Audio*): dat is geen
  set. Vanaf win-v0.46 laat Zoek mijn set die weg, net als de microfoon van een webcam.

| Menu | Instelling | Waarom |
|---|---|---|
| MENU > SET > Connectors > MOD Input > **DATA MOD** | **USB** | Anders zoekt de set het geluid bij de microfoon |
| MENU > SET > Connectors > MOD Input > **USB MOD Level** | **50%** als begin | Afstellen zoals bij de IC-9700 (zwaai in FM-D, ALC in USB-D) |
| MENU > SET > Connectors > USB SEND/Keying > **USB SEND** | **OFF** | PTT gaat via CAT |
| MENU > SET > Connectors > CI-V > **CI-V USB Port** | **Unlink from [REMOTE]** | Anders antwoordt de set niet op CAT via USB |
| MENU > SET > Connectors > CI-V > **CI-V USB Baud Rate** | **Auto** of **115200** | AX25Chat probeert 115200, 19200 en 9600 |
| MENU > SET > Connectors > CI-V > **CI-V Address** | **A4h** (standaard) | AX25Chat gaat uit van het standaardadres |

Op de eigen accu zendt de IC-705 hooguit 5 W, met 13,8 V 10 W. Het ontvangstniveau regel je op de set
(*Connectors > USB AF/IF Output > AF Output Level*).

### Instellingen op de FT-991 / FT-991A

Zenden via CAT (standaard in AX25Chat): de set laat tijdens het zenden *FM* zien, ook als hij in DATA-FM staat (gezien
bij PD3F, 12-2026); daarna staat hij weer op DATA-FM. Voor 1200 baud packet maakt dat niet uit. Het geluid komt dan van **074 FM MIC SELECT**: zet die op **REAR**,
anders zendt hij het geluid van de microfoon (Set controleren meldt dat). Wil je dat hij echt in DATA-FM zendt, kies
dan bij Handmatig PTT via RTS op de *Standard COM Port* en zet **076 FM PKT PTT SELECT** op **RTS**.

Nog niet zelf getest door PD3PAM; dit volgt de handleiding van Yaesu en Hamlib. De FT-991 en de FT-991A gebruiken in
Hamlib hetzelfde model (1035) en hebben in de set één USB-chip (CP2105) met twee poorten:

- **Enhanced COM Port** (poort A, Linux `...CP2105...-if00`): de CAT. Zoek mijn set probeert alleen deze poort.
- **Standard COM Port** (poort B, `-if01`): voor PTT via RTS/DTR. Die opent Zoek mijn set nooit, zodat de set niet
  ongewild gaat zenden.

| Menu | Instelling | Waarom |
|---|---|---|
| **031 CAT RATE** | **4800** (standaard), of 9600 / 19200 / 38400 | Zoek mijn set probeert deze vier, 4800 eerst |
| **032 CAT TOT** | 10 ms (standaard) of langer | Wachttijd van de set tussen de tekens |
| **033 CAT RTS** | **ENABLE** (standaard) | De FT-991 gebruikt RTS/CTS-handshake op de CAT-poort; Hamlib verwacht dat. Staat hij op DISABLE, dan vindt Zoek mijn set hem meestal ook (zie *Handshake* hieronder) |
| DATA IN SELECT (070) | **REAR** | Zodat de set het geluid via USB neemt en niet van de microfoon |
| DATA PTT SELECT (071) | **RTS** (alleen bij PTT via RTS op poort B) | Bij PTT via CAT doet deze instelling niet mee |
| FM PKT PTT SELECT (076) | **RTS** (alleen bij PTT via RTS op poort B) | Voor FM-packet (1200 baud) heeft de FT-991A eigen menu's |
| FM PKT PORT SELECT (077) | **USB** | Geluid voor FM-packet via USB |
| Mode | **DATA-FM** (FM-packet) of **DATA-USB** | AX25Chat zet dat zelf via CAT (FM-D / USB-D) |

**HF: breed filter (WIDE, 3000 Hz).** Zet AX25Chat de set op HF in DATA-USB, dan koos Hamlib tot en met win-v0.69
het *normale* datafilter van de FT-991A, en dat is het smalle filter van **500 Hz** (NARROW, in het display *NAR*).
Dat doet FT8-software ook vaak. Gevolgen voor packet op HF:

- De tonen van 300 baud packet (1600 en 1800 Hz) vallen voor een deel buiten dat smalle filter.
- Er komt veel minder geluid naar de PC: de luistertest geeft dan weinig of geen uitslag, ook met DATA OUT LEVEL
  op 50. Alleen met het opnameniveau van Windows op 100 kwam er genoeg door (gezien bij PA7HS, 12-2026).

Vanaf win-v0.70 vraagt AX25Chat bij Yaesu-sets (FT-991/991A, FTDX3000, FTX-1) in DATA-USB en DATA-LSB om
**3000 Hz**: de set gaat dan op WIDE. Op 2 m en 70 cm (DATA-FM) en bij andere merken verandert er niets. Zet je
het filter daarna zelf smaller, dan laat AX25Chat dat staan tot hij de mode opnieuw zet (bij een andere frequentie
of na het baken). Het niveau stel je daarna af met **DATA OUT LEVEL** (±073) en het opnameniveau van Windows;
begin met beide rond **50** en doe de luistertest.

Werk je liever in gewone USB (zonder DATA)? Dat kan niet als keuze in AX25Chat: in gewone USB neemt de FT-991A het
zendgeluid van de microfoon, tenzij je het menu *SSB MOD SOURCE* op REAR zet. DATA-USB met een breed filter
doet hetzelfde en laat het microfoonmenu met rust.

De menunummers kunnen per firmware een paar plaatsen verschillen; zoek dan op de naam. Op Windows hoort de
*Silicon Labs CP210x*-driver bij de set (Windows installeert hem meestal zelf; anders de *Virtual COM Port Driver*
van de site van Yaesu). In Apparaatbeheer staan dan twee poorten: *Enhanced COM Port* en *Standard COM Port*.

**Waarom werd de FT-991 eerder niet gevonden?** Bij het zoeken zette AX25Chat RTS op de CAT-poort uit (zodat een
set niet per ongeluk gaat zenden). Hamlib weigert dat bij sets die RTS/CTS-handshake gebruiken, met de melding
*Invalid configuration*: zo werd de FT-991 nooit gevonden. Dat gold ook voor de Kenwood TS-2000, TM-D710 en TS-790.
Bij die sets laat AX25Chat RTS nu met rust, net zoals rigctld ze later opent. Daarnaast staat 19200 baud er nu bij
en wordt 4800 (de standaard van de set) als eerste geprobeerd.

**Op Windows niet gevonden tot en met win-v0.14.** Bij een FT-991A op Windows 11 stonden de twee COM-poorten wel in
het zoeklog, maar met *niet via USB*, en daarna stond er *er was geen poort om CAT op te proberen*. Windows gaf bij
het opvragen van de USB-ouder van de poorten (in één keer voor alle apparaten) voor die twee poorten en voor de
microfoon geen antwoord. Vanaf win-v0.15:

- Wat Windows in één keer niet beantwoordt, vraagt AX25Chat daarna per apparaat nog eens op.
- Blijft het USB-hubje toch onbekend, dan probeert AX25Chat CAT toch op de poort, als die aan zijn naam in Windows
  (`USB\VID_...` of `FTDIBUS\VID_...`) als USB-poort te herkennen is. Een poort zonder USB (zoals `COM1` op het
  moederbord) blijft overgeslagen. De *Enhanced* en *Standard COM Port* van één chip komen samen in één groep:
  CAT op de Enhanced, de Standard blijft de PTT-poort en wordt nooit geopend.
- Is er dan precies één USB-geluidskaart zonder poorten, dan neemt AX25Chat die als geluidskaart van de set. Het
  voorstel zegt dat erbij (*erbij gekozen omdat het de enige USB-geluidskaart is*), en in het zoeklog staat
  *hub onbekend: geluidskaart erbij gegokt*. Klopt het niet, kies de geluidskaart dan bij **Handmatig**.
- Een microfoon zonder USB-ouder met dezelfde naam als een gevonden USB-geluidskaart (bijv. *3- USB Audio CODEC*)
  hoort bij die kaart; Direwolf krijgt dan de goede ingang.

Wordt de set nog steeds niet gevonden: sluit eerst andere programma's die de COM-poort gebruiken (Ham Radio Deluxe,
JTDX, WSJT-X, een logprogramma), want een COM-poort kan maar door één programma tegelijk open zijn. Vanaf win-v0.25
ziet AX25Chat dat zelf: zie [CAT-poort bezet door een ander programma](#cat-poort-bezet-door-een-ander-programma).
In JTDX of WSJT-X zie je ook op welke COM-poort en met welke snelheid de CAT daar werkt; die gegevens kun je bij
**Handmatig** invullen.

**Handshake (vanaf win-v0.25).** Hamlib praat met de FT-991 met RTS/CTS-handshake: de set moet CTS geven voordat
er iets gestuurd wordt. Lukt dat niet (bijvoorbeeld door menu 033 CAT RTS of de driver), dan antwoordt de set nooit.
Zoek mijn set probeert daarom bij de FT-991, FTDX3000 en de Kenwood-sets met handshake eerst alle snelheden gewoon,
en daarna nog eens **zonder handshake, met RTS vast aan**. Lukt het alleen zo, dan staat dat in het voorstel
(*Dat lukte alleen zonder handshake*) en in het zoeklog, en start AX25Chat rigctld voortaan ook zo. Je ziet en
verandert het bij **Handmatig instellen → Handshake**: *Standaard van het model* of *Geen handshake, RTS aan*.
Verander het alleen als de set niet antwoordt.

**FT-991A of FTDX3000?** Beide Yaesu's praten dezelfde CAT-taal. Zoek mijn set probeert het FT-991-model en vraagt
de set daarna wie hij is (CAT-opdracht `ID;`: 0570 of 0670 = FT-991/991A, 0462 = FTDX3000). Zo wordt een
FTDX3000 als FTDX3000 herkend, zonder extra proeven. In het zoeklog staat dan bijvoorbeeld *de set noemt zich
ID0462: dat is een Yaesu FTDX3000*.

### Instellingen op de FTDX3000

Nog niet getest (PD3F gaat hem proberen). Hamlib-model 1037. Net als bij de FT-991A zit er een USB-chip (CP2105) met
twee poorten in: de **Enhanced COM Port** is de CAT, de **Standard COM Port** is voor zenden via RTS en wordt door
Zoek mijn set nooit geopend.

| Menu | Instelling | Waarom |
|---|---|---|
| **037 CAT SELECT** | **USB** | Anders luistert de set naar de RS-232-aansluiting achter en niet naar USB |
| **038 CAT RATE** | **4800** (standaard) of 9600 / 19200 / 38400 | Zoek mijn set probeert deze vier, 4800 eerst |
| **039 CAT TOT** | 10 ms of langer | Wachttijd van de set tussen de tekens |
| **040 CAT RTS** | **ENABLE** | Zoals bij de FT-991A; lukt het niet, dan probeert Zoek mijn set het zonder handshake |
| 075 DATA IN SELECT | **DATA** (geluid via de DATA-aansluiting achter) of **USB** | Waar het geluid van AX25Chat binnenkomt |

- **Geen 2 m.** De FTDX3000 is een HF/6 m-set. AX25Chat zet hem op 300 baud (USB-D) en weigert 2 m-frequenties
  (net als bij de IC-7300). Voor APRS kies je bij het baken **Waar zenden → HF 30 m**.
- **Geluid.** Komt er bij Zoek mijn set geen *USB Audio CODEC* bij de set, dan heeft hij geen geluid via USB. Gebruik
  dan een losse geluidskaart (DigiRig, SignaLink, SCU-17) op de DATA-aansluiting achter en kies die geluidskaart bij
  **Handmatig instellen**. Zenden gaat gewoon via CAT.

### Instellingen op de FTX-1

Nog niet getest (vanaf win-v0.29; PA2CV gaat hem proberen). Dit volgt de CAT-handleiding van Yaesu en Hamlib.
De FTX-1 (met de Field Head, of als Optima met de SPA-1) gaat met een **USB-C-kabel aan de zijkant** naar de PC of
de Pi. Op Windows eerst de *Virtual COM Port Driver* van Yaesu installeren (dezelfde CP210x-driver als bij de
FT-991A). Daarna staan er in Apparaatbeheer twee COM-poorten:

- **Enhanced COM Port** (CAT-1): de CAT. Zoek mijn set probeert alleen deze poort.
- **Standard COM Port** (CAT-2): voor zenden via RTS/DTR. Die opent Zoek mijn set nooit.

Zenden gaat bij AX25Chat via CAT, net als bij de FT-991A.

| Menu | Instelling | Waarom |
|---|---|---|
| OPERATION SETTING → GENERAL → **CAT-1 RATE** | **38400** (standaard) | Zoek mijn set probeert 4800 en 38400 (en 9600, 19200) |
| OPERATION SETTING → GENERAL → CAT-1 TIME OUT TIMER | 10 ms of langer (standaard is goed) | Wachttijd van de set tussen de tekens |
| RADIO SETTING → MODE DATA → **RPTT SELECT** | **OFF** (standaard) | Anders kan de set gaan zenden zodra een programma een COM-poort opent. AX25Chat zendt via CAT |
| RADIO SETTING → MODE FM → **RPTT SELECT** | **OFF** (standaard) | Idem, voor FM |
| RADIO SETTING → MODE DATA → **MOD SOURCE** | **USB** (staat er geen USB bij: REAR) | Anders zoekt de set het geluid bij de microfoon |
| RADIO SETTING → MODE DATA → USB MOD GAIN | **50** als begin | Hoe hard het geluid van AX25Chat binnenkomt; afstellen zoals bij de IC-9700 (zwaai/ALC) |
| RADIO SETTING → MODE DATA → USB OUT LEVEL | **50** als begin | Ontvangstniveau naar AX25Chat; goed tussen ongeveer 30 en 70 in Status → Log |

De exacte menunamen kunnen per firmware iets verschillen; zoek dan naar de woorden *CAT-1*, *RPTT* en *MOD SOURCE*.

- **Hoe herkent AX25Chat hem?** Net als de FTDX3000: Zoek mijn set probeert het FT-991-model en vraagt de set wie hij
  is (`ID;`). De FTX-1 zegt **0840**; in het zoeklog staat dan *de set noemt zich ID0840: dat is een Yaesu FTX-1*.
  Lukt het FT-991-model niet, dan volgt nog één proef als FTX-1 op 38400 baud.
- **Hamlib.** De FTX-1 zit in Hamlib vanaf versie **4.7** (model 1051). De Windows-versie van AX25Chat heeft 4.7.2,
  dus daar wordt hij als FTX-1 aangestuurd. Op de Pi en op Linux komt Hamlib uit de pakketbron en is vaak nog 4.5 of
  4.6: die kent de FTX-1 niet. AX25Chat stuurt hem daar als **FT-991** aan (dezelfde CAT-opdrachten voor frequentie,
  DATA-FM/DATA-U en zenden). In het zoeklog staat dan *de Hamlib op dit toestel kent die nog niet; rigctld gebruikt
  het Yaesu FT-991 / FT-991A-model*. Welke Hamlib je hebt: `rigctl --version`.
- **Mode.** Op 2 m en 70 cm zet AX25Chat hem op **DATA-FM** (1200 baud), op HF op **DATA-U** (300 baud). De FTX-1
  kan alle banden, dus het APRS-baken op 2 m werkt ook.
- **Main en Sub.** AX25Chat stelt de hoofdontvanger (VFO A / MAIN) in. Gebruik die voor packet.
- **Eigen APRS van de set.** De FTX-1 heeft zelf een APRS-modem en GPS. Zet het eigen APRS-baken van de set uit als
  AX25Chat het baken doet, anders zend je twee bakens.
- **Wordt hij niet gevonden?** Stuur het zoeklog (Set → Zoek mijn set → Zoeklog → Mailen). Daarin staat hoe de
  USB-poorten heten en wat de set op elke proef antwoordde.

### PTT testen: met en zonder toon (vanaf win-v0.86)

Zendt je set niet, of hoor je geen geluid? Op **Set → Handmatig instellen → PTT testen** staan twee knoppen die PTT en geluid los van elkaar testen.
Vanaf win-v0.87 kom je er ook met de link **Test dan de PTT** bij stap 4 (Testuitzending) en met **PTT testen** in het menu Set; het blok klapt dan vanzelf open.
Vanaf win-v0.91 blijft de pagina bij het gekozen onderdeel staan, ook als de lijst met geluidskaarten erboven later binnenkomt:

- **PTT (2 s):** de set gaat 2 seconden zenden, zonder geluid. Zendt hij niet, dan ligt het aan de besturing: de PTT-poort, de methode of de kabel.
- **PTT met toon (5 s):** de set zendt 5 seconden met de twee tonen van packet (bij 9600 baud die van 1200). Zendt hij wel maar hoor je
  niets op een andere ontvanger, dan ligt het aan het geluid: de geluidskaart of het zendniveau. Je kunt hierbij ook het zendniveau afstellen.

Zet eerst de set op een vrije amateurfrequentie, niet op 144,800 (daar zit APRS), met laag vermogen en een antenne of dummyload. Zet dan het
vinkje; zonder vinkje zendt AX25Chat niet. Na een gelukte test blijft het vinkje staan (vanaf win-v0.88), zodat je meteen de andere knop kunt proberen. Sla wijzigingen in de instellingen eerst op. De test zendt geen roepnaam; dat doet de testuitzending in stap 4 wel.

De set stopt vanzelf. Direwolf is tijdens de test even uit en start daarna weer; een BBS-verbinding valt dan weg. Blijft de set toch zenden,
zet hem dan uit: bij een portofoon komt dat vaak door het eigen zendsignaal op de USB-kabel. Bij **VOX** werkt alleen *PTT met toon*.

### Een portofoon aan een AIOC (Quansheng UV-K5)

De [AIOC](https://github.com/skuep/AIOC) (All-In-One-Cable) is een USB-kabel met geluidskaart en PTT voor portofoons met de stekker van Kenwood en
Baofeng, zoals de **Quansheng UV-K5** en de **Baofeng UV-5R**. AX25Chat herkent hem vanaf win-v0.83. Gebouwd met de gegevens van de maker; **met een
echte AIOC is het nog niet getest**.

1. Sluit de AIOC aan op de portofoon en de computer, en zet de portofoon aan. Druk op **Zoek mijn set**. Er verschijnt een voorstel **AIOC**.
   Op de AIOC wordt geen CAT geprobeerd: daar kan de portofoon kort van gaan zenden (dat deden oudere versies wel).
2. Kies je portofoon bij **Welke set hangt eraan?** (de Quansheng UV-K5 en UV-K1 staan er vanaf win-v0.86 in), of typ de naam, en klik op **Gebruiken en bewaren**.
3. Zet de portofoon op de packetfrequentie, bijvoorbeeld 144,800 voor APRS. Doe de luistertest en daarna de testuitzending.

**Besturing: AIOC.** De AIOC zendt als op zijn poort DTR aan staat en RTS uit. Direwolf krijgt daarom `PTT <poort> DTR -RTS` en `ARATE 48000`. Stel je
met de hand in, kies dan bij *Besturing* **AIOC**; met *RTS* zendt hij niet. Staat er *DTR*, dan maakt AX25Chat er vanaf win-v0.86 zelf *AIOC* van. Dit geldt vanaf firmware 1.2.0 van de AIOC.

Zet op de **Quansheng UV-K5** (namen uit de firmware van egzumer; andere firmware kan andere namen hebben):

| Menu | Stand | Waarom |
|---|---|---|
| W/N | **WIDE** | Op smal vervormt het signaal |
| BatSav | **OFF** | In de spaarstand mist de set het begin van een bericht |
| RxMode | **MAIN ONLY** | Anders luistert de set ook op de tweede frequentie |
| VOX | **OFF** | De AIOC regelt het zenden |
| RxCTCS en RxDCS | **OFF** | Met een toon of code blijft de set stil bij packet |
| Compnd, Scramb en Roger | **OFF** | Die vervormen het geluid of zenden een piep mee |
| Sql | **1** | Dan komen ook zwakke stations binnen |

- **Volume:** begin met de volumeknop laag en gebruik de luistertest.
- **De set blijft zenden, of de USB-verbinding valt weg:** je eigen zendsignaal komt op de USB-kabel. De maker van de AIOC noemt dit een bekend
  probleem met de antenne op de portofoon zelf. Zet het vermogen laag, gebruik een losse antenne op afstand en doe ferriet om de kabel.

### Instellingen op de Yaesu FTM-200/300/400/500 (DigiRig)

Getest met een **FTM-200D** en een **DigiRig Mobile** op Linux door PD3PAM (15-12-2026): ontvangen en zenden werken,
PTT via RTS van de DigiRig. De FTM-300, FTM-400 en FTM-500 hebben dezelfde DATA-aansluiting (DigiRig verkoopt één
kabel *Yaesu FTM Mini-DIN-10* voor de hele reeks), maar zijn **nog niet getest**, en de menunummers kunnen bij die
sets anders zijn: zoek dan op de naam (*DATA BAND*, *DATA SPEED*, *DATA SQL*).

**Geen CAT.** Hamlib kent geen enkele FTM-set, en de COM-poort van de FTM (menu 66 *COM PORT*) is alleen voor GPS-
en waypointgegevens, niet om de set te bedienen. Zoek mijn set vindt dus alleen de DigiRig: kies daarna bij
**Welke set hangt eraan?** de *Yaesu FTM-200D* (zie [Sets zonder CAT](#sets-zonder-cat-welke-set-hangt-eraan-vanaf-win-v039)).
De frequentie zet je met de hand op de set; zie [APRS-baken](#aprs-baken-je-positie-op-de-kaart) voor het baken
zonder CAT (alleen als de set zelf op 144,800 staat).

**De DATA-aansluiting** zit achter op de set: een 10-pins mini-DIN (uit de *FTM-200 Advance Manual*):

| Pin | Naam | Wat | Naar de DigiRig (TRRS) |
|---|---|---|---|
| 1 | PKD | Data in (geluid van de DigiRig naar de set) | **Ring 1** |
| 2 | GND | Massa | **Sleeve** |
| 3 | PSK (PTT) | Zenden | **Ring 2** |
| 4 | RX 9600 | Geluid uit voor 9600 baud (meer niveau) | (of deze op Tip, zie hieronder) |
| 5 | RX 1200 | Geluid uit voor 1200 baud (vast niveau) | **Tip** |
| 6 | PK SQL | Squelch-signaal | - |
| 7 | TXD | GPS-/seriële data | - |
| 8 | RXD | GPS-/seriële data | - |
| 9 | CTS | | - |
| 10 | RTS | | - |

Zo heeft PD3PAM zijn kabel gemaakt (pin 5 op Tip). Pin 4 geeft meer geluid, en Direwolf decodeert daar ook 1200 baud
uit; voor 9600 baud heb je pin 4 nodig. Een kant-en-klare kabel van DigiRig mag natuurlijk ook.

**Menu op de set** (nummers van de FTM-200D):

| Menu | Instelling | Waarom |
|---|---|---|
| **67 DATA BAND** | Twee regels: **APRS** (de APRS van de set zelf) en **DATA** (de DATA-aansluiting, dus AX25Chat). Zet **DATA** op de band waarop je packet doet, bijv. **A-BAND FIX** | Keuzes: *MAIN BAND*, *SUB BAND*, *A-BAND FIX* (bovenste band), *B-BAND FIX* (onderste band). Standaard **B-BAND FIX**: dan hoort en zendt AX25Chat op band B, ook als je naar A luistert. Kies geen *MAIN BAND*: dan gaat de DATA-aansluiting mee met de band die je op de set kiest (zie *Twee banden* hieronder) |
| **68 DATA SPEED** | **1200** (9600 als je 9600 baud doet) | Hoort bij het modem in AX25Chat |
| 69 DATA SQL | standaard laten (TX ON) | Gaat alleen over pin 6 (PK SQL) tijdens zenden; de DigiRig gebruikt die pin niet |
| 66 COM PORT | maakt niet uit | Alleen GPS/waypoints, geen CAT |

**Twee banden (A en B, dual receive).** De FTM-200D heeft **één ontvanger**: A en B kan hij niet tegelijk
ontvangen (zegt de handleiding). Menu 50 *DUAL RCV MODE* → *A-B DUAL RECEIVE* laat hem om de beurt naar A en B
luisteren; komt er op een band iets binnen, dan blijft hij daar even staan (menu 53 *SCAN RESUME*). Zendt AX25Chat
in die tijd, dan gaat dat uit op de band waar de set op dat moment staat (menu 52 *PRIORITY REVERT* **OFF**), of
altijd op het HOME-kanaal (*PRIORITY REVERT* **ON**). Voorbeeld: A = 144,925 (chat met PD4R), B = 144,800 (APRS).

- Je ziet in de Monitor stations van **beide** frequenties, maar alleen wat binnenkomt terwijl de set net op die band
  staat. De rest mis je.
- Antwoord je meteen op een station dat net binnenkwam, dan staat de set meestal nog op die band en gaat je antwoord
  (en de ack) daar uit. Zo kreeg PD3PAM op 15-12-2026 een ack van PA1ES (APRS op 144,800), terwijl A op 144,925 stond.
  Dat is toeval van het moment, geen keuze van AX25Chat: wacht je langer, of zendt het tekstbaken, dan gaat het uit op
  de band waar de set dan staat. AX25Chat kan de FTM niet bedienen (geen CAT) en weet niet welke band dat is.
- Een **BBS- of nodeverbinding** (bijv. met PD4R) gaat met dual receive slecht: de set mist pakketten en acks als hij
  net naar de andere band kijkt.
- **Betrouwbaar:** zet *DUAL RCV MODE* op **OFF** en menu 67 DATA BAND, regel **DATA**, op de band waarop je packet
  doet (bijv. **A-BAND FIX**). Dan hoort en zendt AX25Chat alleen op die frequentie. Wil je APRS op 144,800, zet die
  band dan op 144,800 en kies bij *Station* ook 144,800 (zie het APRS-baken zonder CAT).
- Met *MAIN BAND* bij DATA BAND volgt de DATA-aansluiting de band die je op de set kiest; met *A-* of *B-BAND FIX*
  ligt hij vast.

**Overige instellingen en valkuilen**

- **Gewone FM, geen AMS.** Staat er *FM* met een streepje (AMS, automatische keuze tussen FM en C4FM digitaal), zet
  de mode dan op gewone FM. In AMS of DN gaat packet niet goed.
- **Ontvangstniveau.** Op de DATA-aansluiting is het niveau vast: de volumeknop doet niets. Regel het met de schuif
  **Ontvangstniveau** (Set → 3 Luistertest, of bij *Geluidsniveau en testuitzending*), en meet met signaal (bijv. op 144,800).
- **Kabel solderen.** De tekening van de aansluiting in de handleiding is van voren gezien. Aan de soldeerkant van
  de stekker zie je de pinnen in **spiegelbeeld**. PD3PAM soldeerde zijn eerste kabel gespiegeld; controleer het met
  een meter voordat je gaat testen.
- **TX Power grijs.** Op 144,925 stond bij PD3PAM de zendstand (TX Power) grijs en kon hij niet kiezen. Na een
  reset van de set was dat weg.
- **Eigen APRS van de set.** De FTM-200D heeft zelf APRS en GPS. Zet het eigen APRS-baken van de set uit als
  AX25Chat het baken doet, anders zend je twee bakens.

### Geen verbinding met de set via CAT (rigctld)

Zie je op tabblad Set *Geen verbinding met de set via CAT: geen verbinding met rigctld*, klap dan het regeltje
**rigctld: ...** eronder open. Daar staat hoe rigctld (het programmaatje dat de CAT-poort bedient) ervoor staat en
wat hij als laatste in zijn logboek schreef:

- **draait**: rigctld gaat pas luisteren als de set geantwoord heeft. Vlak na *Zoek mijn set*, *Toepassen* of
  *Herstart* wacht de Radio-pagina daarom zelf tot 20 seconden op rigctld (*De set wordt uitgelezen…*). Zie je de
  melding daarna toch, ververs de pagina dan nog eens; blijft hij, kijk dan naar de logregels.
- **start op** of **gestopt met een fout**: hij start om de 5 seconden opnieuw, omdat de set niet antwoordt op die
  poort of snelheid. De logregels zeggen waarom (bijv. *Communication timed out*, *Permission denied*, *Device or
  resource busy*). Kijk ook bij *CAT-poort bezet door een ander programma* hieronder.
- **staat uit**: start hem op Status → Diensten met *Herstart*.

Op de PC staat hetzelfde logboek ook in een bestand: Linux `~/.local/share/ax25chat/logboek/ax25chat-rigctld.log`,
Windows `%APPDATA%\AX25Chat\logboek\ax25chat-rigctld.log`.

### CAT-poort bezet door een ander programma

Een COM-poort kan maar door **één programma tegelijk** open zijn. Staat Ham Radio Deluxe (HRD), WSJT-X, JTDX,
flrig, OmniRig, een logprogramma of een andere *rigctld* open, dan kan AX25Chat niet bij de CAT van de set. Chatten
werkt dan vaak wél (zenden gaat via de tweede poort of VOX), maar de set springt niet naar 144,800 voor het
APRS-baken en wordt niet teruggezet als je aan de knop draait.

AX25Chat kijkt daar vanaf win-v0.25 zelf naar:

- **Bij Zoek mijn set** kijkt hij eerst of de CAT-poort vrij is. Is hij bezet, dan probeert hij niets op die poort
  en zegt hij welk programma het waarschijnlijk is, bijvoorbeeld: *COM5 is bezet door Ham Radio Deluxe (HRD). Sluit
  dat programma (kijk ook rechtsonder bij de klok) en probeer het opnieuw.* In het zoeklog staat *overgeslagen:
  poort bezet*.
- **Tijdens gebruik**: antwoordt de set niet via CAT (tabblad Set), dan kijkt AX25Chat of de poort bezet is
  en noemt hij het programma. Na het sluiten van dat programma probeert AX25Chat het vanzelf opnieuw (rigctld start
  elke 5 seconden opnieuw); je hoeft niets te doen.

Hoe weet AX25Chat welk programma het is? Op Linux en de Pi ziet hij precies welk proces de poort openheeft. Windows
vertelt dat niet; daar noemt AX25Chat de bekende CAT-programma's die op dat moment draaien (HRD, WSJT-X, JTDX,
flrig, OmniRig, Log4OM, N1MM, een andere rigctld ...). Staat er niets bij, dan is het een programma dat AX25Chat
niet kent: kijk rechtsonder bij de klok en in Taakbeheer.

**Ham Radio Deluxe sluiten.** Sluit HRD helemaal (ook *HRD Logbook* en *DM-780* als die de set via HRD gebruiken).
HRD start soms mee met Windows: kijk dan rechtsonder bij de klok (pijltje ^), rechtsklik op het HRD-icoon en kies
afsluiten. Wil je HRD en AX25Chat tegelijk gebruiken: dat kan niet op dezelfde COM-poort.

**Waar zie je in HRD de COM-poort en de snelheid?** Niet nodig voor AX25Chat (Zoek mijn set vindt het zelf), maar
handig om te vergelijken. Open in HRD het venster **Connect**: dat verschijnt bij het starten van HRD Rig Control,
of als je bovenin op **Disconnect** klikt. Op het tabblad **New** (of bij je opgeslagen set onder **Presets**) staan:

- **Radio**: bijv. *FT-991A*;
- **COM Port**: bijv. *COM5*. Dat is de *Enhanced COM Port* van de set;
- **Speed**: bijv. *38400*. Dat moet gelijk zijn aan menu 031 (FT-991A) of 038 (FTDX3000) op de set;
- **CTS / DTR / RTS**: vinkjes voor de handshake. Werkt HRD alleen zonder vinkje bij CTS, dan is *Geen handshake,
  RTS aan* bij AX25Chat waarschijnlijk ook nodig (Zoek mijn set probeert dat vanzelf).

Sluit HRD daarna, en doe in AX25Chat **Zoek mijn set**.

**Zelf kijken welke COM-poorten de set heeft**: druk op Windows-toets + X, kies **Apparaatbeheer**, open
**Poorten (COM & LPT)**. Bij een FT-991A of FTDX3000 staan daar twee regels, bijvoorbeeld *Silicon Labs Dual CP2105
USB to UART Bridge: Enhanced COM Port (COM5)* en *... Standard COM Port (COM6)*. Staan ze er niet, of staat er bij
*Andere apparaten* een *CP2105* met een geel uitroepteken, dan ontbreekt de driver: installeer de *Virtual COM Port
Driver* van de site van Yaesu (of de *CP210x*-driver van Silicon Labs).

### Wat Zoek mijn set overslaat (vanaf win-v0.38)

Elke mislukte CAT-proef kost tot 4 seconden, en het zoeken stopt na anderhalve minuut. Daarom slaat Zoek mijn set over
wat zeker geen radio is:

- **Microcontrollerbordjes** op een COM-poort: ESP32 (bijv. een LoRa- of Meshtastic-bordje, USB-chip 303a),
  Raspberry Pi Pico, Arduino, Adafruit, Nordic nRF en Seeed. In het zoeklog staat *CAT proberen: nee (geen radio: …)*.
  Ze komen ook niet in de voorstellen.
- **Yaesu HRI-200 (WIRES-X)**, vanaf win-v0.80: AX25Chat herkent dit kastje aan zijn naam en stuurt er niets naartoe, want er
  hangt een andere set aan. Je mag het aangesloten laten.
- **Een poort die niet reageert**, vanaf win-v0.80: blijft Hamlib op een poort hangen, dan slaat Zoek mijn set hem over en
  staat dat in beeld. Is het je set niet, trek dan de USB-kabel van dat apparaat los en zoek opnieuw.
- **Een interface zonder set (SCU-17)** wordt niet overgeslagen: hij heeft dezelfde USB-chip als een FT-991A, en alleen aan het
  uitblijven van antwoord is te merken dat er geen set aan hangt. Vanaf win-v0.81 probeert Zoek mijn set zulke poorten om de
  beurt, zodat je set niet hoeft te wachten. Je mag de interface aangesloten laten; het zoeken duurt dan wel wat langer.
- **Webcams**: de microfoon van een webcam (bijv. *Webcam C170*) is geen geluidskaart van een set en wordt geen
  voorstel *USB-geluidskaart (PTT via VOX)* meer.
- **Tweede ronde zonder handshake** (FT-991/991A, FTDX3000, TS-2000 …): alleen nog op een poort die als Yaesu of Icom
  herkend is, of waar de naam het model zegt. Op een onbekend serieel apparaat probeert AX25Chat elk model één keer.

De voorstellen staan in volgorde van wat het beste werkt: eerst een set met CAT, dan een DigiRig, dan een herkende
set zonder CAT (PTT via RTS) en als laatste een losse USB-geluidskaart (VOX).

### Zoekcode van RigReady (Linux-PC, Windows en Raspberry Pi)

[RigReady](https://github.com/ieddev/rigready) heeft dezelfde knop **Zoek mijn set** als AX25Chat. Om het zoeken maar op één
plek bij te houden, gebruikt AX25Chat de zoekcode van RigReady, als vaste kopie. Je hoeft RigReady daarvoor niet te
installeren. Dat geldt op een **Linux-PC**, op **Windows** (vanaf win-v0.82) en op de **Raspberry Pi**. De knop, de stappen en je bewaarde profielen blijven hetzelfde.

Wat je ervan merkt:

- **Meer sets bij hun naam gevonden:** Icom IC-7200, IC-7410, IC-7600 en IC-7610, en Yaesu FT-450, FT-710, FT-891, FT-950,
  FT-2000, FTDX10, FTDX101D, FTDX101MP, FTDX1200 en FTDX5000. Ze staan ook bij Handmatig. Dit zijn HF-sets zonder 2 m, dus
  packet doe je er op HF mee (300 baud). Ze zijn nog niet met echte sets getest.
- **Voorzichtiger met Yaesu:** het oude zoeken opende elke Yaesu als FT-991. Hamlib zet dan een menu om dat bij bijvoorbeeld
  een FTDX3000 iets anders betekent. Dat gebeurt niet meer.
- **FT-817, 818, 857 en 897:** deze sets geven allemaal hetzelfde antwoord. Het voorstel heet daarom *Yaesu FT-817, 818, 857 of
  897* en vraagt **Welke set is het?** Kies daar je eigen set; pas dan werkt **2 Gebruiken en bewaren**.
- **Xiegu G90:** wordt gevonden en gemeld, maar AX25Chat kan hem nog niet gebruiken.
- **Je ziet dat hij bezig is** (vanaf win-v0.82): onder de knop draait een rondje, met hoe lang het zoeken al duurt, wat AX25Chat nu
  probeert (bijvoorbeeld *COM8: Yaesu op 38400 baud proberen*) en welke sets al gevonden zijn. Dat werkt ook op de Pi.
- **Een set kiezen duurt even.** Na *Gebruiken en bewaren* draait er weer een rondje en staan de andere knoppen uit tot de set klaar is.
  De luistertest en de testuitzending wachten daar ook op. Bij de uitslag van de luistertest staat met welke set en geluidskaart gemeten is.
- **Te zacht bij een FT-817, 818, 857 of 897:** het geluid uit de DATA-aansluiting heeft een vast niveau. De volumeknop doet niets en
  er is geen menu voor. Draai de knop *RX* op de SCU-17 hoger, of zet het opnameniveau in Windows hoger.
- **Te hard bij een SCU-17:** zet eerst in Windows *Audioverbeteringen* uit, want die veranderen het niveau flink (gemeten met een FT-818: 69
  met Audioverbeteringen aan, 169 met uit). Draai daarna de knop *RX* op de SCU-17 een stukje terug en doe de luistertest opnieuw, tot
  het goed is.
- **Meer sets tegelijk aan de computer** mag, maar dan duurt het zoeken langer: op een poort die niet antwoordt, wacht AX25Chat bij elke
  poging 4 seconden. Een FT-818 aan een SCU-17 kost het meest, omdat de SCU-17 er via USB uitziet als een FT-991A.
- **In het zoeklog** staat bij *Zoekcode* welke code gezocht heeft: *RigReady* met een versienummer, of *AX25Chat*.

**Terug naar het oude zoeken:** vindt AX25Chat je set niet meer, en lukte het eerst wel? Sluit AX25Chat en start hem eenmalig
in een terminal met het oude zoeken:

```bash
AX25CHAT_ZOEKCODE=oud ax25chat
```

Op Windows sluit je AX25Chat, open je **Opdrachtprompt** (typ `cmd` in het Startmenu) en plak je deze twee regels:

```
set AX25CHAT_ZOEKCODE=oud
"%LOCALAPPDATA%\Programs\AX25Chat\AX25Chat.exe"
```

De volgende keer dat je gewoon start, zoekt hij weer met de code van RigReady.

Op de **Raspberry Pi** draait AX25Chat als dienst. Log in via ssh en plak deze regels:

```bash
sudo mkdir -p /etc/systemd/system/ax25chat-web.service.d
printf '[Service]\nEnvironment=AX25CHAT_ZOEKCODE=oud\n' | sudo tee /etc/systemd/system/ax25chat-web.service.d/zoekcode.conf
sudo systemctl daemon-reload && sudo systemctl restart ax25chat-web
```

Dat blijft zo, ook na een herstart. Weer zoeken met de code van RigReady:

```bash
sudo rm /etc/systemd/system/ax25chat-web.service.d/zoekcode.conf
sudo systemctl daemon-reload && sudo systemctl restart ax25chat-web
```

Stuur in dat geval van allebei het [zoeklog](#zoeklog-als-je-set-niet-gevonden-wordt), dan is te zien wat er verschilt.

### Zoeklog: als je set niet gevonden wordt

Elke keer dat je op **Zoek mijn set** tikt, schrijft AX25Chat een zoeklog. Daarin staat:

- de versie van AX25Chat en of het een Pi, Linux-PC of Windows is, met de versie van Hamlib en Direwolf;
- alle USB-geluidskaarten en seriële poorten (COM-poorten) die het systeem ziet, met hun naam, VID:PID en USB-plek;
- hoe AX25Chat ze per USB-hubje bij elkaar zet, en welke CAT-modellen hij op welke poort wil proberen;
- elke poging: model, snelheid, hoe lang het duurde en wat Hamlib antwoordde (bijv. *Communication timed out*);
- wat er uiteindelijk gevonden en voorgesteld is.

Je vindt het op het tabblad **Set → Zoek mijn set**, onder de knop, bij *Zoeklog van de laatste keer zoeken*. Is er
geen set met CAT gevonden, dan staat het daar meteen open.

**Versturen naar de maker** (vanaf win-v0.78): onder het log staat een vakje waarin al staat wat Zoek mijn set vond.
Vul je set (merk, type) in, hoe hij aangesloten is en wat er (nog) misgaat, eventueel je e-mailadres, en tik op
**Versturen naar de maker**. Meer hoef je niet te doen. Het gaat net als [Probleem melden](#probleem-melden-vanaf-win-v076):
via ied.nl, zonder mailprogramma, met het zoeklog en de logboeken erbij. Daarna kom je terug bij Zoek mijn set met
*Dank je, je melding is verstuurd*.

Lukt versturen niet (geen internet, of ied.nl even niet bereikbaar), dan ga je naar Status → Probleem melden met je
tekst er nog in. Daar staan dan **Opnieuw versturen**, **Opslaan als bestand** (`ax25chat-probleem.txt`, met het
zoeklog erin) en **Zelf mailen**. Vanaf win-v0.79 staan Kopiëren, Opslaan en Zelf mailen niet meer bij het zoeklog
zelf, zodat het niet lijkt alsof je na het versturen ook nog moet mailen.

Het zoeklog staat ook als bestand op de Pi of PC, in de map `logboek`: op de Pi `~/ax25chat/logboek/zoeklog.txt`,
op Linux `~/.local/share/ax25chat/logboek/zoeklog.txt` en op Windows `%APPDATA%\AX25Chat\logboek\zoeklog.txt`.
Er staan geen wachtwoorden in, wel de namen en serienummers van je USB-apparaten.

### Set controleren: menu-instellingen uitlezen (vanaf win-v0.51)

Bij een aantal sets kan AX25Chat via CAT in het menu kijken of de packet-instellingen goed staan. Veel problemen
(geen geluid, niet zenden) komen door één verkeerde menu-instelling, bijvoorbeeld bij de FT-991A *075 FM OUT LEVEL* te
laag of *077 FM PKT PORT SELECT* niet op USB.

- **Wanneer**: vanzelf bij **Zoek mijn set** (het resultaat staat in het voorstel, boven *Instellingen op de set*),
  en later met de knop **Set controleren** in het bovenste blok van Set.
- **Ook vanzelf** (vanaf win-v0.57, vaker vanaf win-v0.58): bestuurt AX25Chat de set via CAT (rigctld), dan leest hij
  het menu ongeveer een halve minuut na het starten uit, en opnieuw na een andere set, poort, PTT, modem of mode.
  Zolang de webpagina (of het venster) open is, kijkt hij daarna zelf opnieuw: **elke minuut** als er iets afwijkt
  (zet je het goed, of kies je de goede preset, dan verdwijnt de strook binnen een minuut) en **elk kwartier** als
  alles goed stond (kies je een andere preset, bijvoorbeeld voor FT8, dan zie je dat binnen een kwartier). Niet terwijl
  het APRS-baken de set even op 144,800 heeft.
  Staat er iets anders dan aangeraden, dan verschijnt op **Chat** een oranje strook *"2 menu-instellingen van je set
  staan niet goed (…) · Bekijk"*. **Bekijk** opent Set met de uitslag; **Verbergen** laat de strook in deze browser weg
  tot er iets anders afwijkt. De laatste uitslag blijft op Set staan (*Laatst uitgelezen: …*). Heb je het menu
  aangepast en wil je niet wachten, druk dan op *Set controleren*: staat alles goed, dan verdwijnt de strook meteen. Bij PTT via RTS/DTR leest
  AX25Chat niet vanzelf (Direwolf houdt de poort dan bezet), wel met de knop.
- **Alleen lezen**: AX25Chat verandert niets in het menu van de set. Staat iets anders dan aangeraden, dan zie je een
  oranje regel met de waarde, wat aangeraden is en waar je het in het menu vindt. Pas het zelf aan op de set en druk
  daarna nog eens op *Set controleren*.
- **Welke sets**: alleen sets met CAT die hun menu via CAT laten uitlezen. Nu: **FT-991 / FT-991A**, **IC-9700** en
  **IC-7300**; komt er in de setprofielen een set met controles bij, dan werkt het daar meteen ook (ook de strook op Chat). Sets zonder CAT (UV-5R, GM-340) en de FT-817/818 (geen menu-opdracht via CAT) vallen af.
- **Wat**: alleen wat bij de gekozen mode, PTT en modem hoort. FT-991A in DATA-FM: 075 FM OUT LEVEL (55–70),
  077 FM PKT PORT SELECT (USB), bij PTT via CAT 074 FM MIC SELECT (REAR), 079 FM PKT MODE (1200 of 9600), 078 FM PKT TX GAIN (alleen laten zien) en bij PTT
  via RTS 076. Op HF in DATA-USB: 062, 070, 071, 072 en 073. IC-9700/IC-7300: DATA MOD (USB), USB SEND (OFF bij PTT
  via CAT, op Windows bij de IC-9700 ook USB(B) RTS; RTS bij PTT via RTS), USB MOD Level (20–80%), USB AF Output Level (alleen laten zien) en CI-V USB Port
  (Unlink).
- Regels met een **·** laten alleen de waarde zien (bijvoorbeeld het ontvangstniveau: dat stel je af met de
  luistertest). Een **?** betekent dat de set geen antwoord gaf; dat is geen fout van de set.
- De controles staan in de **setprofielen** op ied.nl (veld *Controles* per set), en ook in AX25Chat zelf voor als er
  geen internet is. Een nieuwe set of controle kan er dus bij zonder nieuwe versie van AX25Chat. Hoe zo'n regel eruitziet:
  zie *docs/BEHEER.md* in github.com/ieddev/setprofielen.
- Het zoeklog heeft een blok *Set controleren* met alle waarden (`ok`, `!!` = anders dan aangeraden, `?` = geen antwoord),
  met tussen [ ] het getal dat de set zelf antwoordde (vanaf win-v0.53). Klopt de naam niet met het display van de set,
  stuur dan het zoeklog: bij de FT-991A bleek 077 = USB als 1 terug te komen, niet als 2 zoals de CAT-handleiding zegt.
- Werkt het via Hamlib: de vraag gaat ruw naar de set (Hamlib-opdracht `W`), via rigctld als die draait, anders met
  een losse rigctl. Staat bij een Icom *CI-V USB Echo Back* aan, dan vraagt AX25Chat het nog één keer (duurt iets langer).

### Setprofielen: gedeelde instellingen per set

Op ied.nl staat een gedeelde lijst met **setprofielen**: per transceiver de instellingen die bij een echte gebruiker
werkten (Hamlib-model, CAT-snelheid, handshake, PTT-methode en -poort, mode, modem en geluidskaart), met de
menu-instellingen op de set als tips. Zo hoeft een nieuwe set geen nieuwe versie van AX25Chat meer te kosten: de maker
zet hem in de lijst en Zoek mijn set kent hem meteen. De lijst wordt beheerd in een eigen project,
[ieddev/setprofielen](https://github.com/ieddev/setprofielen), dat Noodnet en WeSC ook gaan gebruiken.

**Wat AX25Chat ermee doet (vanaf win-v0.32):**

- **Bij Zoek mijn set** haalt AX25Chat eerst de nieuwste lijst op. Is er geen internet (de Pi op zijn eigen hotspot),
  dan gaat hij na hooguit een paar seconden verder met de lijst die hij al had. AX25Chat heeft ook een lijst bij zich
  (van de dag dat deze versie uitkwam), dus het werkt ook als hij nog nooit online is geweest.
- **De profielen voor jouw set worden als eerste geprobeerd.** AX25Chat herkent de set aan de USB-chip (VID:PID) en de
  naam van de poort: bij een Icom staat het model in de naam (*IC-9700*), bij een Yaesu met een CP2105 passen meerdere
  sets en maakt het antwoord op `ID;` het daarna precies. In het zoeklog staat per poort *setprofielen eerst: …* en
  achter de proef *(uit setprofiel)*.
- **Het voorstel** krijgt de mode en het modem uit het profiel, en het blok **Instellingen op de set** met de
  menu-instellingen (bijvoorbeeld *USB SEND: OFF*, *CI-V USB Port: Unlink from [REMOTE]*). Die tips zie je ook als
  de set wel herkend wordt maar (nog) niet op CAT antwoordt.
- Profielen die nog niet bevestigd zijn (pas door één station gemeld) krijgt AX25Chat niet. Profielen die pas in een
  nieuwere Hamlib werken (de FTX-1 vanaf 4.7) krijgt hij alleen als zijn Hamlib nieuw genoeg is.
- Er wordt **niets over jou of je set verstuurd**. Bij het ophalen gaan alleen de versie van AX25Chat, het soort
  toestel (Pi, Linux of Windows) en een **willekeurig nummer** mee (vanaf win-v0.33). Daarmee kan de maker anoniem
  tellen hoeveel stations de lijst gebruiken. Het nummer maakt AX25Chat één keer (`setprofielen-id.txt` in de
  gegevensmap) en het zegt niets over wie je bent. Weggooien mag: dan maakt AX25Chat een nieuw nummer. Je eigen
  instellingen delen kan ook, maar alleen als je dat zelf aanzet (zie hieronder).

**Instellen:** Set → Zoek mijn set → **Setprofielen (gedeelde instellingen per set)**.

| Knop of vinkje | Wat het doet |
|---|---|
| **Setprofielen gebruiken** + Opslaan | Aan (standaard): zoals hierboven. Uit: AX25Chat haalt niets op en Zoek mijn set gebruikt alleen wat in AX25Chat zelf staat |
| **Vragen of ik werkende instellingen wil delen** + Opslaan | Aan (standaard, vanaf win-v0.40): AX25Chat vraagt of je wilt delen (zie *Je instellingen delen*); er gaat pas iets weg als je op een knop tikt. Uit: AX25Chat vraagt het niet meer |
| **Lijst nu bijwerken** | De lijst nu ophalen (ook handig om te zien of ied.nl bereikbaar is) |
| *Lijst: …* | Welke lijst er gebruikt wordt: *opgehaald van ied.nl* of *meegeleverd met deze versie*, met de datum en het aantal sets en profielen |

#### Je instellingen delen (vanaf win-v0.34; vanzelf gevraagd vanaf win-v0.40)

Werkt jouw set met AX25Chat, dan kun je andere gebruikers met dezelfde set helpen: je meldt dat deze
instellingen werken. Na twee meldingen van verschillende stations (of na goedkeuring door de maker) staan ze in de
lijst, en dan stelt Zoek mijn set die set bij iedereen meteen goed in. Een **nieuwe set** (die AX25Chat nog niet kent en
die je met *Handmatig instellen* aan de praat kreeg) komt zo ook in de lijst: de maker krijgt er een mailtje van.

AX25Chat vraagt het je op drie plekken, zolang je deze instellingen nog niet deelde:

- **Bovenaan het tabblad Set**: het blok **Werkt je set? Help anderen: deel het**. Dat staat er ook als je
  geen testuitzending doet (lukt chatten, dan werkt de set ook). Na het delen staat er een minuut *Al gedeeld op …*,
  daarna verdwijnt het blok, ook na opnieuw starten. AX25Chat vraagt het pas weer als je de set anders instelt
  (ander model, snelheid, PTT, mode of modem) of een andere set kiest.
- **Na een testuitzending**: stap 5 **Werkte het?**
- **Op Chat**: is de set al 10 minuten zo ingesteld, dan staat boven de chat een oranje strook *Werkt je set goed?
  … deel je instellingen*. Die brengt je naar het blok op Set. **Later** verbergt de strook een week (in
  deze browser).

Zo deel je:

1. Open *Wat er verstuurd wordt* om precies te zien wat er meegaat.
2. Wil je op de **deelnemerslijst** op ied.nl? Vul dan je roepnaam in (vanaf win-v0.84). Het veld is altijd leeg en mag leeg
   blijven; je melding telt net zo goed.
3. Tik op **Ja, het werkt: delen** (de set zendt en het packet-geluid klinkt schoon, of chatten lukt) of op
   **Nee, het werkt niet: delen**. Pas dan gaat de melding naar ied.nl. Tik je nergens op, dan gebeurt er
   **niets**: AX25Chat verstuurt nooit iets zonder dat je op Ja of Nee tikte.

**De deelnemerslijst.** Vul je je roepnaam in en tik je op *Ja*, dan komt hij met je set op ied.nl te staan, voor iedereen te lezen, nadat de
maker hem heeft nagekeken. Een SSID of `/P` laat AX25Chat weg. Bij *Nee* gaat je roepnaam niet mee. Deelde je deze set al zonder roepnaam? Doe
dan een testuitzending: bij stap 5 *Werkte het?* kun je nog eens delen, nu met je roepnaam. Dat vervangt je vorige melding. Van de lijst af kan altijd,
met een berichtje via het contactformulier op ied.nl.

**Geen internet**, bijvoorbeeld omdat de Pi op zijn eigen hotspot staat? Tik dan gewoon op Ja of Nee. AX25Chat bewaart je antwoord (met je roepnaam, als je die invulde), ook
als je de Pi uitzet, en verstuurt het binnen ongeveer 5 minuten nadat er weer internet is. Dat is bijvoorbeeld als je op Status de hotspot
tijdelijk uitschakelt om bij te werken. Tot dan staat bij de set *Je antwoord is bewaard*, met de knop **Toch niet versturen**. Daarna
staat er een groene regel dat het verstuurd is, of een rode als ied.nl het niet aannam, tot je op **Gezien** tikt. Van een tweede antwoord
over dezelfde set vanaf dezelfde Pi of PC komt geen nieuw profiel op ied.nl: het vervangt je eerste. Zet je het
vinkje *Vragen of ik werkende instellingen wil delen* uit, dan vervalt een bewaard antwoord ook.

Wil je niet gevraagd worden? Zet op Set → Zoek mijn set → Setprofielen het vinkje **Vragen of ik werkende instellingen
wil delen** uit en tik op **Opslaan**. Dan vraagt AX25Chat het nergens meer (ook niet na een nieuwe versie). Tot
win-v0.39 stond dit vinkje standaard uit.

Wat er meegaat: het Hamlib-model, de CAT-snelheid en handshake, hoe er gezonden wordt (CAT, of RTS op poort A/B), mode,
modem, TXDELAY, de naam van de geluidskaart, de USB-chip van de CAT-poort (**zonder serienummer**), de versie van
AX25Chat en Hamlib, het soort toestel (Pi, Linux, Windows) en het willekeurige installatienummer. **Nooit** de
naam van je computer of een serienummer, en je roepnaam alleen als je die zelf invult. Per installatie telt één stem per profiel: deel je later nog
eens (bijv. eerst *werkt niet*, na een andere instelling *werkt*), dan vervangt dat je vorige melding. AX25Chat
onthoudt wat je deelde (`setprofielen-gedeeld.json` in de gegevensmap) en zegt *Al gedeeld op …*.

#### Sets zonder CAT: Welke set hangt eraan? (vanaf win-v0.39)

Bij een **DigiRig**, een **losse USB-geluidskaart** (VOX) of een eigen PTT-kabel ziet AX25Chat alleen dat kastje, niet
de set erachter (een UV-5R, GM-340, FT-2980 …). Daarom vraagt AX25Chat het je:

- **In het voorstel na Zoek mijn set** staat **Welke set hangt eraan?** Kies je set uit de lijst (die komt uit de
  setprofielen) of typ de naam als hij er niet bij staat. Bovenaan de lijst staan de sets waarvan andere gebruikers al
  werkende instellingen met dit kastje deelden; onder *Sets met een DigiRig die bij anderen werken* zie je per set de
  PTT, TXDELAY, het modem en de instellingen op de set (bijv. squelch). Kies je zo'n set, dan neemt AX25Chat bij
  **Gebruiken en bewaren** de TXDELAY en het modem van dat profiel over. Kies je niets (*weet ik niet*), dan blijft het
  voorstel zoals het was.
- **Bij Werkt je set? / Werkte het?** staat dezelfde vraag; wat je bij het voorstel
  koos, staat er al. Delen kan pas als je een set kiest of intypt. Wat je kiest, onthoudt AX25Chat (`radio.json`,
  ook in het profiel bij 2 Gebruiken, Mijn sets).

Wat er dan meegaat: de naam van de set (zoals gekozen of getypt), hoe hij aangesloten is (*digirig*, *geluidskaart* of
*anders*), PTT (RTS, DTR of VOX), modem, TXDELAY, de naam van de geluidskaart en bij een DigiRig de USB-chip (zonder
serienummer). Een set die nog niet in de lijst staat, komt er pas in als de maker hem heeft nagekeken. Zo ontstaan
profielen als *Baofeng UV-5R + DigiRig* waar anderen uit kunnen putten. Bij RTS op een Icom of Yaesu (die heeft CAT)
vraagt AX25Chat niets: gebruik daar Zoek mijn set met CAT.

De opgehaalde lijst staat in de gegevensmap als `setprofielen.json` (op de Pi `~/ax25chat`, op Linux
`~/.local/share/ax25chat`, op Windows `%APPDATA%\AX25Chat`). Weggooien mag: dan gebruikt AX25Chat weer de meegeleverde
lijst tot de volgende keer ophalen.

## Chatten

Open **http://10.42.0.1** (tabblad **Chat**, zonder inloggen).

- **CQ (iedereen)**: een bericht aan iedereen. Gaat één keer de lucht in, zonder bevestiging.
  Roept een ander CQ met een gewone packetterminal (losse tekst aan `CQ`, zonder APRS), dan staat dat hier ook, met
  *gewone tekst* eronder. Zo'n terminal stuurt op een bericht in een gesprek geen bevestiging terug. Antwoord dus bij CQ,
  of maak verbinding op het tabblad BBS. Komt dezelfde tekst binnen een uur steeds terug (een baken), dan staat hij er
  één keer in, met de laatste tijd. Tekst aan andere adressen, zoals `ID` of `BEACON`, blijft alleen in de Monitor.
- **+ Nieuw gesprek**: vul de roepnaam van het tegenstation in (met SSID als die er een heeft, bijv. PA1ABC-9).
  Je bericht wordt herhaald tot het tegenstation het bevestigt: eerst *verzonden*, dan *bevestigd ✓✓*.
  Komt er na 5 keer geen bevestiging, dan staat er *niet bevestigd* met een knop **Opnieuw**.
  Antwoordt het tegenstation niet, dan kun je het herhalen eerder afbreken met **Stop**. Komt er daarna toch nog
  een bevestiging binnen, dan staat het bericht alsnog op *bevestigd*.
- **Monitor**: alles wat de Pi hoort, ook APRS-posities en berichten tussen anderen. Als je op **Chat** tikt,
  opent de Monitor meteen, zodat je ziet wie er doorkomt. Tik op CQ of een gesprek om een bericht te sturen;
  een nieuw bericht in een gesprek zie je aan het puntje achter de naam. (Via *Bericht sturen* op de kaart
  opent meteen het gesprek met dat station.)
- **Wissen** (rechtsboven in elk scherm): maakt dat scherm leeg. Alleen de berichten gaan weg; je instellingen,
  Station en Mijn frequenties blijven staan. Een bericht dat nog verzonden of herhaald wordt, blijft staan.

**Melding over Direwolf bovenaan Chat**: Direwolf (het modem) komt soms pas een poosje na AX25Chat op, vooral
op een PC: eerst moet de CAT-verbinding met de set er zijn, en op Windows start Direwolf soms een keer opnieuw.
Daarom staat er de eerste minuut na het starten een **oranje** melding *Direwolf start nog op*. Zodra Direwolf
draait, verdwijnt die melding vanzelf, zonder dat je de pagina hoeft te verversen. Draait Direwolf na die minuut
nog steeds niet, of stopt hij later, dan wordt het de **rode** melding *Direwolf draait niet* (kijk dan bij
**Status**: Diensten en het log van Direwolf). Komt Direwolf daarna alsnog op (hij wordt steeds opnieuw
gestart), dan verdwijnt ook de rode melding vanzelf. AX25Chat kijkt elke paar seconden zolang er een pagina of
de app openstaat.

Het tegenstation kan AX25Chat gebruiken, maar ook APRSdroid, een Kenwood TH-D74/TM-D710, een Yaesu met
APRS of een ander APRS-programma: die zien je bericht als gewoon APRS-bericht. Spreek dan wel dezelfde
frequentie af (bijv. 144,800 of een van de kanalen 144,850 - 144,950).

**Digipeaterpad** (tabblad Radio, Station): leeg = alleen rechtstreeks. Vul `WIDE1-1` in om via een
digipeater verder te komen. Op 144,800 doen de APRS-digipeaters dat; op de andere kanalen meestal niet.

**Hoe kwam een bericht binnen?** Onder een ontvangen bericht staat, naast de tijd, hoe het bij je kwam:

- niets: **rechtstreeks** van het tegenstation;
- *via PI1APA*: een **digipeater** heeft het herhaald (*via een digipeater* als die zijn roepnaam niet in het pad
  zette);
- *via internet (iGate PD0XYZ-10)*: het bericht is via internet (APRS-IS) gestuurd, bijv. vanaf aprs.fi of een
  APRS-app op een telefoon, en een **iGate** bij jou in de buurt heeft het op 144,800 de lucht in gestuurd. Het
  bericht staat bij de echte afzender (niet bij het iGate) en AX25Chat bevestigt het aan die afzender; het iGate
  stuurt die bevestiging weer door naar internet. In de Monitor zie je zo'n bericht zoals het binnenkwam: van het
  iGate, met `}` ervoor.

Zo kan iemand die niet in de buurt is je toch een APRS-bericht sturen, zolang je op 144,800 luistert en een iGate
je kan horen. Ook de app toont dit onder het bericht.

## BBS (connected mode)

Op het tabblad **BBS** maak je verbinding met een bestaande BBS of een ander packetstation, bijvoorbeeld
PD4R-1. AX25Chat is zelf geen BBS: het is je terminal. Er is steeds één verbinding tegelijk.

1. **BBS toevoegen**: roepnaam (met SSID), een naam en de frequentie. Kies de frequentie uit de lijst; mode
   en snelheid komen van **Mijn frequenties** (tabblad Radio). Zet de frequentie van de BBS daar dus eerst
   neer, bijv. 144,925 FM-D 1200 baud. *Frequentie niet wisselen* = op de frequentie blijven die nu ingesteld is.
   Dezelfde roepnaam mag vaker in de lijst, met een andere frequentie: een node als PD4R-12 heeft ingangen op
   meerdere banden. Dezelfde roepnaam met dezelfde frequentie nog eens toevoegen vervangt de oude (bijv. om de
   naam te wijzigen).
2. **Verbinden**: kies de BBS in de keuzelijst (de laatst gekozen staat er al) en druk op Verbinden. De set gaat naar de frequentie van de BBS en de Pi maakt verbinding. Bovenaan zie je
   *Verbinden met…*, *Verbonden met…* of *Niet verbonden*. Moet Direwolf voor een andere snelheid opnieuw
   starten, dan duurt het een paar seconden langer.
3. **Terminal**: wat de BBS stuurt verschijnt in het tekstvak; wat jij stuurt staat er blauw tussen.
   Snelknoppen: **L** (lijst) en **B** (afmelden) gaan meteen; **R** (lezen), **K** (wissen) en **S** (sturen)
   zetten het commando in de invoerregel, zodat je het nummer of de roepnaam erachter typt. Een lege regel
   versturen (alleen Zenden) stuurt een Enter. **Scherm wissen** maakt alleen het vak leeg (het BBS-commando K wist een bericht op de BBS).
   De snelknoppen passen zich aan aan wat er aan de andere kant zit:
   - **Node** (bijv. PD4R-12, een BPQ-node): de knoppen komen uit het menu van de node zelf, de regel met
     de commando's achter de `}`. Bijvoorbeeld **BBS** (naar de BBS), **MHEARD** (welke stations de node
     gehoord heeft), **NODES** (andere nodes), **INFO**, **USERS**, **CHAT** en **BYE** (afmelden).
     **CONNECT** zet het commando in de invoerregel: typ de roepnaam erachter om verder te verbinden.
     Houd je vinger op een knop (of ga er met de muis op staan) voor de uitleg. De gangbare BPQ-commando's:

     | Commando | Wat het doet |
     |---|---|
     | **CONNECT** roepnaam (of **C**) | Vanaf de node verder verbinden met een ander station of een andere node |
     | **BYE** | Afmelden bij de node; de verbinding wordt verbroken |
     | **INFO** | Informatie over de node (beheerder, plaats, frequenties) |
     | **NODES** | Andere nodes die via deze node bereikbaar zijn |
     | **ROUTES** | De directe buren van de node en hoe goed de verbinding is |
     | **PORTS** | De poorten (radio's/frequenties) van de node; het nummer heb je nodig bij MHEARD |
     | **USERS** | Wie er nu met de node verbonden is |
     | **MHEARD** poortnummer | Welke stations de node op die poort de laatste tijd gehoord heeft |
     | **DX** | DX-meldingen (DX-cluster) |
     | **CHAT** | Naar de chatserver van het netwerk (verlaten met /B) |
     | **CONV** | Conferentie, een ander soort chat |
     | **BBS** / **MAIL** | Naar de BBS (post lezen en sturen) |
     | **EMAIL** | E-mail via de node (alleen als de beheerder dat heeft ingesteld) |

   - **BBS** (een prompt die eindigt op `>`): L, R, S, K en B. Kwam je via de node, dan brengt B je
     meestal terug naar de node.
   - **Chat** (de chatserver van de node): /U (wie), /H (hulp) en /B (de chat verlaten).
4. **Verbreken** (rood): verbreekt de verbinding netjes. Met **B** meld je je bij de BBS zelf af; die
   verbreekt dan zelf. Was de set voor de verbinding naar een andere frequentie gezet, dan gaat hij na het
   verbreken terug naar de frequentie van ervoor (bijv. 144,800, zodat het APRS-baken verder kan).

Antwoordt de BBS niet, dan staat er na ongeveer een halve minuut *Geen antwoord van…*. Controleer dan de
frequentie, de mode en de snelheid. Je kunt ook een roepnaam invullen die niet in je lijst staat
(**Andere roepnaam…** onderaan de keuzelijst); dan blijft de set op de huidige frequentie. Die roepnaam wordt
na het verbinden in de lijst bewaard, zodat je hem de volgende keer kunt kiezen. Met **Verwijderen** haal je de
gekozen BBS uit de lijst.

### Gebeld worden (een ander verbindt met jou)

Een ander packetstation kan ook met **jou** verbinden, bijvoorbeeld iemand met een gewone packetterminal zoals JSTHOST.
Dat werkt op de frequentie waar je op dat moment staat, als je zelf geen andere verbinding hebt.

1. De ander verbindt met de roepnaam die je bij **Station** invulde (bijv. `PD3PAM`), niet met de APRS-SSID van je baken.
   Op het tabblad **BBS**, onder **Gebeld worden**, staat welke roepnaam dat is.
2. Je set antwoordt vanzelf en stuurt je **welkomsttekst**.
3. Jij krijgt een melding: bovenaan elke pagina een strook *PD4JST heeft verbinding met je gemaakt* met een link naar
   het tabblad BBS, en op je telefoon een melding van de app (vanaf app 0.17).
4. Op het tabblad BBS typ je terug in de terminal. Met **Verbreken** hang je op. Ook van zo'n verbinding komt een sessielog.

Instellen doe je onder **Gebeld worden**:

- **Anderen mogen met mij verbinden** (standaard aan). Aan: je set antwoordt vanzelf op een oproep, ook als je er even
  niet bij bent. Uit: AX25Chat beantwoordt geen oproepen. Zelf verbinden met een BBS blijft gewoon werken.
- **Welkomsttekst**: hoogstens 200 tekens, alleen gewone letters, cijfers en leestekens. Leeg = *PD3PAM - chat via
  AX25Chat* (met jouw roepnaam). Bijvoorbeeld: *Welkom bij Gert in Deventer, ik lees zo mee.*

Goed om te weten:

- Er is steeds één verbinding tegelijk. Belt er iemand terwijl je al verbonden bent, dan wordt die meteen verbroken.
- Zolang er iemand verbonden is, wachten het APRS-baken en het tekstbaken, net als bij een BBS. Laat een verbinding
  dus niet open staan als je klaar bent.
- Valt de verbinding weg, dan belt AX25Chat de ander **niet** vanzelf terug.
- Op **CB** (27 MHz) antwoordt AX25Chat nooit op een oproep: daar wordt alleen geluisterd.

### Verbinden via een digipeater

Hoor je een BBS of node niet rechtstreeks, dan kun je verbinden **via** een ander station dat hem wel hoort: een
digipeater. Die ontvangt jouw pakketjes en zendt ze meteen opnieuw uit op dezelfde frequentie, en de antwoorden
van de BBS komen op dezelfde manier terug. Het is een soort estafette.

- **In je lijst**: bij **BBS toevoegen of wijzigen** vul je bij **Via** de roepnaam van de digipeater in, bijv.
  `PD0ABC`. Hoogstens twee, met een komma ertussen (`PD0ABC,PD1XYZ`). Leeg = rechtstreeks (zo staat het meestal).
  In de keuzelijst staat dan bijv. `PD4R-12 Node via PD0ABC`. Haal je de roepnaam bij Via weg en sla je op, dan
  verbind je weer rechtstreeks.
- **Even handmatig**: kies **Andere roepnaam…** en typ `PD4R-12 via PD0ABC` (of kort `PD4R-12 v PD0ABC`).
  Staat die BBS nog niet in je lijst, dan wordt hij met het via-pad bewaard.

Bovenaan staat dan *Verbinden met PD4R-12 via PD0ABC...*. Ook automatisch opnieuw verbinden gaat via dezelfde
digipeater.

Welke roepnaam vul je in? Kijk bij **Kaart → Onlangs gehoord**: staat de BBS of node daar met *via PD0ABC*,
dan hoorde jouw set hem via dat station. Dat station is dan een goede kandidaat. Gebruik de echte roepnaam van een
station, niet `WIDE1-1` of `WIDE2-1`: die zijn bedoeld voor APRS, niet voor een verbinding met een BBS.

Goed om te weten:

- Elke digipeater maakt de verbinding trager en minder betrouwbaar: elk pakketje moet twee keer de lucht in, en
  gaat er onderweg een verloren, dan moet het hele stuk opnieuw. Eén digipeater gaat meestal prima, twee is al
  krap.
- Kan het, verbind dan liever met een **node** in de buurt (zoals PD4R-12) en vanaf daar verder met **CONNECT**.
  Een node bevestigt elk stuk zelf; dat is sneller dan een lange keten digipeaters.
- Het station bij Via moet wel als digipeater aanstaan. Lukt het niet, vraag de eigenaar dan of zijn station
  pakketjes herhaalt.

### Commando's na verbinden en post automatisch ophalen

Bij **BBS toevoegen of wijzigen** staan twee extra keuzes. Om een BBS uit je lijst aan te passen: kies hem in de
keuzelijst en tik op **Wijzigen**; het formulier staat dan ingevuld. **Opslaan** werkt hem bij (zelfde roepnaam en
frequentie).

- **Commando's na verbinden**: wat AX25Chat na het verbinden vanzelf stuurt, telkens na de prompt van de node of
  BBS. Meer dan één commando scheid je met `;`. Het bekendste voorbeeld: kom je via een node binnen, zoals
  PD4R-12, zet dan `BBS` hier; dan sta je na het verbinden meteen in de BBS. Ook na automatisch opnieuw
  verbinden gaan deze commando's weer vanzelf.
- **Post automatisch ophalen**: na het verbinden (en na de commando's hierboven) stuurt AX25Chat `LM` (de lijst
  van berichten aan jou). Berichten die je nog niet gelezen hebt (in de lijst `PN`: persoonlijk, nieuw) leest het
  vanzelf met `R` en het nummer, de oudste eerst, hoogstens 5 per keer. Zijn het er meer, dan staat er hoeveel
  nog en lees je de rest met de hand. Daarna verschijnt **Bericht openen** voor het laatste bericht; alle berichten
  staan in de terminal en in het sessielog.

In de keuzelijst staat achter zo'n BBS `· post`. Zolang AX25Chat zelf bezig is, staat bovenaan *bezig met post
ophalen…* en kun je even niets typen; **Verbreken** werkt wel. Kom je met post ophalen bij de node uit in plaats
van de BBS (je ziet de node-prompt met `}`), dan zegt AX25Chat dat je `BBS` bij *Commando's na verbinden* moet
zetten. Dit werkt met BBS'en die `LM` kennen, zoals BPQ en FBB; kent jouw BBS dat niet, zet het vinkje dan uit.

### Bericht schrijven en lezen

**Bericht schrijven.** Ben je verbonden met de BBS (prompt eindigt op `>`), tik dan op **Bericht schrijven**
onder de terminal. Vul in:

- **Aan**: de roepnaam van de ontvanger, bijv. `PD4R`. Woont die op een andere BBS, zet daar dan `@` en die BBS
  achter, bijv. `PD4R@PD4R` (het "thuis-BBS"-adres; de BBS stuurt het dan door).
- **Soort**: *Persoonlijk (SP)* voor één persoon, of *Bulletin voor iedereen (SB)*, bijv. aan `ALL@NLD`. Niet elke
  BBS laat je bulletins sturen.
- **Onderwerp**: hoogstens 60 tekens.
- **Tekst**: gewoon typen, met lege regels waar je wilt. Lange regels breekt AX25Chat zelf af op 79 tekens.

Met **Versturen** doet AX25Chat wat je anders met de hand doet: het stuurt `SP PD4R`, wacht tot de BBS om het
onderwerp vraagt (*Enter Title* of *Subject*), stuurt het onderwerp, wacht op de vraag om de tekst, stuurt de
regels en sluit af met `/EX`. Alles staat ook in de terminal, zodat je ziet wat er gebeurt. Bevestigt de BBS het
bericht, dan staat er *Bericht aan PD4R verstuurd* en gaat het venster dicht. Gaat er iets mis (de BBS kent het
commando niet, de verbinding valt weg, of de BBS vraagt niet om een onderwerp), dan staat dat in de terminal en
blijft je tekst in het venster staan, zodat je het opnieuw kunt proberen. Kijk bij twijfel met **L** of het bericht
op de BBS staat. Tijdens het versturen kun je niets anders sturen.

**Bericht lezen.** Lees een bericht zoals altijd met **R** en het nummer. Daarna verschijnt de knop **Bericht
openen**: die toont alleen dat bericht, in grotere letters, zonder de rest van de sessie. Daar zijn de knoppen
**Antwoorden** (opent Bericht schrijven met de afzender bij Aan en *Re:* en het onderwerp al ingevuld),
**Kopiëren** en **Sluiten**. Het bericht staat ook in het sessielog.

### Automatisch opnieuw verbinden

Onder de terminal staat **Automatisch opnieuw verbinden als de verbinding wegvalt** (standaard aan). Hoort
Direwolf de BBS of node niet meer (in de terminal: *Verbinding met … verloren: geen antwoord meer*), bijvoorbeeld
omdat je onderweg even achter een heuvel of gebouw zit, dan:

1. wacht AX25Chat een halve minuut en verbindt dan opnieuw met dezelfde roepnaam, op dezelfde frequentie;
2. lukt dat niet, dan probeert het nog eens, tot 3 pogingen in totaal. In de terminal staat steeds welke poging
   het is (*poging 2 van 3*);
3. na 3 mislukte pogingen stopt het, met de melding *Ook na 3 keer opnieuw proberen geen antwoord*.

Tijdens het wachten staat bovenaan *Verbinden met …* met de rode knop **Afbreken**: daarmee stop je het opnieuw
proberen meteen. Het sessielog loopt gewoon door in hetzelfde bestand.

AX25Chat verbindt alleen opnieuw als de verbinding echt wegviel. Meld je je af met **B**, verbreekt de BBS zelf,
of druk je op **Verbreken**, dan blijft het verbroken. Ook als de eerste keer verbinden al geen antwoord geeft,
probeert AX25Chat het niet opnieuw: dan klopt er waarschijnlijk iets niet (frequentie, mode, roepnaam).
Haal het vinkje weg als je dit niet wilt; de keuze geldt voor de Pi/PC, dus ook voor de app.

### Sessielogs

Elke BBS-verbinding wordt vanzelf bewaard als tekstbestand: alles wat de BBS of node stuurde, wat jij stuurde
(met `> ` ervoor) en de meldingen van AX25Chat met de tijd erbij (bijv. `[10:53:04] Verbonden met PD4R-12.`).
Zo kun je een bericht dat je las later nog eens rustig nalezen, ook als het scherm al gewist is.

- Onder de terminal staat **Sessielogs**. Tik erop: je ziet per verbinding de roepnaam, de datum en de tijd.
  Het log van de verbinding van nu staat bovenaan met *nu bezig*.
- **Lezen** toont het log onder de lijst. Daar zijn de knoppen **Kopiëren** (om het in een mail te plakken),
  **Opslaan** (als tekstbestand naar je laptop of PC; in de app werkt Kopiëren) en **Sluiten**.
- **Verwijderen** haalt één log weg. AX25Chat bewaart de laatste 100 logs; daarna gaat de oudste vanzelf weg.
- De bestanden staan in de map `bbs-log` (Pi: `~/ax25chat/bbs-log`; Linux-PC: `~/.local/share/ax25chat/bbs-log`;
  Windows: `%APPDATA%\AX25Chat\bbs-log`), met namen als `2026-12-01_105300_PD4R-12.txt`.

**AX.25 v2.0.** AX25Chat laat Direwolf altijd verbinden met AX.25 versie 2.0 (in direwolf.conf: `MAXV22 0`).
Versie 2.2 heeft grotere pakketvensters, maar veel nodes en BBS'en (zoals BPQ) antwoorden daar met FRMR op
(in de monitor: `SABME` en daarna `FRMR`), en de verbinding komt dan niet tot stand. Met v2.0 stuurt Direwolf
meteen `SABM` en antwoordt de node met `UA`. Een Pi met een oudere direwolf.conf krijgt deze regel vanzelf
bij de eerste start na het bijwerken.

Voor de BBS-verbinding gebruikt de Pi de AGW-poort 8000 van Direwolf. Een Pi van voor deze versie zet die
poort bij de eerste start na **Bijwerken** zelf aan (Direwolf herstart dan één keer).

## APRS-baken (je positie op de kaart)

Op het tabblad **Radio** staat **APRS-baken**. Het baken zendt je positie op 144,800 MHz (de APRS-frequentie in
Europa, FM-D 1200 baud), zodat je via digipeaters en iGates op kaarten als aprs.fi verschijnt. Met een HF-set kan
het ook op **HF 30 m** (10,1476 MHz, 300 baud), zie [APRS-baken op HF](#aprs-baken-op-hf-30-m).

> **Kort: Station en het baken.** **Station** is je chatfrequentie: daar staat de set en daar luister je. Het baken
> springt (met CAT) even naar **144,800**, zendt, en zet de set daarna terug op Station. APRS van anderen (posities
> en berichten op 144,800) hoor je dus **alleen als Station zelf op 144,800 staat**. Chat je op bijv. 144,925, dan
> hoor je alleen wat daar gebeurt, en zie je op de kaart vooral de stations van die frequentie.

- **Waar zenden**: **2 m** (144,800, standaard) of **HF 30 m** (10,1476 USB-D, 300 baud). Alles hieronder geldt
  voor 2 m; wat op HF anders is, staat bij *APRS-baken op HF*.

- **APRS-frequentie op 2 m**: standaard **144,800**. In Nederland en de rest van Europa laat je dit zo staan; zie
  [Andere APRS-frequentie](#andere-aprs-frequentie-buiten-europa) als je ergens anders woont.

- **Positie uit** (drie keuzes):
  - **GPS-ontvanger (USB)**: een u-blox-stickje (NMEA, een paar tientjes) in de Pi, en druk op **Zoek GPS**.
  - **GPS van de telefoon (app AX25Chat)**: geen stickje nodig. Zet in de Android-app bij Instellingen *Mijn
    positie naar de Pi sturen* aan; de app stuurt dan elke 10 seconden je positie, ook met het scherm uit. Een
    positie ouder dan een minuut telt niet (app dicht of buiten bereik van de hotspot): dan wacht het baken.
    Via de browser kan dit niet: die geeft de locatie alleen aan beveiligde (https) pagina's.
  - **Vaste positie**: die je zelf invult (breedte- en lengtegraad, bijv. 52,1234 en 6,1234), bijv. thuis.
- **Alleen als je positie verandert** (meer dan 200 m sinds het vorige baken). Tijdens het rijden elke 10, 15,
  20 of 30 minuten; met **Vaker tijdens het rijden** hoe harder je rijdt hoe vaker (tot elke 3 minuten bij
  90 km/h) en ook na een bocht. Stilstaand zendt hij niets, tenzij je **Ook stilstaand eens per uur** aanzet.
- **Altijd op 144,800**: staat de set (Station) op een andere frequentie, bijv. 144,925 om te chatten, dan zet
  de Pi hem voor het baken even op 144,800 FM-D, zendt en zet hem daarna terug op de frequentie en mode van
  ervoor. Direwolf wacht eerst tot het kanaal vrij is; dat kan op het drukke 144,800 even duren. AX25Chat wacht
  daarom tot Direwolf meldt dat hij het baken echt zendt, plus de zendtijd, en luistert met een pad nog tot
  5 seconden of een digipeater het herhaalt. Pas dan gaat de set terug (meestal na 3 tot 8 seconden). Krijgt
  Direwolf een minuut lang geen vrij kanaal, dan gaat de set zonder baken terug en staat in de status
  *Baken niet gezonden*. Chatberichten die in die tijd verstuurd moeten worden, wachten even en gaan daarna op je
  eigen frequentie de lucht in. **Terugzetten** (vanaf win-v0.26): vlak na het zenden kan de PTT nog even aan
  staan (zeker bij zenden via CAT, zoals bij de FT-991A), en dan weigert de set een nieuwe frequentie. AX25Chat
  probeert het daarom tot ongeveer 20 seconden lang opnieuw, en kijkt daarna of de set echt terug is. Lukt het niet,
  dan staat dat bij **Set → Laatste acties** (*Na het baken lukte terugzetten ... niet*), en zet de bewaker
  hem binnen een minuut alsnog terug. Dit kan alleen:
  - met **CAT** (de Pi moet de set kunnen bedienen). Zie hieronder voor sets zonder CAT;
  - met een set die op **2 m** kan (de IC-7300 niet: kies dan bij *Waar zenden* **HF 30 m**);
  - als op je eigen frequentie ook **1200 baud** gebruikt wordt. Op 9600 baud (bijv. 438,175) of 300 baud (HF)
    wacht het baken, want dan zou Direwolf twee keer opnieuw moeten starten.
  Kan het niet, dan staat in de status waarom het baken wacht.
- **Set zonder CAT** (bijv. **Baofeng UV-5R**, **Motorola GM-340** of **Yaesu FTM-200D** met een DigiRig): de Pi kan de frequentie
  niet veranderen, die stel je met de hand op de set in (of het kanaal is vooraf geprogrammeerd). Het baken kan dan
  **niet** aan terwijl je op een andere frequentie chat: het blijft wachten met de melding *heeft geen CAT*. Wil je
  toch een baken zenden, zet dan de set zelf op 144,800 (FM, squelch laag) en kies bij Station ook **144,800**. Dan
  zendt het baken gewoon, maar je chat en luistert dan ook op 144,800 (het APRS-kanaal; daar kun je wel
  APRS-berichten sturen en ontvangen). Een BBS op een andere frequentie bereik je zo niet: zet het baken dan uit, en
  zet de set en Station op de frequentie van de BBS.
- **Niet tijdens een BBS-verbinding**: zolang je op het tabblad BBS verbonden bent, pauzeert het baken. Na het
  verbreken gaat het verder.
- **Symbool** (auto, camper, fiets, huis …), **commentaar** (max. 40 tekens) en **pad** (standaard
  `WIDE1-1,WIDE2-1`) kun je zelf kiezen. Elk baken staat ook in de Monitor.
- **Nu een baken zenden** zendt er meteen een (handig om te testen; kijk daarna op aprs.fi).
- **Laatste baken**: onder de status staat wat er met het laatste baken gebeurde:
  - *Door Direwolf gezonden om 11:02:13*: het baken is echt de lucht in gegaan (Direwolf meldt dat via zijn
    AGW-poort). Staat dit er niet, dan is de AGW-poort niet bereikbaar en wacht AX25Chat zoals vroeger een vaste
    tijd (6 s, op HF 15 s).
  - *herhaald door PI1APA*: een digipeater heeft je baken herhaald en jouw set heeft dat gehoord. Dan is het
    baken zeker goed ontvangen; via de digipeater komt het meestal ook bij een iGate en op aprs.fi. Zette de
    digipeater zijn roepnaam niet in het pad, dan staat er *een digipeater*.
  - *(Nog) geen digipeater gehoord*: het baken is gezonden, maar je hoorde geen herhaling. Dat kan: de digipeater
    hoorde je niet (te ver, antenne), of jouw set hoort de digipeater niet. Staat Station zelf op 144,800, dan kan
    de herhaling ook later nog binnenkomen (pagina verversen). Een iGate die je direct hoort, herhaalt niets; kijk
    dan op aprs.fi.
  - *Direwolf heeft dit baken niet gezonden*: het kanaal bleef een minuut bezet. Het volgende baken probeert het
    opnieuw.

Het is een gedeeld kanaal: zend niet vaker dan nodig.

### Andere APRS-frequentie (buiten Europa)

144,800 geldt in Europa. Elders is APRS op 2 m vaak op een andere frequentie, bijv. **144,390** in Noord-Amerika.
Vraag na wat bij jou gebruikt wordt. Zo stel je hem in (vanaf win-v0.92):

1. Ga naar **Radio → APRS-baken** en vul bij **APRS-frequentie op 2 m** de frequentie in, bijv. `144,390` (komma of
   punt, tussen 144 en 146 MHz).
2. Tik op **Opslaan**. In de melding en bij *Waar zenden* staat nu je eigen frequentie.

Waar in deze procedure 144,800 als APRS-frequentie staat, gebruikt AX25Chat dan die van jou: het baken zendt erop
(met CAT even erheen en terug), hij staat altijd in de keuzelijst bij Station (ook in de app), *Onlangs gehoord* toont
APRS daar als je set geen CAT heeft, en hij wordt nooit aan PSKReporter gemeld. Station zelf verandert niet: wil je
APRS van anderen horen, kies hem dan ook bij **Station**. Leegmaken en opslaan zet hem terug op 144,800. De
HF-frequentie (10,1476) is overal dezelfde en blijft vast.

### APRS-baken op HF (30 m)

Kies bij **Waar zenden** *HF 30 m: 10,1476 MHz (USB-D, 300 baud)*. Dat is de bekendste HF-APRS-frequentie (dial
USB-D, tonen 1600/1800 Hz, het signaal ligt dus rond 10,1493). Op HF reikt je baken honderden tot duizenden
kilometers en komt het bij HF-iGates terecht, ook als er in de buurt geen 2 m-digipeater is. Handig met de
**IC-7300** (alleen HF) of thuis met een HF-antenne. Wat er op HF anders is:

- **Hoe vaak op HF**: elke **30** of **60 minuten** (standaard 30). Op HF is het kanaal smal en traag (300 baud,
  een baken duurt 3 tot 4 seconden) en delen heel veel stations het; vaker is niet gebruikelijk. *Vaker tijdens
  het rijden* en *Hoe vaak op 2 m* tellen op HF niet mee.
- **Stilstaand**: zet **Ook stilstaand eens per uur** aan voor een vast station (thuis, vaste positie). Op HF zendt
  het baken dan elke 30 of 60 minuten (zoals bij *Hoe vaak op HF*), ook als je positie niet verandert. Staat het uit,
  dan zendt het alleen als je verplaatst bent (meer dan 200 m) en het interval voorbij is.
- **Pad op HF**: standaard **leeg** (geen digipeaters). Op HF wordt bijna niet gedigipeat: iGates horen je direct.
  Een `WIDE`-pad zoals op 2 m geeft op HF alleen extra verkeer. Wil je toch één hop, vul dan bijv. `WIDE1-1` in
  (hoogstens één). Het pad voor 2 m (*Pad*) blijft apart bewaard.
- **Even naar 10,1476 en terug**: staat Station op een andere HF-frequentie, bijv. 14,1025 voor packet op 20 m, dan
  zet AX25Chat de set (met **CAT**) even op 10,1476 USB-D, zendt het baken, wacht tot Direwolf het echt gezonden
  heeft (hij wacht eerst op een vrij kanaal; 300 baud is traag, een baken duurt 3 tot 4 seconden) en zet hem
  terug. Dat kan alleen:
  - met **CAT**; zonder CAT zet je de set en Station zelf op **10,1476** (USB-D);
  - met een set die **HF** kan. De **IC-9700** (en andere sets voor alleen 2 m/70 cm) kan het niet: het baken wacht
    dan met *kan niet op HF*;
  - als op de frequentie van Station ook **300 baud** gebruikt wordt (gewoon HF-packet). Staat Station op 2 m of
    70 cm (1200 of 9600 baud), dan wacht het baken, want Direwolf zou twee keer opnieuw moeten starten.
- **Station al op 10,1476**: dan zendt het baken gewoon, zonder te wisselen, en zie je in de Monitor ook de
  HF-APRS-stations die je hoort (en op de kaart, met hun positie).
- **Afstemmen**: zie *Afstemmen bij 300 baud* bij de IC-7300. Zet het vermogen niet hoger dan nodig (bijv. 10 tot
  30 W), en laat de ALC net niet uitslaan.

Met de IC-7300: kies bij Station een HF-frequentie (bijv. 10,1476 of 14,1025), en bij het baken *HF 30 m*, *Ook
stilstaand* aan en een vaste positie (of de GPS van de telefoon). Op aprs.fi zie je bij *raw packets* welke iGate
je hoorde; HF-iGates zijn er minder dan op 2 m, dus het kan een paar bakens duren.

### Hoe APRS werkt (voor nieuwe gebruikers)

144,800 MHz is in heel Europa (IARU regio 1) dezelfde APRS-frequentie. Je eigen signaal reikt mobiel zo'n 10 tot
50 km. Het wordt opgevangen door:

- **Digipeaters**: stations op hoge plekken die je pakket herhalen, zodat het verder komt. Daarvoor dient het
  pad `WIDE1-1,WIDE2-1`.
- **iGates**: stations die wat ze horen op internet zetten. Dan sta je op **aprs.fi** en kan iedereen je zien.
- **Andere APRS-stations** in de buurt, die je positie en berichten direct op hun scherm zien.

In Nederland is het netwerk van digipeaters en iGates dicht, dus onderweg kom je vrijwel altijd op aprs.fi. In
een dal of tussen hoge gebouwen kan een baken een keer gemist worden; het volgende komt dan meestal wel door.

**APRS-SSID**: hiermee krijgen het baken, de chat en je APRS-berichten een eigen SSID, terwijl BBS, node en het
tekstbaken je gewone roepnaam houden. Bijvoorbeeld roepnaam (Station) **PD3PAM** en APRS-SSID **-9 auto**: op aprs.fi
sta je als PD3PAM-9, en bij PD4R-12 meld je je als PD3PAM. Berichten aan PD3PAM-9 en aan PD3PAM komen allebei binnen;
de bevestiging (ack) gaat terug van de roepnaam waaraan het bericht was. *Zelfde als roepnaam* = geen eigen SSID.

**Let op bij een roepnaam mét SSID.** De APRS-SSID vervangt de SSID van je roepnaam: roepnaam PD3PAM-7 met
APRS-SSID -1 chat als **PD3PAM-1**. Vanaf win-v0.74 laten Radio → Station en het APRS-baken zien onder welke
roepnamen je uitzendt, met een oranje melding als die niet bij elkaar passen. Heb je **twee stations** (bijv. twee
PC's of een PC en een Pi), geef ze dan elk een eigen SSID, ook bij het baken. Gebruiken ze dezelfde, dan ziet elk
station de berichten en het tekstbaken van het andere als zijn eigen pakket en laat ze niet zien: Direwolf
ontvangt ze wel (ze staan in het log), maar de Monitor en Chat blijven leeg. Zo gezien bij PD3PAM (19-12-2026): de
9700 had roepnaam PD3PAM-7 maar APRS-SSID 1, de FTM-200 heette PD3PAM-1.

**Tips voor mobiel**: zet de APRS-SSID op **-9 auto**, kies het symbool **Auto** en zet **Vaker tijdens het
rijden** aan, dan wordt je spoor op de kaart mooi gelijkmatig.

### Wat zet je in het commentaar?

Kort en nuttig, want elk teken kost zendtijd: 20 tot 40 tekens is genoeg. Gebruikelijk is je naam en hoe je
bereikbaar bent, eventueel met de software. Bijvoorbeeld:

`Gert mobiel - QRV 144.925 - AX25Chat`

Laat persoonlijke dingen zoals je telefoonnummer of adres weg: alles wat je zendt is openbaar op aprs.fi.

### Hoe snel sta je op aprs.fi?

Hoort een iGate je baken (direct of via een digipeater), dan sta je meestal **binnen een minuut** op aprs.fi.
Zoek op je roepnaam met SSID, bijv. `PD3PAM-9`. Zie je na een paar minuten niets, dan heeft geen iGate je
gehoord: probeer een hogere plek of een betere antenne, of kijk bij **Laatste baken** (tabblad Radio) of
Direwolf het baken echt gezonden heeft en of een digipeater het herhaalde. Onder
*raw packets* op aprs.fi zie je precies welke pakketten zijn aangekomen en via welke digipeater.

### SSID: het nummer achter je roepnaam

Met de SSID (het getal achter het streepje, 0 t/m 15) kun je meer stations met dezelfde roepnaam tegelijk in
de lucht hebben. Voor APRS zijn dit de gangbare nummers (een afspraak, geen verplichting):

| SSID | Gebruik |
|---|---|
| geen of -0 | Vast station thuis |
| -1 t/m -4 | Digipeaters, iGates en andere vaste stations |
| -5 | Smartphone-apps |
| -6 | Satelliet of speciale operaties |
| -7 | Handportofoon |
| -8 | Boot, motor of camper |
| -9 | Auto |
| -10 | Internet- of Winlink-gateway |
| -11 | Ballon of vliegtuig |
| -12 | Tracker of eenrichtingsbaken |
| -13 | Weerstation |
| -14 | Vrachtwagen |
| -15 | Overig |

Voor packet, BBS'en en nodes kiest de beheerder de nummers zelf (bijv. PD4R-1 voor een BBS en PD4R-12 voor een
node); daar zegt de SSID niets over het soort station. Gebruik je AX25Chat zowel thuis als in de auto, dan kun
je thuis zonder SSID werken en in de auto met -9.

**-0 is hetzelfde als geen SSID.** Op de lucht bestaat "PD3PAM-0" niet: dat is gewoon PD3PAM. Vul je toch -0 in,
dan haalt AX25Chat het weg (ook bij een BBS-roepnaam). Dat is nodig, want Direwolf vergelijkt roepnamen
letterlijk: verbond je als PD3PAM-0, dan herkende hij de UA van de node (gericht aan PD3PAM) niet als antwoord
en bleef hij SABM sturen tot *Failed to connect after 10 tries*.

## Tekstbaken (laten zien dat je er bent)

In de Monitor zie je nodes en BBS'en regelmatig een regel tekst sturen, bijvoorbeeld
`PD5A-12>ID:PD5A VAN UIT APELDOORN`. Dat is een **ID-baken**: een kort UI-frame dat om de zoveel minuten (vaak
elke 10 tot 30 minuten) automatisch de lucht in gaat, zodat wie op die frequentie luistert ziet dat het station
er is. Met het **tekstbaken** doet AX25Chat dat ook voor jou, los van het APRS-baken (dat je positie op 144,800
zendt). Je vindt het op het tabblad **Radio**, onder het APRS-baken (in het menu Radio: **Tekstbaken**).

- **Tekstbaken aan**: aan of uit. **Nu zenden** zendt er meteen een, ook als het uit staat (handig om te testen).
- **Tekst**: hoogstens 80 tekens, alleen gewone letters, cijfers en leestekens (geen é, ë of emoji: niet elke
  packetterminal kan die lezen). Leeg = *PD3PAM - chat via AX25Chat* (met jouw roepnaam). Bijvoorbeeld:
  *PD3PAM mobiel bij Deventer, chat via AX25Chat* of *PD3PAM QRV 144,925 - stuur gerust een bericht*.
- **Frequentie**: **Waar Station staat** (standaard) zendt op de frequentie waar je op dat moment werkt. Of kies
  een vaste frequentie uit de lijst (voorkeuzelijst en Mijn frequenties), bijv. 144,925. Staat Station op een
  andere frequentie, dan zet AX25Chat de set even naar de gekozen frequentie, zendt, en zet hem terug (net als
  het APRS-baken). Dat kan alleen met CAT en als op beide frequenties dezelfde snelheid gebruikt wordt (bijv.
  allebei 1200 baud). Anders wacht het tekstbaken tot Station op de gekozen frequentie staat; dat staat dan in de
  melding boven het formulier. CB-kanalen staan niet in de lijst: daar zendt AX25Chat nooit.
- **Hoe vaak**: elke 10, 15, 20, 30 (standaard), 45, 60 of 120 minuten. Het kanaal is van iedereen: elke
  30 minuten is ruim genoeg. Vaker dan elke 10 minuten kan niet.
- **Pad**: meestal leeg (alleen rechtstreeks). Wil je dat een digipeater of node het herhaalt, vul dan de
  roepnaam in (hoogstens twee, bijv. `PD4R-12`). Gebruik geen WIDE-pad: dat is voor APRS op 144,800.

Zo gaat het de lucht in: **afzender** is je roepnaam zoals bij BBS en node (dus zonder de APRS-SSID, bijv.
PD3PAM en niet PD3PAM-9), **bestemming** is `ID`, net als bij de nodes. Wie in een terminal of in AX25Chat
monitort, ziet dus `PD3PAM>ID:PD3PAM mobiel bij Deventer, chat via AX25Chat`. In je eigen Monitor verschijnt de
regel ook, en onder het formulier staat **Laatste om ...** met tijd en frequentie.

Goed om te weten:

- Tijdens een **BBS- of nodeverbinding** (tabblad BBS) pauzeert het tekstbaken; na het verbreken gaat het verder.
- Het tekstbaken en het APRS-baken zenden **nooit tegelijk**. Is het APRS-baken net bezig, dan wacht het
  tekstbaken een paar seconden. Zolang de set even op een andere frequentie staat, wachten chatberichten.
- Na het aanzetten zendt het eerste tekstbaken binnen een minuut (na het opstarten van AX25Chat na ongeveer 40
  seconden); daarna volgens *Hoe vaak*.
- Antwoordt iemand niet op je tekstbaken? Een ID-baken is alleen een melding, geen oproep. Wil je contact, roep
  dan CQ (tabblad Chat) of stuur een bericht.

## Rapportage: melden aan PSKReporter (PC)

[PSKReporter](https://pskreporter.info) is een wereldkaart van **wie wie hoort**. Bekend van FT8: roep je CQ,
dan zie je even later op de kaart wie je gehoord heeft. Dat meldt WSJT-X niet zelf; de stations die jou
ontvangen, melden jou. Met het tabblad **Rapportage** doet AX25Chat hetzelfde voor packet (modus **PKT**): het
meldt de packetstations die het hoort. Zo zien AX25Chat-gebruikers van elkaar op welke packetfrequentie ze QRV
zijn.

- **Alleen op een PC** (Linux, en Windows vanaf win-v0.59). De Pi draait als hotspot en heeft onderweg geen internet; daar is het
  tabblad er niet.
- **Alleen wat echt gehoord is.** PSKReporter kent geen melding "ik ben QRV op 144,925", alleen "PD3PAM hoorde
  PD4R op 144,925". Je eigen roepnaam meldt AX25Chat dus nooit als zender. Je komt op de kaart (1) als luisteraar,
  zodra je iemand meldt, en (2) als zender, als een ander jou hoort en meldt, bijvoorbeeld je tekstbaken, CQ of
  chatbericht. Zijn PD3F en PD3PAM met elkaar in QSO en hebben ze allebei Rapportage aan, dan staan ze allebei op
  de kaart met een lijn ertussen. Hoe meer gebruikers het aanzetten, hoe meer het oplevert.
- **Via een digipeater** meldt AX25Chat de digipeater (die heb je gehoord), niet de oorspronkelijke afzender.
  Roepnamen gaan zonder SSID (PD4R-12 wordt PD4R). Woorden als ID, CQ of WIDE2 worden niet gemeld.
- **Nooit gemeld:** 144,800 en 10,1476 (APRS: daar is [aprs.fi](https://aprs.fi) voor), CB (27 MHz), en
  'Zelf instellen' (dan weet AX25Chat de frequentie niet).
- **Alleen als de set er echt staat** (met CAT, vanaf win-v0.93). AX25Chat vraagt de set waar hij staat. Is dat meer
  dan 1 kHz naast de gekozen frequentie, dan wordt er niets gemeld en staat bij *Laatst gehoord* bijvoorbeeld
  *de set staat op 14,105 MHz, niet op 144,390 MHz*. Dat gebeurt als je een band kiest die je set niet heeft: hij
  blijft dan staan waar hij stond. Is de set via CAT niet uit te lezen, dan wordt er ook niets gemeld. **Zonder CAT**
  kan AX25Chat dit niet controleren: zorg dan zelf dat Station klopt met de set.
- **APRS-pakketten worden nooit gemeld**, ook niet als ze op de chatfrequentie binnenkomen: posities, Mic-E,
  objecten, status, weer, telemetrie en APRS-berichten van bijv. APRSdroid of een Kenwood/Yaesu. Een set met dual
  receive (zoals de FTM-200D: A 144,925, B 144,800) hoort APRS op de andere band, en zonder CAT weet AX25Chat dat
  niet. Chatberichten van AX25Chat (herkenbaar aan bestemming APZAXC) en het baken van een node worden wel gemeld.
  Bij *Laatst gehoord* staat dan *niet gemeld: APRS-pakket*.

Het tabblad **Rapportage**:

- **Gehoorde stations melden aan PSKReporter**: aan of uit (standaard uit).
- **Chatfrequentie**: meld wat je hoort op de frequentie van Station (Radio → Station).
- **Tekstbakenfrequentie**: meld ook wat je hoort op de frequentie van het tekstbaken, als die afwijkt en het
  tekstbaken aan staat. Let op: de set staat daar alleen even rond het tekstbaken (het uitstapje), dus daar hoor
  je weinig. Staat het tekstbaken op 'Waar Station staat', dan is het dezelfde frequentie als de chat.
  Onder de vinkjes staat op welke frequenties nu gemeld wordt.
- **Mijn locator**: 6 tekens, bijv. JO32BG. Leeg = uitgerekend uit de positie van het APRS-baken (GPS of vaste
  positie). Zonder locator meldt AX25Chat niets: PSKReporter heeft hem nodig om je op de kaart te zetten.
- **Frequentie op HF (SSB)**: bij USB-D en LSB-D meldt AX25Chat de dial-frequentie plus (USB) of min (LSB)
  1700 Hz, het midden van de tonen (300 baud 1600/1800, 1200 baud 1200/2200), net als WSJT-X dial plus audiotoon
  meldt. Op 14,1025 USB-D wordt dat 14,1042 MHz. Op FM gaat de frequentie zelf.
- **Antenne**: mag leeg. PSKReporter laat het zien als je met de muis op je station op de kaart staat.
- **IPv6 of IPv4**: AX25Chat zoekt het adres van PSKReporter op en neemt het eerste dat werkt (IPv6 als de
  server dat heeft, anders IPv4). Op dit moment heeft report.pskreporter.info alleen een IPv4-adres, dus staat er
  bovenaan *gemeld aan PSKReporter via IPv4*. Dat is goed.
- **Controle**: kijk op de kaart (link onder het formulier). Voor wie verder wil zoeken: op
  [psk-analysis](https://pskreporter.info/cgi-bin/psk-analysis.pl) staan de ontvangen pakketjes, maar alleen als
  je browser via IPv4 kijkt (AX25Chat meldt via IPv4).

Met **Gehoorde stations melden** aan gaat het meteen naar de echte kaart (de proefstand met de testpoort uit de
eerste Linux-versie is vervallen).

Na het opslaan staat bovenaan wat AX25Chat doet (bijv. *om 10:15 3 station(s) gemeld*), en onder het formulier
**Laatst gemeld**, met een link naar de kaart van PSKReporter met jouw roepnaam en modus PKT.

AX25Chat houdt zich aan de regels van PSKReporter: hoogstens één melding per 5 minuten (met wat willekeur), elk
station hoogstens eens per 5 minuten en eens per 25 minuten als er niets veranderd is (zelfde frequentie), zodat een tekstbaken van elke 30 minuten steeds meekomt. Het kan dus
5 tot 10 minuten duren voor iemand op de kaart staat. De gehoorde stations krijgen een locator mee als AX25Chat die
kent (van hun APRS-positie of uit hun baken). Er gaat alleen uit: jouw roepnaam, locator, antenne en
"AX25Chat" met versie, en per gehoord station roepnaam, frequentie, PKT, tijd en (als bekend) locator.

## Kaart (gehoorde stations)

Op het tabblad **Kaart** zie je de stations die je Pi hoort met een APRS-positie: mobiele stations, digipeaters,
nodes, weerstations. Ook jezelf (groene rand), met de positie van je GPS of de vaste positie van het baken. De
kaart werkt **zonder internet**: de kaarttegels en het kaartprogramma (Leaflet) staan op de Pi.

**Waar komt de kaart vandaan?** Op het tabblad **Radio**, bij *Kaart*, kies je:

| Keuze | Uitleg |
|---|---|
| **Automatisch** (standaard) | De offline kaart waar je die hebt gedownload; daaromheen, en bij verder inzoomen, de kaart van internet (OpenStreetMap, de hele wereld) als het apparaat waarop je kijkt internet heeft. Zonder internet zie je gewoon alleen de offline kaart. |
| **Alleen offline** | Nooit internet gebruiken, alleen de gedownloade kaart. |
| **Alleen online** | Altijd de kaart van internet (OpenStreetMap), ook zonder gedownloade kaart. Laat de hele wereld zien, dus ook stations in het buitenland op een echte ondergrond. Handig op een PC met internet. Werkt niet op de hotspot van de Pi (daar is geen internet). |

Online haalt de browser (of het venster op de PC) de kaart zelf bij OpenStreetMap, niet de Pi. De offline kaart
blijft de kaart van PDOK (alleen Nederland): de hele wereld downloaden zou een enorm bestand worden. Bij *Automatisch*
ligt de offline kaart over de online kaart heen; buiten je gedownloade gebied zie je OpenStreetMap. Langs de grens
kan de offline PDOK-kaart een stukje grijs buitenland laten zien; kies dan *Alleen online*. De online kaart van
OpenStreetMap is gratis voor gewoon gebruik; AX25Chat downloadt die kaart nooit in bulk (dat mag niet volgens de
regels van OpenStreetMap). De Android-app toont dezelfde kaartpagina en volgt dezelfde keuze: zonder internet op de
telefoon (bijv. op de hotspot van de Pi) zie je alleen de offline kaart.

**Eenmalig de kaart downloaden** (met internet: thuis-wifi of netwerkkabel), op het tabblad **Radio**, onderaan bij
*Kaart*, onder *Offline kaart (alleen Nederland)*:

Bij *Alleen online* is dit blok verborgen, want dan heb je het niet nodig. Een kaart die je al had, blijft bewaard;
kies *Automatisch* of *Alleen offline* en het blok en de kaart zijn er weer.

**Buiten Nederland** is er geen offline kaart. Kies daar *Automatisch* of *Alleen online*; dat werkt alleen met internet
op het apparaat waarop je kijkt. Kies je toch een midden buiten Nederland, dan meldt AX25Chat dat en blijft een eerder
gedownloade kaart staan.

| Keuze | Uitleg |
|---|---|
| **Midden van de kaart** | Gemeente of woonplaats in Nederland, bijv. *Deventer*. Laat je hem leeg, dan neemt de Pi de vaste positie die je bij het APRS-baken invulde. |
| **Straal** | Hoe ver de kaart reikt, in elke richting. Op 2 m hoor je stations tot zo'n 50 km, via digipeaters verder. 50 km is een goede keus; 100 km geeft een veel grotere download. |
| **Detail** | *Wegen en straatnamen* (aanbevolen) of minder detail voor een kleinere download. Rond het midden (10 km) komt altijd meer detail, zodat je in je eigen buurt de straten ziet. Daaromheen ligt een grof overzicht tot zo'n 150 km. |

Met de standaardkeuze zijn het ongeveer 7.000 tegels, zo'n 200 MB, een paar minuten downloaden. De vorige kaart
blijft werken tot de nieuwe binnen is. Een afgebroken download gaat de volgende keer verder waar hij was.

**Pi Zero: hotspot óf internet.** De wifi van een Pi Zero is óf de hotspot óf verbonden met je thuis-wifi, niet
allebei. Heeft de Pi bij het downloaden geen internet, dan doet hij hetzelfde als bij het bijwerken: hotspot even
uit, verbinden met je bekende thuis-wifi, kaart downloaden, hotspot weer aan. Je telefoon of laptop raakt de
verbinding dan een paar minuten kwijt (bij 50 km ongeveer 5 tot 10 minuten); verbind daarna opnieuw met de
hotspot. Lukt de thuis-wifi niet, dan komt de hotspot meteen terug, en na 60 minuten in elk geval. Een Pi 4 met
netwerkkabel heeft internet en downloadt gewoon.

**Via ssh** kan het ook, met de opdracht `ax25chat-kaart` (als je gewone gebruiker, zonder sudo):

| Opdracht | Wat |
|---|---|
| `ax25chat-kaart Deventer` | Kaart rond Deventer, 50 km, aanbevolen detail |
| `ax25chat-kaart` | Rond de vaste positie die je bij het APRS-baken invulde |
| `ax25chat-kaart Deventer --straal 25 --zoom 13` | Kleiner gebied, minder detail (straal 25, 50, 75 of 100; zoom 12, 13 of 14) |
| `ax25chat-kaart --midden 52.255,6.163` | Rond een positie (breedte, lengte) |
| `ax25chat-kaart Deventer --schat` | Alleen laten zien hoeveel tegels en MB het wordt |
| `ax25chat-kaart --status` | Hoe staat het ervoor: huidige kaart, voortgang, of waarom het mislukte |
| `ax25chat-kaart --help` | Alle opties |

Heeft de Pi internet (netwerkkabel, of je bent via ssh op de thuis-wifi), dan zie je de voortgang in je scherm.
Zonder internet gaat hij zelf naar de thuis-wifi, zoals hierboven. Dat loopt op de achtergrond, want je
ssh-verbinding via de hotspot valt dan weg: verbind na een paar minuten opnieuw en kijk met
`ax25chat-kaart --status`. Wil je dat niet, gebruik dan `--niet-wisselen`.

**Op een pc downloaden en kopiëren** kan ook (handig met een trage of geen thuis-wifi bij de Pi). Het script is gewoon
Python zonder extra's. Op een pc met Python 3 en internet:

```bash
git clone https://github.com/ieddev/AX25Chat && cd AX25Chat/gemeenschappelijk
python3 ax25chat_kaart.py Deventer --niet-wisselen
scp -r kaart <gebruiker>@<pi>:ax25chat/
```

De map `kaart` (met `tegels` en `kaart.json`) komt zo in `~/ax25chat/` op de Pi. Laad daarna het tabblad Kaart opnieuw. De kaart is de BRT-Achtergrondkaart van het Kadaster via PDOK (open data, CC BY 4.0), dezelfde als in
Noodnet. Die dekt **alleen Nederland**: stations over de grens staan er wel op, maar zonder ondergrond.

**Op de kaart:**

| Teken | Betekenis |
|---|---|
| Blauwe rand | Direct gehoord (zonder digipeater) |
| Oranje rand | Via een digipeater gehoord; in de popup staat via welke |
| Grijs | Langer dan een uur geleden gehoord |
| Groene rand | Jij |
| Paars vierkantje ▦ met stippelvak | Alleen de locator is bekend: het station staat ergens in dat vak (zie hieronder) |
| 🚗 🏠 📡 🚶 🌤 ... | Het APRS-symbool van het station (auto, huis, digipeater, lopend, weer ...) |

Tik op een station voor de tijd, snelheid en koers, het commentaar en de positie, en **Bericht sturen** (dan opent
de chat met dat station). Met de keuzelijst bovenaan (*Toon stations van de ...*) kies je hoe ver terug: het laatste uur tot de
laatste week. De kaart past zich meteen aan en zoomt in op de stations die je dan ziet; **Toepassen** doet hetzelfde
nog een keer (handig als je intussen weggeschoven bent). Onder de keuzelijst staat wat de kleuren van de rondjes
betekenen.
Nieuwe posities komen er vanzelf bij. Een station dat langer dan een week niet gehoord is, verdwijnt.

De kaart leest de drie gangbare APRS-posities: gewone (zoals AX25Chat en APRSdroid ze zenden), gecomprimeerde
(trackers) en Mic-E (Kenwood, Yaesu en veel trackers). Objecten (zoals een evenement of een repeater die iemand
anders op de kaart zet) komen er nog niet op.

### Stations met alleen een locator (nodes en BBS'en)

Veel nodes en BBS'en (bijv. een BPQ-node zoals PD4R-12) sturen geen APRS-positie, maar wel een baken met hun
**Maidenhead-locator**, zoals `JO32CD`. Ook die stations komen op de kaart, met een **paars vierkantje** op het
midden van het locatorvak en het vak zelf als stippelrechthoek. Het is namelijk geen precieze positie: het station
staat *ergens* in dat vak.

| Locator | Grootte van het vak (in Nederland) |
|---|---|
| `JO32` (4 tekens) | ca. 135 × 110 km |
| `JO32CD` (6 tekens, het meest gebruikt) | ca. 6 × 5 km |
| `JO32CD45` (8 tekens) | ca. 600 × 460 m |

**Vanzelf uit het baken.** Staat de locator als gewone tekst in het baken (bijv. `PD4R-12 Warnsveld JO32CD 144.925`),
dan pikt de Pi hem op. Een locator van 6 of 8 tekens wordt altijd herkend; een korte van 4 tekens alleen als er
`LOC`, `LOCATOR`, `QTH` of `QRA` voor staat (anders zou bijv. *AB12* in gewone tekst ook als locator tellen).
APRS-berichten (chat) tellen niet mee: als iemand in een gesprek een locator noemt, komt hij niet op de kaart.

**Zelf invullen.** Sommige nodes zetten hun roepnaam, plaats en locator in **grote getekende letters**
(ASCII-art, verdeeld over een paar pakketjes). Die kan de Pi niet betrouwbaar lezen: elk lettertype is anders.
Vul de locator dan zelf in, onder de kaart bij **Locator per station**: roepnaam (de keuzelijst geeft de
stations die je de laatste 24 uur hoorde zonder positie), locator, **Opslaan**. Het station staat er meteen op.
Een zelf ingevulde locator gaat voor die uit het baken, en blijft staan tot je op **Verwijderen** tikt (ook als
het station een tijd niet gehoord is: dan wordt hij grijs). Je kunt ook op het vierkantje tikken en
**Locator wijzigen** kiezen. Tip: vraag de beheerder van de node om de locator ook als gewone tekst in het baken
te zetten (bij BPQ in de `BTEXT` of `IDMSG`), dan gaat het voortaan vanzelf.

**Een echte APRS-positie gaat altijd voor.** Hoort de Pi van hetzelfde station (zelfde roepnaam met SSID) een
APRS-positie, dan staat het op die precieze plek en verdwijnt het vierkantje. Let op: PD4R-12 en PD4R-9 zijn voor
de kaart twee verschillende stations.

### Onlangs gehoord

Onder de kaart staat de lijst **Onlangs gehoord**: iedereen die AX25Chat hoorde in de periode die je boven de
kaart kiest (laatste uur, 3 uur, 24 uur of week), ook stations zonder positie, zoals nodes en BBS'en. Bovenaan
staat wie het laatst gehoord is. Per station zie je:

- **wanneer** je het laatst iets van het station hoorde;
- **hoe**: *rechtstreeks*, of *via PI1APA* als een digipeater het herhaalde (*via een digipeater* als die zijn
  roepnaam niet in het pad zette). Dit gaat over het laatst gehoorde pakket;
- op welke **frequentie** (handig als je wisselt tussen 2 m en HF). Meestal is dat de frequentie van Station.
  **APRS-pakketten staan altijd op 144,800** als je set geen CAT heeft (bijv. FTM-200D via DigiRig of de
  datapoort). Zo'n set met dual receive (A 144,925, B 144,800) hoort beide banden om de beurt, en AX25Chat weet
  niet van welke band een pakket kwam. APRS (posities, Mic-E, objecten, status, weer, telemetrie, en
  APRS-berichten van bijv. APRSdroid) komt op 2 m altijd van 144,800, dus dat zet AX25Chat daar. Chatberichten
  van AX25Chat (bestemming APZAXC) en gewone tekst, zoals het baken van een node, blijven op de frequentie van
  Station. Met CAT zet AX25Chat de set zelf op een frequentie en luistert de datapoort alleen daar; dan staat alles
  op de frequentie van Station. Op HF en CB verandert er niets;
- hoe **ver** weg, als de positie bekend is en die van jou ook (GPS of de vaste positie van het baken). Bij een
  station met alleen een locator staat er *ca.* en *(locator)*: dat is het midden van het locatorvak;
- hoeveel **pakketten** je ervan hoorde (de laatste week);
- **Op de kaart** (als er een positie is) en **Bericht** (opent een gesprek met dat station).

De lijst ververst elke 30 seconden vanzelf. Stations die een week niets meer stuurden, gaan eruit.

## Android-app

De app is voor dagelijks gebruik: chatten, CQ en berichten, de kaart en de BBS. Instellen (set, roepnaam, Mijn
frequenties, BBS-lijst, baken, offline kaart) doe je eenmalig op de webpagina van de Pi, of in het AX25Chat-venster
op de PC, zoals hierboven. De app werkt met beide: met een Pi (onderweg of thuis) en met een Linux- of Windows-PC
thuis. Zodra de app verbonden is, weet hij waar hij mee praat en zegt hij *de Pi* of *de PC* (bijv. *geen verbinding
met de PC*); daarvoor, of met een oudere versie van AX25Chat, zegt hij gewoon *AX25Chat*.

Alles over de app staat ook in een eigen handleiding om te printen: [AX25Chat-App.pdf](AX25Chat-App.pdf).

**Installeren** (de app staat niet in de Play Store, maar op GitHub):

1. Open op je telefoon **github.com/ieddev/AX25Chat/releases** en tik bij de nieuwste versie op
   **AX25Chat-….apk**.
2. Open het gedownloade bestand. Android vraagt of je browser apps mag installeren (*onbekende bronnen* of *Apps
   van onbekende herkomst installeren*): zet dat aan voor je browser, ga terug en tik **Installeren**. Je kunt het
   daarna weer uitzetten.
3. Play Protect kan waarschuwen dat de app onbekend is: kies *Toch installeren*. De broncode staat open op GitHub.
4. Een nieuwe versie installeer je op dezelfde manier, over de oude heen. Berichten staan op de Pi of PC, dus er
   gaat niets verloren.

**Verbinden:**

| Waar | Hoe |
|---|---|
| Onderweg | Verbind de telefoon met de wifi **AX25Chat-&lt;roepnaam&gt;** van de Pi. Meldt Android *geen internet*, kies dan **Verbonden blijven**. De app praat via de wifi met de Pi; je andere apps houden internet via 4G. Adres in de app: `10.42.0.1` (standaard). |
| Thuis, Pi | Pi en telefoon op je eigen wifi. Vul bij **Instellingen** in de app het adres in dat je router de Pi geeft (bijv. `192.168.1.50`; je ziet het in je router, of op de Pi met `hostname -I`). |
| Thuis, PC | Zet op de PC bij **Status → Telefoon en app** *Bereikbaar maken vanaf telefoon* aan (zie [Vanaf je telefoon of de app](#vanaf-je-telefoon-of-de-app) hieronder). Telefoon en PC op dezelfde wifi; vul in de app het adres met poort in dat daar staat (bijv. `192.168.1.50:8080`). |

**In de app:**

| Tabblad | Wat |
|---|---|
| **Chat** | Bovenaan vaste knoppen: **CQ**, **Monitor**, het gesprek dat open staat en **Gesprekken (n) ▾** (zie *Gesprekken in de app* hieronder). Stuur, Stop en Opnieuw werken zoals op de webpagina. Bovenaan zie je of de app verbonden is met de Pi of PC. |
| **Kaart** | De kaart van AX25Chat (zie Kaart hierboven). *Bericht sturen* bij een station opent de chat in de app. |
| **BBS** | Het tabblad BBS van AX25Chat: keuzelijst, terminal en snelknoppen. |
| **Frequentie** (knop bovenaan) | Kies een frequentie uit Mijn frequenties (★) of de voorkeuzelijst (2 m, 70 cm, HF); de Pi of PC zet de set erop (met CAT) en Direwolf op de goede snelheid, net als bij Station op de webpagina. Zonder CAT zet je de set zelf goed. Bovenaan, onder je roepnaam, staan de huidige frequentie, mode en snelheid (bijv. *144,925 · FM-D · 1200 Bd*); die wisselen vanzelf mee, ook als je de frequentie op de webpagina verandert. Met een Pi of PC van vóór deze versie staat er alleen de frequentie. |
| **Instellingen** | Adres van AX25Chat (Pi of PC), meldingen aan of uit, *Weergave* (licht/donker en kleur), *Taal*, *GPS van de telefoon*, de webpagina van AX25Chat openen, *Over AX25Chat…*, stoppen. |
| **Weergave** | Bij Instellingen: **Systeem volgen** (standaard: licht of donker zoals Android is ingesteld), **Licht** of **Donker**, en daaronder de **Kleur**: Blauw (standaard), Groen, Oranje, Paars of Antraciet (balk bovenaan, het gekozen gesprek en de naam boven je berichten). De app wisselt meteen van kleur en blijft op Instellingen staan. De tabbladen Kaart en BBS in de app volgen dezelfde keuze; de kaarttegels zelf blijven licht. Los daarvan kies je op de webpagina in de browser met het rondje rechts in de balk (zie *De webpagina gebruiken*). |
| **Taal** | Bij Instellingen: **Systeem volgen** (standaard: Nederlands of Duits als je telefoon zo staat, anders Engels), **Nederlands**, **English** of **Deutsch**. De app wisselt meteen, ook de vaste melding. Kaart en BBS volgen de taal die je op de webpagina of de PC kiest, rechts in de balk. |
| **Over AX25Chat** | Knop *Over AX25Chat…* bij Instellingen, of tik bovenin op de naam **AX25Chat**. Je ziet de versie van de app, waarmee hij verbonden is (Pi of PC), de makers, het e-mailadres voor vragen, de link naar GitHub, de licentie (EUPL-1.2), de link *Doneren via PayPal* (vrijwillig) en de onderdelen van anderen (Direwolf, Hamlib, Leaflet, PDOK, OpenStreetMap). Links openen in je mail-app of browser. |

**Gesprekken in de app:** heb je veel stations gewerkt, dan worden het geen rij vol knoppen meer. Bovenaan staan
altijd dezelfde knoppen: **CQ**, **Monitor**, het station waarmee je nu chat, en **Gesprekken (n) ▾** (n = aantal
gesprekken). Tik op *Gesprekken* voor de lijst:

- Bovenaan **+ Nieuw gesprek**: vul de roepnaam in (met SSID als die er een heeft, bijv. PA1ABC-9). Je kunt ook
  meteen een roepnaam typen in het veld *Aan* onderaan.
- Daaronder elk station, het nieuwste gesprek eerst, met de tijd (of datum) en het laatste bericht (*Jij:* = door
  jou gestuurd). Tik op een regel om het gesprek te openen.
- Een rood **●** betekent: er is een bericht binnengekomen dat je nog niet gelezen hebt. Staat er een ● achter
  *Gesprekken*, dan zit er in de lijst een ongelezen gesprek; achter *CQ* betekent het een nieuwe CQ. Wat je gelezen
  hebt onthoudt de app op je telefoon (de webpagina houdt dat zelf bij).
- **✕** achter een station verwijdert het gesprek na een vraag. De berichten worden ook op de Pi of PC gewist (net
  als *Wissen* in het gesprek), dus ook op de webpagina verdwijnt het gesprek. Een bericht dat nog wacht op
  bevestiging blijft staan tot het bevestigd of gestopt is.
- Komt er een bericht van een station dat niet in de lijst staat, dan verschijnt het gesprek vanzelf weer.

**GPS van de telefoon voor het baken:**

1. In de app: Instellingen → *Mijn positie naar AX25Chat sturen* aan. Android vraagt toestemming voor je locatie:
   kies *Tijdens gebruik van de app*. Zet *Locatie* van Android aan.
2. In AX25Chat (webpagina of venster, tabblad Radio, APRS-baken): *Positie uit* → **GPS van de telefoon (app AX25Chat)**,
   *Baken aan*, opslaan.
3. Onder de schakelaar in de app staat wat de GPS doet (bijv. *Positie naar de PC gestuurd*). In AX25Chat zie je
   de positie bij het baken, en op het tabblad Kaart sta jij met een groene rand.

Na een herstart van de telefoon start de GPS pas weer als je de app een keer opent (een regel van Android).

**Meldingen:** de app blijft op de achtergrond verbonden met de Pi of PC en geeft een melding bij een nieuw bericht aan
jou of aan CQ, ook met het scherm uit. Android vereist daarvoor een vaste melding *AX25Chat luistert*. Die kun je
verbergen: houd hem ingedrukt en zet *Verbinding met AX25Chat* uit; de meldingen voor berichten blijven werken. Ga je
buiten bereik van de wifi of herstart de Pi of PC, dan probeert de app het na 3 seconden opnieuw (na vijf mislukte
pogingen elke 10 seconden, na 2 minuten zonder verbinding elke 30 seconden), en meteen zodra de wifi terugkomt.
Waarom er geen verbinding is en wanneer de volgende poging komt, zie je in Instellingen onder het adres en in de
vaste melding.

**Zelf stoppen zonder verbinding (accu sparen):** staat de Pi of PC uit, of ben je ver buiten bereik, dan heeft
blijven proberen geen zin en kost het alleen accu (zeker met de GPS aan). Daarom stopt de app na een tijd zonder
verbinding vanzelf met luisteren. Die tijd kies je in Instellingen onder *Stoppen*: **5 min**, **10 min**
(standaard), **30 min** of **Nooit**. Tien minuten is lang genoeg voor een herstart van de Pi (een Pi Zero met
hotspot is na 1 à 2 minuten terug) of een korte wandeling buiten bereik. Zolang de app op het scherm staat, telt de
tijd niet. Is de app gestopt, dan:

- verdwijnt de vaste melding *AX25Chat luistert*, stopt de GPS en gaat de app helemaal dicht (ook uit de lijst
  met recente apps);
- blijft er geen melding of icoon in de statusbalk achter (behalve van ongelezen berichten);
- blijven de meldingen van berichten staan, want die heb je misschien nog niet gelezen;
- start het luisteren weer zodra je de app opent (ook via een melding van een bericht).

**Stoppen met luisteren en app sluiten** (Instellingen, onderaan): stopt het luisteren en de GPS, haalt alle
meldingen van AX25Chat weg (ook die van berichten; de berichten zelf blijven in de app en op de Pi of PC) en sluit
de app. Open de app om weer te verbinden.

**Voor de beheerder van de repository: een nieuwe versie uitbrengen.** GitHub bouwt de APK zelf (Actions,
*Android-app*). Eenmalig: zet bij *Settings → Secrets and variables → Actions* twee secrets:
`AX25CHAT_KEYSTORE_B64` (de inhoud van de sleutel als base64) en `AX25CHAT_KEYSTORE_WACHTWOORD`. Bewaar de sleutel
ook zelf goed: met een andere sleutel kan niemand de app nog bijwerken zonder hem eerst te verwijderen. Daarna gaat
een nieuwe versie vanzelf: verhoog het versienummer in `android/versie.txt` (bijv. van 0.2 naar 0.3) in de PR met
de wijziging. Na de merge naar main maakt GitHub zelf de tag `app-v0.3` en de release met de APK erbij (na
ongeveer twee minuten). Zonder nieuw versienummer komt er geen release, alleen een test-APK. Met de hand een tag
maken via *Releases → Draft a new release* werkt ook nog. Bij elke wijziging in `android/` bouwt GitHub ook een test-APK (onder *Actions*, bij
de run, *Artifacts*).

## Klok van de Pi (tijd van de telefoon)

Een Raspberry Pi heeft geen klokbatterij. Thuis, op je eigen wifi, haalt de Pi de tijd van internet en klopt de klok
vanzelf. Onderweg op de hotspot is er geen internet: dan start de Pi met de tijd van de laatste keer uitzetten en
loopt vanaf daar door. Zonder hulp zouden de tijden in de chat, het logboek en bij APRS dan uren of dagen fout zijn.

Daarom zet AX25Chat de klok van de Pi gelijk met je telefoon:

- **De app** stuurt de tijd van de telefoon elke keer dat hij verbinding maakt met de Pi.
- **De webpagina** (chat, Radio, Status, op telefoon of laptop) stuurt de tijd van dat apparaat mee, hooguit eens
  per 10 minuten.
- De Pi gebruikt die tijd **alleen als hij geen internettijd heeft** en zijn klok meer dan 30 seconden afwijkt.
  Internettijd is nauwkeuriger en gaat altijd voor. Komt er later internet, dan zet de Pi zichzelf weer daarop.
- De nieuwe tijd wordt ook bewaard, zodat de Pi na het volgende opstarten niet weer bij de oude tijd begint.

Op **Status → Raspberry Pi** zie je de tijd van de Pi en waar hij vandaan komt (*gelijk met internettijd*,
*gelijkgezet met de app om 11:15*, of *geen internettijd*). Staat daar *geen internettijd*, open dan de app of
ververs de pagina. Let op: berichten die binnenkwamen vóór het gelijkzetten houden hun (verkeerde) tijd.

Zorg dat de klok van je telefoon goed staat (in Android: *Datum en tijd → Automatisch*). Op een PC doet AX25Chat
niets met de klok: die heeft een eigen klokbatterij en internettijd.

## Wisselen van set

Sluit de andere set aan en kies op het tabblad Set bij **2 Gebruiken** (Mijn sets) het profiel en *Gebruiken*.
Een nieuwe set? Doe **Zoek mijn set** opnieuw.

## Bijwerken

Bijwerken heeft internet nodig. Een Pi Zero 2W heeft alleen wifi, en die wifi is normaal de hotspot. Daarom zet
je de hotspot even uit en gaat de Pi via je thuis-wifi (de wifi die je in de Raspberry Pi Imager hebt ingevuld).

**Via de webpagina** (tabblad **Status**, blok *AX25Chat bijwerken*):

1. **Hotspot tijdelijk uitschakelen**, daarna **Hotspot uit, thuis-wifi aan**. Je telefoon verliest de verbinding.
2. Verbind je telefoon met je thuis-wifi en open `http://<naam van de Pi>.local` (bijvoorbeeld
   `http://ax25chat.local`). Lukt dat niet: zoek het adres van de Pi in je router.
3. Tabblad Status: je ziet *Thuis-wifi actief*. Kies **Controleren op nieuwe versie**, daarna **Nu bijwerken**.
   De voortgang staat op het scherm (op een Pi Zero 5 tot 15 minuten).
4. Klaar: de hotspot gaat na 1 minuut vanzelf weer aan. Verbind je telefoon weer met **AX25Chat-&lt;roepnaam&gt;**.

Vangnetten: lukt de thuis-wifi niet, dan staat de hotspot binnen 2 minuten weer aan. Na een uur, en na een
herstart, staat de hotspot altijd weer aan. Met **Hotspot nu weer aanzetten** kun je ook zonder bijwerken terug.

**Via ssh** (bijvoorbeeld met een netwerkkabel aan een Pi 4): typ `ax25chat-bijwerken`.

Instellingen, profielen en berichten blijven bewaard.

**Eén keer nodig:** was de Pi geïnstalleerd vóór er een bijwerkknop was, dan werkt de knop pas na één keer
bijwerken via ssh. Verbind je telefoon met de hotspot en log in met `ssh <gebruiker>@10.42.0.1`, dan:

```bash
~/ax25chat/hotspot.sh thuiswifi     # de ssh-verbinding valt weg; de Pi gaat naar je thuis-wifi
```

Verbind je laptop met de thuis-wifi, log opnieuw in met `ssh <gebruiker>@<naam>.local` en typ `ax25chat-bijwerken`.
Daarna `sudo reboot`: de hotspot is terug en de knop werkt voortaan.

## Uitzetten

Tabblad **Status** → *Pi uitschakelen*. Wacht tot het groene lampje niet meer knippert (± 20 seconden)
en haal dan pas de stroom eraf.

## AX25Chat op een PC (Linux)

Nog in de testfase. Je kunt AX25Chat ook zonder Pi gebruiken, op een gewone Linux-PC of laptop. De set hangt dan
met een DigiRig, een SignaLink of een eigen USB-kabel aan de PC. Voor Windows: zie het volgende hoofdstuk.

**Installeren** (Debian, Ubuntu, Linux Mint). Typ in een terminal, als gewone gebruiker:

```bash
bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installatie/linux/installeer.sh)
```

Het script installeert Direwolf, Hamlib en het eigen venster (pywebview), zet AX25Chat in `~/AX25Chat` en maakt
een snelkoppeling **AX25Chat** in het menu van je bureaublad. Zegt het script dat je uit en weer in moet loggen,
doe dat dan één keer: anders ziet AX25Chat de USB-poorten en de geluidskaart niet. Hetzelfde script nog een keer
draaien = **bijwerken**; je instellingen blijven bewaard.

**Starten:** kies **AX25Chat** in het menu, of typ `ax25chat` in een terminal. AX25Chat opent in een eigen venster
en start Direwolf (en bij CAT ook rigctld) zelf. Sluit je het venster, dan stoppen Direwolf en rigctld ook.
Lukt het eigen venster niet (pywebview ontbreekt), dan opent AX25Chat in je browser op `http://localhost:8080`.
Klik je nog een keer op het pictogram terwijl AX25Chat al draait, dan krijg je een tweede venster naar hetzelfde
programma.

Stel daarna alles in zoals op de Pi: tabblad **Radio**, roepnaam bij *Station*, dan tabblad **Set**, **Zoek mijn set**.

Zonder eigen venster, alleen in de browser: `python3 ~/AX25Chat/pc/ax25chat_pc.py`. Sluit dan af met Ctrl+C.

Wat anders is dan op de Pi:

- **Geen inloggen.** De webpagina is standaard alleen te zien op deze PC zelf, dus een wachtwoord is niet nodig.
  Wil je AX25Chat ook vanaf je telefoon gebruiken? Zie *Vanaf je telefoon of de app* hieronder.
- **Geen hotspot en geen Pi uitzetten.** Die onderdelen staan niet op het tabblad Status.
- **Instellingen apart.** Je instellingen, berichten, de kaart en het logboek van Direwolf staan in
  `~/.local/share/ax25chat`. Het tabblad Status laat zien waar precies.
- **Bijwerken:** tabblad **Status**, blok *Bijwerken*: **Controleren op nieuwe versie**, daarna **Nu bijwerken**. AX25Chat haalt de nieuwste versie van GitHub en start vanzelf opnieuw (ook Direwolf). Het installatiescript nog een keer draaien kan ook. `sudo apt update` werkt alleen Direwolf en Hamlib bij, niet AX25Chat.
- **Melding bij een nieuwe versie:** AX25Chat kijkt zelf of er een nieuwe versie op GitHub staat: kort na het
  starten en daarna eens per dag, zolang hij draait. Is er een nieuwe, dan verschijnt een **popup** *Nieuwe versie
  beschikbaar* met welke versie klaarstaat en twee knoppen:
  - **Bijwerken** brengt je naar *Bijwerken* op het tabblad Status, waar de wijzigingen staan en de knop **Nu bijwerken**.
  - **Later** sluit de popup. Hij komt dan niet steeds terug: pas bij de volgende keer dat je AX25Chat start (of als er
    daarna nóg een nieuwere versie verschijnt) zie je hem weer. Op het tabblad Status zelf komt de popup nooit.

  Daarnaast blijft er midden in de blauwe balk een kleine melding **Nieuwe versie beschikbaar · Bijwerken** staan,
  tussen je roepnaam en de frequentie in, zodat je na *Later* toch snel kunt bijwerken. Is het venster of scherm te
  smal (telefoon, klein venster), dan staat die melding als lichte strook onder de balk. De melding staat altijd
  náást de frequentie, nooit erin: klikken op de frequentie opent de frequentiekeuze, klikken op de melding gaat naar
  Bijwerken. Popup en melding verschijnen vanzelf, ook als de pagina al openstaat: een paar seconden na het starten,
  zonder verversen. AX25Chat werkt nooit vanzelf bij; dat doe jij. Zonder internet
  gebeurt er niets en zie je ook geen foutmelding. (Linux kijkt met `git fetch` naar GitHub; Windows kijkt naar de
  nieuwste release `win-v…`.)
- **Kaart downloaden** gaat gewoon via het internet van de PC.
- Draait er al een andere Direwolf (bijvoorbeeld voor een ander programma), sluit die dan eerst. AX25Chat gebruikt
  de poorten 8000 (AGW) en 8001 (KISS).

### Vanaf je telefoon of de app

Thuis vanuit de huiskamer werken terwijl de set in de shack aan de PC hangt: zet op het tabblad **Status**, blok
**Telefoon en app**, *Bereikbaar vanaf telefoon* aan. Dat werkt net als een Pi die op je thuis-wifi zit.

1. Tabblad **Status** → **Telefoon en app**. De eerste keer kies je een wachtwoord (minstens 8 tekens, twee keer
   invullen). Tik op **Bereikbaar maken vanaf telefoon**.
2. Onder *Aan* staat het adres van de PC met de poort, bijvoorbeeld **192.168.1.50:8080**.
3. In de **Android-app**: *Instellingen*, vul dat adres in (met `:8080` erachter) en sla op. In de **browser** van
   je telefoon: `http://192.168.1.50:8080`.
4. Telefoon en PC moeten op hetzelfde netwerk zitten (je eigen wifi; de PC mag met een kabel aan de router).

![Opstelling thuis: basisstation (bijv. IC-7300) met een USB-kabel aan de PC met AX25Chat, de PC aan de router, en de telefoon met de app via het thuis-wifi](opstelling-pc.svg)

Wat je dan hebt:

- **Chat, BBS, Kaart en de app** werken op je telefoon zonder inloggen, net als op de Pi. Iedereen op je thuis-wifi
  kan ze dus gebruiken; zet het uit als je dat niet wilt.
- **Radio en Status** vragen op de telefoon om inloggen: gebruiker `beheer` en jouw wachtwoord. Een goede inlog
  onthoudt AX25Chat 12 uur.
- **Op de PC zelf** blijft alles zonder inloggen.
- De keuze blijft bewaard: start je AX25Chat opnieuw, dan is hij weer bereikbaar. De poort blijft dan altijd 8080
  (of wat je met `--poort` kiest), want de app rekent erop.
- **Wachtwoord wijzigen:** in hetzelfde blok onder *Wachtwoord wijzigen*.
- **Uitzetten:** knop **Uitzetten**. Daarna is AX25Chat weer alleen op de PC te zien.
- Het adres van de PC kan veranderen als de router hem een ander adres geeft. Kijk dan opnieuw bij *Telefoon en
  app*. Wil je dat het vast blijft, geef de PC dan in je router een vast adres (*DHCP-reservering*).
- **Werkt het niet?** Kijk of er een firewall op de PC aan staat. Op Linux met `ufw`: `sudo ufw allow 8080/tcp`.
  Windows: zie hieronder bij *AX25Chat op Windows*.

### Laptop wakker houden (slaapstand en dichtklappen)

Gaat een laptop in slaapstand, dan stopt AX25Chat ook: geen chat, geen baken, Direwolf en de set liggen stil. Dat
gebeurt na een tijdje niets doen, of als je de klep dichtdoet. Vaak lijkt de laptop dan nog aan (lampje brandt,
ventilator draait even), maar hij slaapt wel. Daarom houdt AX25Chat op een PC de slaapstand tegen **zolang hij
draait**. Dit staat standaard aan.

- **Het scherm gaat wel gewoon uit** (en de schermbeveiliging werkt gewoon). AX25Chat houdt alleen de computer zelf
  wakker, niet het scherm. Dat scheelt stroom, belangrijk als je op een accu of noodstroom werkt.
- Sluit je AX25Chat, dan mag de PC weer slapen zoals je hebt ingesteld. Ook als AX25Chat vastloopt of crasht, is
  het blok meteen weg.
- **Aan of uit:** tabblad **Status**, blok **Wakker houden**: **Uitzetten** of **Wakker houden**. De keuze blijft
  bewaard (`wakker.json` in de map met instellingen).
- Wat het blok kost: niets extra. De PC blijft wel aan, dus een laptop op de accu raakt leger dan in slaapstand.
  Wil je stroom sparen als je niet aan het werk bent: sluit AX25Chat of zet *Wakker houden* uit.

**Linux.** AX25Chat vraagt het aan het systeem (`systemd-inhibit`, geen root nodig): geen slaapstand en geen actie
bij dichtklappen (`sleep:handle-lid-switch`). In het blok staat dan **Aan. Geen slaapstand en dichtklappen mag**.
Controleren in een terminal: `systemd-inhibit --list`; daar staat *AX25Chat* bij.

- Staat er **Aan, maar alleen tegen slaapstand**, dan mocht AX25Chat het dichtklappen niet tegenhouden (sommige
  systemen staan dat niet toe). Stel het dan zelf in, zie hieronder.
- Staat er **Lukt niet**, dan heeft je Linux geen systemd/logind (of draait AX25Chat niet in je eigen sessie,
  bijvoorbeeld via ssh). Stel het dan ook zelf in.

**Zelf instellen op Linux** (als het blok het niet kan, of als je het altijd zo wilt):

1. Makkelijkst: **Instellingen, Energie** (GNOME, Ubuntu) of **Energiebeheer** (Linux Mint, KDE): zet *Bij
   dichtklappen* (*Wanneer de klep gesloten wordt*) op **Niets doen**, voor netstroom en accu. Zet ook *Automatische
   pauzestand* / *Pauzestand na* op **Uit** als hij na een tijdje toch gaat slapen.
2. Werkt dat niet, of heb je geen bureaublad: open `/etc/systemd/logind.conf` als root
   (`sudo nano /etc/systemd/logind.conf`) en zet daarin (zonder `#` ervoor):

   ```ini
   HandleLidSwitch=ignore
   HandleLidSwitchExternalPower=ignore
   HandleLidSwitchDocked=ignore
   ```

   Sla op en herstart de laptop (of `sudo systemctl restart systemd-logind`; dan log je wel uit).
3. Nog steeds stil na dichtklappen? Kijk wat er gebeurde: `journalctl -b | grep -iE "lid|suspend|sleep"`. Staat
   daar *Suspending system...*, dan ging hij toch slapen. Stuur dat stuk op als je er niet uitkomt.

**Windows.** AX25Chat vraagt Windows om geen slaapstand na een tijdje niets doen (net als een
mediaspeler). Wat er gebeurt als je **de klep dichtdoet**, beslist Windows zelf; dat kan geen programma
tegenhouden. Wil je de laptop dichtklappen terwijl AX25Chat doorwerkt:

1. **Configuratiescherm**, **Energiebeheer** (of zoek in Start op *klep*), **Het gedrag van het sluiten van de klep
   bepalen** (*Het gedrag van de aan/uit-knoppen bepalen*).
2. Bij **Wanneer ik de klep sluit**: **Niets doen**, voor *Op accu* en *Aangesloten*. **Wijzigingen opslaan**.

Of in een opdrachtprompt: `powercfg /setacvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0`,
`powercfg /setdcvalueindex SCHEME_CURRENT SUB_BUTTONS LIDACTION 0` en daarna `powercfg /setactive SCHEME_CURRENT`.
Controleren of AX25Chat de slaapstand tegenhoudt: als beheerder `powercfg /requests`; onder *SYSTEM* staat dan
*AX25Chat.exe*.

**Let op met een dichte laptop:** in een tas of op een kussen kan hij warm worden. Laat hem ergens liggen waar de
lucht erbij kan. En laat een dichte laptop op de accu niet onbedoeld leeg lopen.

**Opties bij het starten** (achter `ax25chat` of achter `ax25chat_pc.py`):

| Optie | Wat het doet |
|---|---|
| `--geen-browser` | Alleen bij `ax25chat_pc.py`: start zonder de browser te openen. Open zelf `http://localhost:8080`. |
| `--poort 8090` | Een andere poort voor de webpagina, als 8080 al bezet is. |
| `--thuisnetwerk` | Zet *Bereikbaar vanaf telefoon* aan (zie hierboven) en houdt dat zo. Er moet al een wachtwoord zijn. Makkelijker: de knop op het tabblad Status. |
| `--wachtwoord` | Wachtwoord instellen of wijzigen in de terminal (gebruiker `beheer`). Kan ook op het tabblad Status, blok *Telefoon en app*. |

## AX25Chat op Windows

Nog in de testfase. Op Windows 10 of 11 werkt AX25Chat als gewoon programma, met de set via een DigiRig, een
SCU-17 of de USB-kabel van een Icom.

**Installeren:** download `AX25Chat-setup-<versie>.exe` bij de nieuwste release met een naam die met `win-v` begint
(GitHub, *Releases*) en start het. Beheerdersrechten zijn niet nodig. Windows kan waarschuwen dat de uitgever
onbekend is: kies *Meer informatie* en *Toch uitvoeren*. Direwolf en Hamlib (rigctld) zitten in de installer; je
hoeft niets anders te installeren. Daarna staat **AX25Chat** in het Startmenu (en eventueel op het bureaublad).

**Virusscanner (Norton en andere): geef Direwolf één keer toegang.** Vraagt je virusscanner of Direwolf
(`direwolf.exe`) mag draaien of verbinding mag maken, kies dan **Toestaan**, ook voor de volgende keren. Zonder
Direwolf kan AX25Chat niets zenden of ontvangen. Je merkt het aan de melding *Direwolf draait niet* op de pagina Chat,
of *Direwolf is niet bereikbaar*, terwijl de set goed is ingesteld.

- **Geen vraag gezien, of per ongeluk geblokkeerd?** Kijk in de geschiedenis of de quarantaine van de virusscanner of
  `direwolf.exe` daar staat. Zet het terug en maak een uitzondering voor de map
  `%LOCALAPPDATA%\Programs\AX25Chat\direwolf` (plak dat pad in de adresbalk van de Verkenner om te zien of
  `direwolf.exe` er nog staat). Is het bestand weg, installeer AX25Chat dan opnieuw over de oude versie heen.
  Sluit AX25Chat daarna en start het opnieuw.
- **Bij Norton** maak je de uitzondering zo: open Norton, *Security* (Beveiliging), bij *Scans* op *Open*, tabblad
  *Exclusions* (Uitsluitingen), *Add exclusion* (Uitsluiting toevoegen), en kies de map hierboven. De namen kunnen
  per versie van Norton iets anders zijn.
- Maak alleen een uitzondering voor deze map, en zet de virusscanner niet uit. Doe dit alleen als je AX25Chat van
  onze releasepagina op GitHub hebt.
- Dit is iets anders dan de vraag van de **Windows Firewall** over Direwolf (zie verderop): die mag je wel annuleren.

**Bijwerken:** is er een nieuwe versie, dan staat midden in de blauwe balk **Nieuwe versie beschikbaar · Bijwerken**
(bij een smal venster als strook onder de balk; vanaf versie 0.8, in het midden vanaf 0.14; AX25Chat kijkt bij het starten en daarna eens per dag, alleen met internet). Of zelf: tabblad **Status**, blok *Bijwerken*: **Controleren op nieuwe versie**, daarna **Nu bijwerken**. AX25Chat downloadt de nieuwe installer, sluit en start de installer; daarna start AX25Chat vanzelf weer. Met de hand kan ook: download de nieuwe installer van [de releasepagina](https://github.com/ieddev/AX25Chat/releases) en installeer over de oude heen. Doe dat ook als bijwerken een fout over een *certificaat* geeft: kijk eerst of de datum van de computer goed staat; een virusscanner die beveiligde verbindingen controleert, kan het ook geven. Vanaf win-v0.86 slaat AX25Chat verlopen certificaten over die nog in Windows staan. **Verwijderen:** via Instellingen, Apps. Je
instellingen staan apart in `%APPDATA%\AX25Chat` en blijven bewaard.

Wat anders is dan op de Pi en op Linux:

- **Zoek mijn set** herkent de set aan de COM-poorten en de geluidskaart die aan hetzelfde USB-hubje hangen, net als
  op de Pi. De poorten heten hier `COM5`, `COM6` enzovoort. De geluidskaart heet zoals in Windows, bijvoorbeeld
  `USB Audio CODEC` of `2- USB PnP Sound Device`.
- **Geluidsniveaus** stel je in bij Windows: *Instellingen, Systeem, Geluid*. Kies bij *Uitvoer* de geluidskaart
  van de set voor het zendniveau (begin rond 50%) en bij *Invoer* voor het ontvangstniveau. AX25Chat heeft hier
  geen schuifjes.
- **De schuif van direwolf in de Volumemixer** (*Instellingen, Systeem, Geluid, Volumemixer*, onder *Apps*): Windows
  geeft elk programma dat geluid afspeelt een eigen schuif, en Direwolf speelt geluid af als hij zendt. Die schuif
  regelt dus het **zenden** (de zwaai), bovenop het uitvoerniveau van de geluidskaart; met ontvangen heeft hij niets
  te maken (dat is de *Invoer*-schuif). Getest door PD3PAM (19-12-2026). Zet hem op 100 en regel de zwaai met het
  uitvoerniveau van de geluidskaart. Tussen twee uitzendingen staat de regel vaak **grijs** (soms op 1) en kun je
  hem niet verschuiven: dan heeft Direwolf geen actieve geluidssessie. Dat is gewoon Windows (WSJT-X staat er net zo
  bij); verschuif hem vlak na of tijdens een testuitzending (*Lang (6 s)*). In win-v0.72 en 0.73 liet AX25Chat deze
  schuif zien bij stap 4; dat was te verwarrend en is in win-v0.74 weer weggehaald.
- **Audioverbeteringen uit:** zet bij *Invoer*, de geluidskaart van de set (bijv. *Microfoon (USB Audio CODEC)*),
  **Audioverbeteringen** (Audio enhancements) uit. Staan die aan, dan kan Windows het packetgeluid wegfilteren: de
  meter in Windows slaat dan wel uit, maar Direwolf hoort (bijna) niets (ontvangstniveau 0 of 1). Zo gevonden door
  PA7HS (FT-991A, 12-12-2026) en daarna PD3F (FT-991A). Vanaf win-v0.63 staat deze tip daarom als oranje blok
  bij **1 Zoek mijn set** en bij **3 Luistertest** (alleen op Windows; op de Pi en Linux bestaat die instelling niet).
  Kijk ook bij *Privacy en beveiliging, Microfoon* of bureaublad-apps de microfoon mogen
  gebruiken, en sluit programma's als TeamSpeak die dezelfde geluidskaart gebruiken.
- **Twee sets met bijna dezelfde naam:** Windows zet een nummer voor de naam van de tweede geluidskaart, bijvoorbeeld *USB Audio CODEC*
  voor de IC-9700 en *4- USB Audio CODEC* voor de SCU-17 met FT-818. Volume en Audioverbeteringen stel je per geluidskaart in. Bij de
  uitslag van de luistertest staat welke naam bij de gekozen set hoort. Dat nummer kan veranderen als je de kabel in een andere
  USB-poort steekt.
- **Kabel in een andere USB-poort gestoken:** AX25Chat zoekt bij het starten van Direwolf en bij de luistertest vanzelf de goede
  geluidskaart weer op. Dat kan omdat de geluidskaart en de COM-poort van een set samen op één USB-aansluiting zitten. Bij de luistertest
  zie je dan de oude en de nieuwe naam. **Let op:** Windows ziet dit als een nieuw apparaat en zet *Audioverbeteringen* weer aan.
  Zet die weer uit, kijk het volume na en doe de luistertest. Koos je zelf bij *Handmatig instellen* een losse geluidskaart naast de USB van de
  set, dan laat AX25Chat die keuze staan.
- **Voice Clarity uitschakelen in Apparaatbeheer is niet genoeg:** *Voice Clarity* is een van de keuzes onder *Audioverbeteringen* in Windows 11.
  Je hoort soms de tip om het in *Apparaatbeheer* bij *Geluidsverwerkingsobjecten (APO's)* uit te schakelen, zodat je er daarna geen omkijken
  meer naar hebt. Dat werkte bij onze test niet (IC-9700, 29-12-2026). Na opnieuw starten met de kabel in een nieuwe USB-poort stond de
  microfoon weer op *Voice Clarity* en stonden de luidsprekers op *Standaardeffecten van apparaat*. De luistertest gaf gemiddeld 62 met Voice
  Clarity aan, 74 met uit en 61 met weer aan. Met het onderdeel in Apparaatbeheer weer ingeschakeld was dat 56 en 75, dus bijna hetzelfde.
  Alleen de keuze bij de geluidskaart zelf maakt verschil. Zet *Audioverbeteringen* dus per geluidskaart op *Uit*, bij de invoer en bij de uitvoer, en kijk dat
  na elke keer dat je een andere USB-poort gebruikt.
- **Meldingen 'Could not open tocalls.yaml / symbols-new.txt'** in het log van Direwolf zijn onschuldig. Vanaf
  win-v0.55 levert AX25Chat die bestanden mee, zodat Direwolf het type set en de nieuwere APRS-symbolen van andere
  stations kan benoemen.
- **Luistertest:** AX25Chat vraagt Direwolf om het ontvangstniveau (0 tot 100). Rond 50 is goed, onder 25 te zacht,
  boven 90 te hard; het advies zegt waar je het regelt (volumeknop van de set of het opnameniveau in Windows). Open
  even de ruisonderdrukking (squelch) van de set en tik op de knop; het duurt hooguit 15 seconden. Tot en met
  win-v0.46 zei de luistertest op Windows vaak *Direwolf meldde geen geluidsniveau*, ook als er wel geluid binnenkwam:
  Direwolf hield zijn meldingen minutenlang vast in een buffer. Vanaf win-v0.47 komen ze meteen door (ook het
  *Log van Direwolf* en de regels na een testuitzending).
- **GPS-muis** voor het baken werkt op Windows nog niet. Gebruik een vaste positie of de GPS van je telefoon (app).
- **Zenden met een Icom via USB:** vanaf win-v0.9 gaat dit net als op Linux via CAT: Direwolf vraagt rigctld de
  set op zenden te zetten. Daarvoor zit in AX25Chat een eigen Direwolf, gebouwd mét Hamlib (de gewone Direwolf voor
  Windows heeft dat niet). Zet *USB SEND* op **OFF**; DATA VOX is niet nodig.
  - **IC-7300** (één USB-poort): Zoek mijn set kiest *CAT*, zenden gaat via CAT. Tot en met win-v0.8 kon dat niet en
    zond de 7300 op Windows niet (alleen met DATA VOX).
  - **IC-9700** (twee USB-poorten): ook via CAT. Had je de 9700 vóór win-v0.9 ingesteld met RTS op poort B
    (*USB SEND* op *USB (B) RTS*), dan houdt AX25Chat dat aan. Wil je over op CAT: doe Zoek mijn set opnieuw en
    kies het voorstel.
  - In het log van Direwolf (Status) zie je bij het starten een regel over Hamlib. Staat daar een fout, dan kan
    Direwolf rigctld niet bereiken: kijk of de set aan staat en CAT werkt (frequentie in de balk).
- **Wakker houden** (vanaf versie 0.45): AX25Chat houdt de slaapstand tegen zolang hij draait; het scherm gaat wel
  uit. Wat er bij het **dichtklappen** gebeurt, stel je in bij Windows: zie *Laptop wakker houden* in het hoofdstuk
  over Linux hierboven, deel *Windows*.
- Het logboek van AX25Chat zelf staat in `%APPDATA%\AX25Chat\logboek\ax25chat.log`, dat van Direwolf ernaast.
- Het eigen venster gebruikt Microsoft Edge WebView2 (zit in Windows 10 en 11). Ontbreekt dat, dan opent AX25Chat
  in je browser op `http://localhost:8080`.
- **Windows Firewall** vraagt de eerste keer of Direwolf het netwerk mag gebruiken. Direwolf opent de poorten
  8000 en 8001 voor AX25Chat zelf. Je mag *Annuleren* kiezen: AX25Chat praat met Direwolf op dezelfde PC, en
  dat houdt de firewall niet tegen. Alleen als een ander programma op een andere computer Direwolf wil gebruiken,
  kies je *Toegang toestaan* (alleen privénetwerken). rigctld luistert alleen op de PC zelf en vraagt niets.
- Het tabblad Set zoekt bij de eerste keer openen de USB-apparaten op via Windows. Dat kan een paar seconden
  duren; daarna onthoudt AX25Chat het een halve minuut. **Zoek mijn set** kijkt altijd opnieuw.
- In het Startmenu staat ook **AX25Chat (in de browser)**: dat opent AX25Chat zonder eigen venster in je gewone
  browser (`AX25Chat.exe --browser`). Handig als het eigen venster niet wil.
- **Vanaf je telefoon of de app** (vanaf versie 0.8): net als op Linux, tabblad Status, blok *Telefoon en app* (zie
  hierboven). De Windows Firewall laat zonder regel niets binnen. Bij **Bereikbaar maken vanaf telefoon** maakt
  AX25Chat daarom één keer de regel *AX25Chat (telefoon, poort 8080)*: binnenkomend, alleen die poort, alleen
  **privénetwerken**. Windows vraagt daarvoor toestemming (*Wilt u toestaan dat deze app wijzigingen aanbrengt?*,
  Windows-opdrachtprocessor of netsh): kies **Ja**. Geen beheerder? Dan vraagt Windows om het wachtwoord van een
  beheerder. Kies je *Nee*, dan meldt AX25Chat dat, en vraagt Windows het vaak later zelf (*Toegang toestaan* bij
  privénetwerken).
  - Je thuisnetwerk moet in Windows op **Privé** staan: *Instellingen, Netwerk en internet*, je wifi of
    ethernet, *Netwerkprofieltype: Privé*. Op *Openbaar* komt de telefoon er niet in.
  - Regel bekijken of weghalen: *Windows Defender Firewall met geavanceerde beveiliging, Regels voor binnenkomende
    verbindingen*, de regel *AX25Chat (telefoon, …)*. Na *Uitzetten* in AX25Chat blijft de regel staan, maar
    luistert AX25Chat niet meer op het netwerk, dus komt er niets binnen. Bij verwijderen van AX25Chat blijft
    de regel ook staan; haal hem dan hier weg als je wilt.
- Is poort 8080 al in gebruik door een ander programma, dan kiest het venster vanzelf een andere vrije poort. Met
  *Bereikbaar vanaf telefoon*, `--thuisnetwerk` of `--poort` blijft de poort vast, want de telefoon en de app
  rekenen erop.
- **AX25Chat start niet of verdwijnt meteen:** start het als gewone gebruiker, niet als administrator. Kijk in
  *Taakbeheer* of er nog een `AX25Chat.exe` hangt en beëindig die. Lukt het daarna nog niet, stuur dan
  `%APPDATA%\AX25Chat\logboek\ax25chat.log` op (plak dat pad in de adresbalk van de Verkenner). Daarin staat per
  start hoe ver het kwam: *AX25Chat start*, *Webserver klaar*, *Venster openen*, *Venster geladen*. Kan AX25Chat
  echt niet starten, dan laat het ook een melding in beeld zien.

## Problemen oplossen

| Probleem | Oplossing |
|---|---|
| Hotspot niet te zien | Wacht een minuut na het opstarten; de bewaker zet hem vanzelf aan. Nog niet? `sudo systemctl status ax25chat-ap` |
| Pagina laadt niet | Ben je met de hotspot verbonden? Gebruik `http://` (niet https) |
| Zoek mijn set vindt niets | Set aan? USB-kabel goed? Bij een Icom: *CI-V USB Port* op *Unlink from [REMOTE]*. Nog steeds niet: stuur het [zoeklog](#zoeklog-als-je-set-niet-gevonden-wordt) naar de maker |
| *COM5 is bezet door ...* / set springt niet naar 144,800 | Een ander programma (Ham Radio Deluxe, WSJT-X, flrig ...) heeft de CAT-poort open. Sluit het (ook rechtsonder bij de klok) en doe Zoek mijn set opnieuw. Zie [CAT-poort bezet](#cat-poort-bezet-door-een-ander-programma) |
| Set gaat niet zenden | Tabblad Status → log van Direwolf. Kijk bij Handmatig instellen naar de besturing (CAT, RTS, VOX) |
| Niets ontvangen | Licht het display van de set op als een ander zendt? Zo niet: squelch/toon, bij een Baofeng SAVE uit. Wel, maar niets in de Monitor: bij een Baofeng WN op WIDE. Zie [UV-5R](#instellingen-op-de-baofeng-uv-5r). Luistertest doen: *te zacht* of *overstuurd*? Zie [Ontvangstniveau afstellen](#ontvangstniveau-afstellen-luistertest). Staat de set op de goede frequentie? |
| App: *geen verbinding met de Pi* (of *de PC*, *AX25Chat*) | Ben je met de wifi van de Pi verbonden (en *Verbonden blijven* gekozen)? Klopt het adres bij Instellingen? Thuis: het adres van de Pi op je eigen wifi. Met een PC: staat *Bereikbaar vanaf telefoon* aan (Status → Telefoon en app) en staat `:8080` achter het adres? |
| App installeert niet over de oude heen | Een test-APK uit Actions heeft een andere sleutel dan een release. Verwijder de app en installeer opnieuw (berichten staan op de Pi). |
| Kaart blijft grijs | Op het tabblad Radio de offline kaart downloaden (met internet), of bij *Kaart* kiezen voor *Automatisch* of *Alleen online* als je internet hebt. Stations staan er ook zonder op. |
| Station niet op de kaart | Staat het in de Monitor? Alleen frames met een APRS-positie komen op de kaart (geen berichten of status). |
| Log bekijken via ssh | `journalctl -u ax25chat-direwolf -f` |
| Kom je er niet uit? | Status → [Probleem melden](#probleem-melden-vanaf-win-v076): beschrijf het en tik op Versturen. De logboeken gaan vanzelf mee |

### Probleem melden (vanaf win-v0.76)

Werkt iets niet zoals je verwacht? Meld het, ook als je niet zeker weet of het aan AX25Chat ligt. Zo'n melding helpt
de maker enorm, zeker nu AX25Chat nog in de beta-fase is.

Je vindt het op het tabblad **Status → Probleem melden** (ook via **Over… → Probleem melden…**).

1. Schrijf bij **Wat ging er mis?** wat je deed en wat er gebeurde. Noem je set en hoe hij aangesloten is.
2. Vul eventueel je **e-mailadres** in. Dan kan de maker je antwoorden. AX25Chat onthoudt het voor de volgende keer.
   Laat je het leeg, dan komt de melding wel aan, maar kan de maker niet reageren.
3. Laat **Logboeken meesturen** aan staan.
4. Tik op **Versturen**.

AX25Chat stuurt dan je beschrijving met een samenvatting en de laatste regels van de logboeken naar de maker
(ieddev@gmail.com). Dat gaat via de server van de setprofielen op ied.nl, die het meteen doormailt en niets
bewaart. Je hebt dus geen mailprogramma nodig. Er gaat pas iets weg als je op Versturen tikt.

Wat er meegaat, zie je onder **Bekijk wat er meegaat**:

- de versie van AX25Chat, Pi/Linux/Windows en de versie van Python en Hamlib;
- je roepnaam, de set, CAT (model, poort, snelheid), PTT, de geluidskaart, de frequentie en of de diensten draaien;
- de laatste 400 regels van het logboek van AX25Chat, 300 van Direwolf en 150 van rigctld (CAT);
- het zoeklog van de laatste keer Zoek mijn set (als je gezocht hebt).

Er staan geen wachtwoorden in. Wil je de logboeken niet meesturen, zet dan het vinkje uit.

**Geen internet** (bijvoorbeeld de Pi als hotspot onderweg)? Dan zegt AX25Chat dat versturen niet lukte en blijft je
tekst staan. Pas dan verschijnen **Opnieuw versturen**, **Opslaan als bestand** (`ax25chat-probleem.txt`, stuur dat
later als bijlage mee in een mail aan ieddev@gmail.com) en **Zelf mailen** (opent je mailprogramma met je beschrijving
er al in; voeg het bestand zelf toe). Lukt versturen wel, dan hoef je niets meer te doen.
