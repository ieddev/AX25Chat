# Setprofielen-server (WordPress-plugin)

Een gedeelde lijst met **werkende instellingen per transceiver** voor *Zoek mijn set*: Hamlib-model, CAT-snelheid,
handshake, PTT-methode en -poort, mode, modem en geluidskaart. Zo hoeft een nieuwe set geen nieuwe release van
AX25Chat meer te kosten: het wordt een regel in de database. Later kan Noodnet dezelfde lijst gebruiken.

Dit is **stap 1** van het ontwerp: alleen de server. AX25Chat haalt de lijst nog niet op; dat is stap 2.

## Installeren

1. Download `ax25chat-setprofielen.zip` (of maak hem: zip de map `server/ax25chat-setprofielen/`, met de map zelf
   in de zip).
2. WordPress → **Plugins → Nieuwe plugin → Plugin uploaden** → kies de zip → **Nu installeren** → **Activeren**.
3. Links in het menu staat nu **Setprofielen**. De sets die AX25Chat al kent staan er meteen in, met de geteste
   profielen (IC-9700, IC-7300, FT-991A) en een nog niet getest profiel voor de FTX-1.
4. Controleer of de API werkt: open `https://ied.nl/wp-json/setprofielen/v1/alle` in de browser. Je ziet dan JSON.
   Krijg je een foutmelding, kijk dan of een beveiligingsplugin de REST-API voor bezoekers dichtzet en laat
   `setprofielen/v1` toe.

Nodig: WordPress 6.4 of nieuwer, PHP 8.1 of nieuwer, MySQL of MariaDB.

### Eigen database (mag, hoeft niet)

Standaard staan de tabellen in de database van WordPress (`wp_setprofielen_sets` enzovoort). Dan zitten ze in de
gewone back-up van de site. Wil je ze liever in een eigen database (bijvoorbeeld de vrije MySQL-database in Plesk):

1. Maak in Plesk de database en een gebruiker aan.
2. Zet in `wp-config.php`, boven de regel `/* That's all, stop editing! */`:

   ```php
   define('SETPROFIELEN_DB_NAAM', 'naam_van_de_database');
   define('SETPROFIELEN_DB_GEBRUIKER', 'gebruiker');
   define('SETPROFIELEN_DB_WACHTWOORD', 'wachtwoord');
   // define('SETPROFIELEN_DB_HOST', 'localhost');   // alleen als de database op een andere host staat
   ```

3. Zet de plugin uit en weer aan (Plugins → Deactiveren → Activeren). De tabellen worden dan in die database
   gemaakt en gevuld. Op **Setprofielen → Instellingen** staat welke database hij gebruikt.

Doe dit vóórdat er meldingen binnenkomen: wat al in de andere database staat, verhuist niet vanzelf mee (gebruik
dan Exporteren en Importeren).

## Beheer

**Setprofielen → Profielen.** Alle profielen, nieuwe eerst. Het rode bolletje in het menu telt de nieuwe.

| Status | Betekenis | Krijgt AX25Chat hem? |
|---|---|---|
| nieuw | Binnengekomen via een melding, nog niet bevestigd | Nee (alleen als AX25Chat er speciaal om vraagt) |
| bevestigd | Vanzelf: genoeg verschillende stations meldden dat het werkt (standaard 2) | Ja |
| goedgekeurd | Door jou goedgekeurd (of zelf ingevoerd) | Ja, en gaat voor |
| afgekeurd | Door jou afgekeurd | Nee |

- **Goedkeuren / Afkeuren / Bewerken / Verwijderen** staan achter elk profiel.
- Een rode regel met *vaak mislukt*: minstens 3 meldingen *werkte niet* en meer mislukt dan werkt. Kijk of het
  profiel nog klopt.
- **Platform**: `alle`, `linux` (geldt ook voor de Pi), `pi` of `windows`. Bijvoorbeeld de IC-9700: op elk platform
  PTT via CAT, en op Windows daarnaast PTT via RTS op poort B.
- **Hamlib vanaf**: voor sets die pas in een nieuwe Hamlib zitten (FTX-1: 4.7). Een AX25Chat met een oudere Hamlib
  krijgt dat profiel niet.

**Setprofielen → Sets.** Merk, model, Hamlib-nummer, Yaesu-ID (antwoord op `ID;`), banden, USB-kenmerken en
**tips** (menu-instellingen op de set; AX25Chat laat die straks zien bij het voorstel van Zoek mijn set).

- USB-kenmerken: één per regel, `VID:PID` en eventueel een stukje van de naam. `10c4:ea60 IC-9700` past alleen als
  *IC-9700* in de USB-naam staat (alle Icoms hebben dezelfde chip). `10c4:ea70` zonder naam past op elke Yaesu met
  een CP2105; het Yaesu-ID maakt het daarna precies.
- Komt er een melding met een Hamlib-model dat nog niet in de lijst staat, dan maakt de plugin een set
  *Hamlib-model 1234* zonder merk. Geef hem een merk en naam; tot dan staat hij niet in de keuzelijst.

**Setprofielen → Meldingen.** De laatste 200 meldingen: welk profiel, werkt of mislukt, programma en versie,
platform, Hamlib-versie en de USB-chip van de CAT-poort. Geen roepnaam en geen IP-adres. *Station* is een
versleuteld nummer, zodat je ziet of twee meldingen van hetzelfde station komen.

**Setprofielen → Importeren / exporteren.**

- *JSON downloaden*: alles behalve afgekeurde profielen. Goed als reservekopie, en later als momentopname die met
  een release van AX25Chat meegaat (zodat de Pi zonder internet ook de lijst heeft).
- *Importeren*: plak JSON in hetzelfde formaat. Handig als een gebruiker een zoeklog mailt: Claude maakt er een
  profiel van en jij plakt het hier. Een profiel zonder status wordt *goedgekeurd*; een profiel dat al bestaat
  wordt overgeslagen. Voorbeeld:

  ```json
  {"sets": [{"merk": "Yaesu", "model": "FTDX3000", "hamlib_model": 1037,
    "profielen": [{"platform": "windows", "cat_model": 1037, "cat_baud": 38400, "ptt_methode": "CAT",
                   "cat_mode": "PKTUSB", "modem": "300", "notitie": "uit zoeklog december"}]}]}
  ```

**Setprofielen → Instellingen.** Na hoeveel verschillende stations een profiel *bevestigd* wordt (standaard 2) en
hoeveel meldingen één IP-adres per dag mag sturen (standaard 20). Daar staan ook de adressen van de API.

## API

Onder `https://ied.nl/wp-json/setprofielen/v1/` (zonder mooie permalinks: `https://ied.nl/?rest_route=/setprofielen/v1/`).

| Adres | Wat |
|---|---|
| `GET /alle` | Alle sets met USB-kenmerken en (bevestigde en goedgekeurde) profielen, met `versie`. Stuurt een `ETag`; met `If-None-Match` komt er `304` als er niets veranderd is. |
| `GET /profielen?usb=…&platform=…&hamlib=…&yaesu_id=…&model=…` | Profielen voor de USB-apparaten van de vrager, beste eerst. `usb` is `VID:PID naam`, meerdere met `\|` of als `usb[]=`. `ook_nieuw=1` geeft ook nieuwe profielen. Sets zonder passend profiel staan in `sets_zonder_profiel` (met hun tips). |
| `GET /sets` | Alle sets met een merk (voor een keuzelijst). |
| `POST /melding` | Na een test in AX25Chat: dit profiel werkte (`werkt`) of niet (`mislukt`). Zie het voorbeeld in `includes/api.php`. |

Volgorde van profielen: goedgekeurd, dan bevestigd, dan nieuw; daarbinnen eerst precies het eigen platform, dan
meer *werkt* en minder *mislukt*.

## Privacy en spam

- Opgeslagen per melding: profiel, werkt/mislukt, programma en versie, platform, Hamlib-versie, USB-chip van de
  CAT-poort, Yaesu-ID, datum, en een **versleuteld** installatienummer (een willekeurig nummer dat AX25Chat zelf
  maakt). Geen roepnaam, naam, e-mail, computernaam, COM-poort of IP-adres.
- Het IP-adres wordt alleen gebruikt voor de daglimiet, als hash met een zout dat elke dag anders is. Die tabel
  wordt elke dag geleegd.
- Eén stem per station per profiel; een nieuwe melding van hetzelfde station vervangt de vorige.
- Elk veld wordt gecontroleerd (vaste lijsten voor snelheid, PTT, mode, modem, platform). Gebruikers kunnen geen
  vrije tekst in profielen zetten; tips en notities schrijf alleen jij.
- Een nieuw profiel gaat pas naar AX25Chat als genoeg verschillende stations het bevestigen, of als jij het
  goedkeurt. Een fout profiel kost een gebruiker hooguit één mislukte proef van een paar seconden.

## Testen

`server/test_setprofielen.py` test de API tegen een **test**-WordPress met de plugin (vers geactiveerd). Niet tegen
de echte site draaien: de test stuurt nepmeldingen.

```bash
python3 server/test_setprofielen.py "http://127.0.0.1:8099/?rest_route=/setprofielen/v1"
```
