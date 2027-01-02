# AX25Chat

**Packetradio, APRS en BBS voor zendamateurs**, op Windows, Linux, Raspberry Pi en Android. Uitleg, downloads en geteste
sets staan op de website: **[ied.nl/ax25chat](https://ied.nl/ax25chat/)**.

**English:** AX25Chat is packet radio chat, APRS and BBS for radio amateurs, in English, German and Dutch. Choose the language at
the top right. Manuals: [Windows](docs/AX25Chat-Windows-EN.pdf), [Linux](docs/AX25Chat-Linux-EN.pdf), [Android app](docs/AX25Chat-App-EN.pdf).

**Deutsch:** AX25Chat ist Packet-Radio-Chat, APRS und BBS für Funkamateure, auf Deutsch, Englisch und Niederländisch. Die Sprache
wählst du oben rechts. Anleitungen: [Windows](docs/AX25Chat-Windows-DE.pdf), [Linux](docs/AX25Chat-Linux-DE.pdf), [Android-App](docs/AX25Chat-App-DE.pdf).

Chatten via **AX.25 packetradio** met je telefoon of laptop. Je typt een bericht, een Raspberry Pi
met **Direwolf** maakt er packet-geluid van en je set zendt het uit. Wat binnenkomt, lees je weer
op je scherm. En natuurlijk is er een Windows versie en een Linux versie zodat je ook in je 
shack met AX25Chat kunt werken.

```
telefoon / laptop ──wifi──► RASPBERRY PI (hotspot 10.42.0.1) ──USB──► SET ──► 2 m
                             webserver · Direwolf · rigctld
```

Onderweg met een Baofeng UV-5R, een DigiRig, een Pi Zero 2W en je telefoon, of in de shack met een
IC-9700, IC-7300, FT-818, FT-991A, FTDX3000 of FTX-1. Eén set tegelijk, één gebruiker per Pi. Op de amateurband gaat niets
versleuteld: berichten gaan als gewone, leesbare tekst.

![Opstelling onderweg: Yaesu FTM-200D met een datakabel aan een DigiRig, de DigiRig met een USB-kabel aan een Raspberry Pi Zero met AX25Chat, en de telefoon via wifi aan de Pi](docs/opstelling-ftm200d.svg)

**Stand van zaken:** de Pi (hotspot, Direwolf, CAT, Zoek mijn set), chatten (berichten met bevestiging, CQ,
monitor), de BBS-terminal, het APRS-baken, het tekstbaken, de kaart, de Android-app en de versies voor Linux en
Windows werken en worden door gebruikers getest. Zoek mijn set gebruikt gedeelde **setprofielen** van
[ied.nl](https://ied.nl/ax25chat/geteste-sets/): instellingen die bij andere gebruikers werkten. Op het tabblad BBS verbind je met een bestaande BBS of node
(AX25Chat is zelf geen BBS).

## Hoe het chatten werkt

Berichten gaan als **APRS-bericht** de lucht in, als gewone tekst. Zo kunnen ook APRSdroid, Kenwood- en
Yaesu-sets en andere APRS-stations ze lezen en beantwoorden:

```
PD3PAM-7>APZAXC::PA1ABC-9 :Hoi, hoor je me?{12      bericht aan PA1ABC-9 (nummer 12)
PA1ABC-9>APZAXC::PD3PAM-7 :ack12                     bevestiging terug
PD3PAM-7>APZAXC::CQ       :CQ CQ de PD3PAM           aan iedereen, zonder bevestiging
```

Een bericht aan een station wordt herhaald tot de bevestiging binnen is (hoogstens 5 keer, in ongeveer
6 minuten). Met **Stop** breek je dat eerder af. Langer dan 67 tekens wordt opgesplitst. Alles wat de Pi verder hoort, staat in de **Monitor**.

**APRS-baken alleen met CAT:** het baken zendt altijd op 144,800. Staat je set op een andere frequentie (bijv.
144,925 om te chatten), dan zet de Pi hem even op 144,800 en daarna terug. Dat kan alleen als de Pi de set via **CAT**
kan bedienen. Een set zonder CAT, zoals de **Baofeng UV-5R** of de **Motorola GM-340** met een DigiRig, stel je met
de hand in: daarmee kun je het baken niet naast het chatten aanzetten. Het baken zendt dan alleen als je de set zelf
op 144,800 zet en bij Station ook 144,800 kiest (je chat dan ook op 144,800). Let op: **Station** is je
chatfrequentie. APRS van anderen (posities en berichten op 144,800) hoor je alleen als Station zelf op 144,800 staat.
Buiten Europa kun je bij het baken een andere APRS-frequentie invullen (bijv. 144,390).
Met een HF-set kan het baken ook op **HF 30 m** (10,1476 MHz, 300 baud). Zie
[docs/PROCEDURE.md](docs/PROCEDURE.md#aprs-baken-je-positie-op-de-kaart).

**BBS en node:** op het tabblad BBS verbind je met een BBS of node, rechtstreeks of **via een digipeater**. Er zijn
snelknoppen per soort (node, BBS, chat), een venster om een **bericht te schrijven** en te lezen, **post automatisch
ophalen**, **automatisch opnieuw verbinden** als de verbinding wegvalt, en van elke verbinding een **sessielog**. Zie
[docs/PROCEDURE.md](docs/PROCEDURE.md#bbs-connected-mode).

**Tekstbaken:** naast het APRS-baken kan AX25Chat om de zoveel minuten een korte tekst zenden, zoals nodes en BBS'en
doen (bijv. `PD3PAM>ID:PD3PAM mobiel bij Deventer`), op de frequentie van Station of een vaste frequentie zoals
144,925. Zie [docs/PROCEDURE.md](docs/PROCEDURE.md#tekstbaken-laten-zien-dat-je-er-bent).

**Rapportage (PC):** op een Linux- of Windows-PC kan AX25Chat de packetstations die het hoort op je chat- en
tekstbakenfrequentie melden aan [PSKReporter](https://pskreporter.info) (modus PKT). Zo zien gebruikers van elkaar
op welke packetfrequentie ze QRV zijn. Standaard uit. Zie
[docs/PROCEDURE.md](docs/PROCEDURE.md#rapportage-melden-aan-pskreporter-pc).

## Frequenties

Bij **Station** (tabblad Radio) kies je de frequentie uit een vaste **voorkeuzelijst** met bekende
packetfrequenties. Elke frequentie heeft zijn eigen mode en snelheid. Met CAT zet de Pi de set daarop, en Direwolf
krijgt de goede snelheid:

| Band | Frequentie (dial, MHz) | Mode | Baud |
|---|---|---|---|
| 2 m | 144,800 (APRS) | FM-D | 1200 |
| 2 m | 144,850 - 144,950 (12,5 kHz-stappen, standaard 144,900) | FM-D | 1200 |
| 70 cm | 438,175 | FM-D | 9600 |
| 20 m | 14,1025 | USB-D | 300 |
| 30 m | 10,1476 (HF-APRS) | USB-D | 300 |
| 40 m | 7,0476 | USB-D | 300 |
| 80 m | 3,6103 | USB-D | 300 |
| CB 27 MHz | 27,235 / 27,245 / 27,395 (kanaal 24, 25, 39) | FM-D | 1200 (alleen luisteren) |

**CB:** op 27 MHz luistert AX25Chat alleen. Zenden op CB mag in Nederland alleen met een goedgekeurde CB-set, niet
met een amateurset of je amateurroepnaam; AX25Chat zendt daar dus niets (geen chat, CQ, ack, BBS of baken).

**Zelf aanpassen:** de lijst staat in `voorkeuze.json` in de map met instellingen (Pi `~/ax25chat/`, Linux
`~/.local/share/ax25chat/`, Windows `%APPDATA%\AX25Chat\`). Je wijzigt hem met een teksteditor of op de webpagina
onder Radio → Mijn frequenties → **Voorkeuzelijst**. Daar staat ook *Terug naar standaard*. Frequenties van stations
bij jou in de buurt zet je bij **Mijn frequenties**. Die gaan voor de voorkeuzelijst.

**HF (300 baud):** de HF-waarden zijn dial-frequenties voor USB-D met de tonen 1600/1800 Hz. Het signaal ligt
1,7 kHz hoger. Zie ze als richtwaarde en stem de eerste keer af tot de tonen rond 1600/1800 Hz staan. Direwolf
luistert met 9 decoders, dus je mag ongeveer 120 Hz naast zitten. Zet de goede dial daarna bij Mijn frequenties,
dan klopt hij altijd. Op 2 m en 70 cm (FM) hoef je niets af te stemmen. Uitleg in
[docs/PROCEDURE.md](docs/PROCEDURE.md#voorkeuzelijst-bekende-packetfrequenties).

## Kaart en app

Op het tabblad **Kaart** staan de stations die je hoort met een APRS-positie, op een offline kaart van
Nederland (PDOK). Nodes en BBS'en zonder APRS-positie staan er ook op als hun locator bekend is (uit hun baken,
of zelf ingevuld), met een eigen symbool op het midden van het locatorvak. De kaart download je eenmalig met internet op het tabblad Radio; daarna werkt hij zonder internet. Met internet
laat de online kaart (OpenStreetMap) ook de rest van Europa zien.
Onder de kaart staat **Onlangs gehoord**: iedereen die je hoorde, ook zonder positie, rechtstreeks of via welke
digipeater, met frequentie en afstand.

**Android-app:** voor dagelijks gebruik (chat met meldingen, kaart, BBS), met de Pi of met AX25Chat op een
Linux- of Windows-PC. Download de APK bij
[Releases](https://github.com/ieddev/AX25Chat/releases); uitleg in [docs/PROCEDURE.md](docs/PROCEDURE.md#android-app).
Handleiding om te printen: [docs/AX25Chat-App.pdf](docs/AX25Chat-App.pdf). De broncode staat in `android/`.

## Installeren

1. Zet met de **Raspberry Pi Imager** *Raspberry Pi OS Lite (64-bit)* op een SD-kaart.
   Bij *OS-instellingen bewerken*: een gebruiker, SSH aan, je wifi, tijdzone Europe/Amsterdam.
2. Start de Pi, log in (`ssh <gebruiker>@<naam>.local`) en typ:

```bash
bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installeer.sh)
```

3. Beantwoord de vragen (roepnaam met SSID, wachtwoorden) en herstart.
4. Verbind je telefoon met de wifi **AX25Chat-&lt;roepnaam&gt;** en open **http://10.42.0.1**.
   Op het tabblad **Radio** (gebruiker *beheer*) je roepnaam, dan op het tabblad **Set** de 5 stappen: **Zoek mijn
   set**, **Gebruiken**, de **luistertest**, een **testuitzending** en *Werkte het?*

Bijwerken: tabblad **Status**, *AX25Chat bijwerken*. Een Pi Zero zet daarvoor even de hotspot uit en gaat via je
thuis-wifi; daarna komt de hotspot vanzelf terug. Of via ssh: `ax25chat-bijwerken`. Instellingen blijven bewaard.

**Zonder Pi, op een Linux-PC** (testfase), in een eigen programmavenster:

```bash
bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installatie/linux/installeer.sh)
```

Daarna staat **AX25Chat** in het menu. Zie *AX25Chat op een PC* in de procedure.
Thuis vanuit de huiskamer met je telefoon of de app op die PC werken: tabblad **Status** → **Telefoon en app** →
*Bereikbaar maken vanaf telefoon*, en vul in de app het adres in dat daar staat (bijv. `192.168.1.50:8080`).
![Opstelling thuis: basisstation (bijv. IC-7300) met een USB-kabel aan de PC met AX25Chat, de PC aan de router, en de telefoon met de app via het thuis-wifi](docs/opstelling-pc.svg)

Staat er een nieuwe versie op GitHub, dan meldt AX25Chat dat bovenin: **Nieuwe versie beschikbaar · Bijwerken**.

Op een laptop houdt AX25Chat de slaapstand tegen zolang hij draait (op Linux ook bij dichtklappen); het scherm gaat wel uit. Zie *Laptop wakker houden* in de procedure.

**Op Windows** (testfase): download `AX25Chat-setup-<versie>.exe` bij de nieuwste `win-v`-release. Vraagt je virusscanner (bijvoorbeeld Norton) of Direwolf mag draaien, kies dan eenmalig *Toestaan*. Zie *AX25Chat op Windows* in de procedure.

De volledige procedure, met per set waar je op moet letten, staat in [docs/PROCEDURE.md](docs/PROCEDURE.md).
Om te printen of offline te lezen is er per variant een handleiding (stand 2-1-2027):

| Handleiding | Voor |
|---|---|
| [AX25Chat-handleiding.pdf](docs/AX25Chat-handleiding.pdf) | Raspberry Pi met hotspot: README, procedure en testplan in één PDF |
| [AX25Chat-Linux.pdf](docs/AX25Chat-Linux.pdf) ([Engels](docs/AX25Chat-Linux-EN.pdf), [Duits](docs/AX25Chat-Linux-DE.pdf)) | AX25Chat als programma op een Linux-PC |
| [AX25Chat-Windows.pdf](docs/AX25Chat-Windows.pdf) ([Engels](docs/AX25Chat-Windows-EN.pdf), [Duits](docs/AX25Chat-Windows-DE.pdf)) | AX25Chat als programma op een Windows-PC |
| [AX25Chat-App.pdf](docs/AX25Chat-App.pdf) ([Engels](docs/AX25Chat-App-EN.pdf), [Duits](docs/AX25Chat-App-DE.pdf)) | de Android-app, met een Pi of een PC |

## Testen

Zie [docs/TESTPLAN.md](docs/TESTPLAN.md): scenario's per set voor installatie, Zoek mijn set,
frequentie, luistertest en testuitzending.

De code zelf testen, zonder hardware: `python3 -m unittest discover -s tests`.
Is Hamlib geïnstalleerd (`rigctld`), dan wordt ook het zetten van de mode op een nagebootste IC-9700 getest.

## Inhoud

| Map | Wat |
|---|---|
| `installeer.sh` | Installeert en werkt bij |
| `gemeenschappelijk/` | Set en modem: Zoek mijn set, CAT (rigctld), Direwolf, USB-herkenning, AX.25/KISS, hotspot, diensten. De bestanden `rig_*.py` zijn een vaste kopie uit [RigReady](https://github.com/ieddev/rigready): daar wijzigen, niet hier |
| `chat/` | De chat (APRS-berichten, bevestigen, herhalen, monitor), de chatpagina en de webserver (tabbladen Chat, Radio en Status) |
| `pc/` | AX25Chat op een gewone PC zonder Pi: eigen venster (`ax25chat_venster.py`) of in de browser (`ax25chat_pc.py`) |
| `installatie/windows/` | Inno Setup-script voor de Windows-installer (gebouwd door GitHub Actions) |
| `installatie/linux/` | Installeert en werkt bij op een Linux-PC (Debian/Ubuntu), met snelkoppeling in het menu |
| `docs/` | Procedure en testplan, ook samen met deze README als PDF (`AX25Chat-handleiding.pdf`); handleidingen voor de PC (`AX25Chat-Linux.pdf`, `AX25Chat-Windows.pdf`) |
| `tests/` | Tests zonder hardware (nagebootste USB-sets) |

## Licentie en openheid

AX25Chat is open en blijft open. Wat geldt voor welk deel:

| Deel | Licentie |
|---|---|
| De AX25Chat-code (installatie, webserver, scripts) | [EUPL-1.2](LICENSE), de open-sourcelicentie van de Europese Unie, ook officieel in het Nederlands |
| `docs/` (procedure, testplan) | [CC BY-SA 4.0](docs/LICENSE) |

Iedereen mag AX25Chat gebruiken, aanpassen en doorgeven. Wie een aangepaste versie verspreidt, geeft de
broncode daarvan ook vrij, onder dezelfde licentie.

### Waar AX25Chat op voortbouwt

- [Noodnet](https://github.com/ieddev/noodnet) (EUPL-1.2): de hotspot, Direwolf, CAT en Zoek mijn set komen
  daaruit.
- [Direwolf](https://github.com/wb2osz/direwolf) (GPL-2.0) en [Hamlib](https://hamlib.github.io) (LGPL/GPL).
  Die worden bij de installatie uit de gewone pakketbronnen gehaald.

### Hoe AX25Chat gemaakt is

Gert de Haan, PD3PAM, heeft AX25Chat ontworpen, de keuzes gemaakt en test alles in de praktijk op echte
sets en Raspberry Pi's. Een groot deel van de code en documentatie is in samenwerking met een
AI-assistent (Claude, van Anthropic) geschreven. Elke wijziging wordt door hem beoordeeld en getest.
