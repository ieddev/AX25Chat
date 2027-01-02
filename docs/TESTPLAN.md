# AX25Chat - testplan

Volg de scenario's per set. Vink af wat werkt en noteer wat anders gaat dan verwacht (wat je zag,
met welke set, hoe laat). A tot en met E gaan over de Pi en de set (stap 1), F over het chatten (stap 2).

Handig tijdens het testen: tabblad **Status** (log van Direwolf onderaan) open op een tweede apparaat,
en een tweede ontvanger op dezelfde frequentie.

## A. Installatie en hotspot

| # | Scenario | Hoe | Verwacht | OK |
|---|---|---|---|---|
| A1 | Installatie | `installeer.sh` op een verse Pi | Vragen naar roepnaam en wachtwoorden; eindigt met "Klaar" | ☐ |
| A2 | Hotspot | Herstart; zoek wifi op de telefoon | **AX25Chat-&lt;roepnaam&gt;** zichtbaar, verbinden lukt | ☐ |
| A3 | Webpagina | Open http://10.42.0.1 | Tabblad Chat zonder inloggen | ☐ |
| A4 | Inloggen | Tabblad Radio | Vraagt gebruiker `beheer` en wachtwoord | ☐ |
| A5 | Laptop | Laptop met de hotspot verbinden, http://10.42.0.1 | Zelfde pagina's | ☐ |
| A6 | Bijwerken | `hotspot.sh thuiswifi`, dan `ax25chat-bijwerken` | Bijgewerkt; instellingen en profielen bewaard | ☐ |
| A7 | Hotspot uit | Status → Hotspot tijdelijk uitschakelen → Hotspot uit, thuis-wifi aan | Pi op de thuis-wifi; Status toont *Thuis-wifi actief* en het adres | ☐ |
| A8 | Bijwerken via de knop | Na A7: Controleren op nieuwe versie, Nu bijwerken | Voortgang loopt, eindigt met *Klaar*; hotspot na 1 minuut terug | ☐ |
| A9 | Thuis-wifi mislukt | Thuis-wifi-router uit, dan A7 | Hotspot binnen 2 minuten terug | ☐ |
| A10 | Terug zonder bijwerken | Na A7: Hotspot nu weer aanzetten | Hotspot binnen een halve minuut terug | ☐ |
| A11 | Herstart op thuis-wifi | Na A7: Pi herstarten (stroom eraf en erop) | Hotspot is na het opstarten weer aan | ☐ |

## B. Zoek mijn set

| # | Set | Hoe | Verwacht | OK |
|---|---|---|---|---|
| B1 | IC-9700 | *USB SEND* = OFF, Zoek mijn set | "Icom IC-9700", CAT gevonden, geluidskaart CODEC | ☐ |
| B2 | IC-7300 | Zoek mijn set | "Icom IC-7300", CAT gevonden, modem 300 baud | ☐ |
| B3 | FT-818 + SCU-17 | Zoek mijn set | Yaesu FT-818, CAT op poort A (niet poort B) | ☐ |
| B4 | GM-340 + DigiRig | Zoek mijn set | "DigiRig", PTT via RTS, geen CAT geprobeerd | ☐ |
| B5 | UV-5R + DigiRig | Zoek mijn set | Idem B4 | ☐ |
| B6 | Twee sets tegelijk | IC-9700 en DigiRig samen aan de Pi | Twee voorstellen, elk met de eigen geluidskaart | ☐ |
| B7 | Set uit | Zoek met de Icom uitgeschakeld | Voorstel met RTS en de uitleg dat CAT niet antwoordde | ☐ |
| B8 | Zoeklog | Na B7: Set → Zoek mijn set → *Zoeklog* | Staat open; USB-apparaten, elke CAT-poging met het antwoord van Hamlib | ☐ |
| B9 | Zoeklog: alleen versturen (win-v0.79) | Zoek mijn set, zoeklog openklappen | Alleen het log, het vakje, e-mailadres en **Versturen naar de maker**; geen Kopiëren/Opslaan/Zelf mailen | ☐ |
| B9b | Zoeklog versturen (win-v0.78) | Zoek mijn set, onder het zoeklog set invullen, **Versturen naar de maker** | Terug bij Zoek mijn set met groen *Dank je …*; mail met kort onderwerp, tekst met *Zoek mijn set …* en je set, bijlage met zoeklog en logboeken | ☐ |
| B10 | FT-991 / FT-991A | Zoek mijn set (CAT RATE 4800, CAT RTS ON) | "Yaesu FT-991 / FT-991A", CAT op de Enhanced COM Port, niet op de Standard COM Port | ☐ |
| B11 | FT-991A op Windows (win-v0.15) | Zoek mijn set; JTDX/WSJT-X dicht | Zoeklog: COM-poorten met USB-pad (of *hub onbekend*), CAT-pogingen op de Enhanced COM Port, voorstel met de USB Audio CODEC | ☐ |
| B12 | FT-991A met HRD open (win-v0.25) | HRD verbonden met de set; Zoek mijn set | Melding *COM.. is bezet door Ham Radio Deluxe (HRD)*; zoeklog *overgeslagen: poort bezet*; voorstel PTT via RTS. HRD sluiten, opnieuw zoeken: CAT gevonden | ☐ |
| B13 | FT-991A, APRS-baken (win-v0.25) | CAT gevonden; baken op 2 m | Set springt naar 144,800 en terug | ☐ |
| B14 | HRD openen terwijl AX25Chat loopt | tabblad Set | *Geen verbinding met de set via CAT: COM.. is bezet door ...* (als HRD de poort kreeg) | ☐ |
| B15 | FTDX3000 (win-v0.25) | Menu 037 CAT SELECT USB; Zoek mijn set | "Yaesu FTDX3000" (zoeklog: *ID0462*), modem 300, geen 2 m | ☐ |
| B16 | Handshake | FT-991A menu 033 CAT RTS DISABLE; Zoek mijn set | Gevonden; eventueel *alleen zonder handshake*; Handmatig → Handshake toont de keuze | ☐ |
| B17 | FT-991A terug na baken (win-v0.26) | Station 144,925, baken 2 m, Nu zenden | Set naar 144,800, zendt, binnen ~10 s terug op 144,925 (Laatste acties) | ☐ |
| B18 | FTX-1 op Windows (win-v0.29) | USB-C zijkant, driver van Yaesu, CAT-1 RATE 38400, RPTT SELECT OFF; Zoek mijn set | "Yaesu FTX-1" (zoeklog: *ID0840*), CAT op de Enhanced COM Port, geluid van de set, mode DATA-FM op 2 m | ☐ |
| B19 | FTX-1 op de Pi / Linux | Idem, met Hamlib uit de pakketbron (`rigctl --version` 4.5/4.6) | "Yaesu FTX-1"; zoeklog *kent die nog niet; rigctld gebruikt het Yaesu FT-991 / FT-991A-model*; frequentie en zenden werken | ☐ |
| B20 | FTX-1 zenden en baken | Chat + APRS-baken op 2 m | Set zendt via CAT, springt naar 144,800 en terug; eigen APRS-baken van de set uit | ☐ |
| B21 | Setprofielen ophalen (win-v0.32) | Met internet: Set → Zoek mijn set → Setprofielen → Lijst nu bijwerken | *Setprofielen opgehaald: versie N, 21 sets*; regel *Lijst: opgehaald van ied.nl …*. Nog eens: *Setprofielen zijn bij* | ☐ |
| B22 | Setprofiel eerst | IC-9700 of FT-991A (Windows); Zoek mijn set; zoeklog openen | Bij de poort *setprofielen eerst: …*; eerste CAT-poging *(uit setprofiel)*; voorstel met *Instellingen uit een setprofiel* en het blok *Instellingen op de set* | ☐ |
| B23 | Zonder internet | Pi op eigen hotspot; Zoek mijn set | Binnen ~4 s verder; zoeklog *Setprofielen ophalen lukte niet … bewaarde lijst*; zoeken werkt als altijd | ☐ |
| B24 | Setprofielen uit | Vinkje *Setprofielen gebruiken* uit, Opslaan; Zoek mijn set | Geen *(uit setprofiel)* in het zoeklog; regel *Setprofielen: uit* | ☐ |
| B25 | Vragen staat uit | Vinkje *Vragen of ik werkende instellingen wil delen* uit, Opslaan; testuitzending met een CAT-set | Geen blok *Werkt je set?* op Set, geen strook op Chat; onder de uitslag alleen de uitleg *Je hebt dat vragen uitgezet*; niets verstuurd | ☐ |
| B26 | Delen na testuitzending | Vinkje *Vragen of ik …* aan, Opslaan; testuitzending; *Wat er verstuurd wordt* openen; *Ja, het werkt: delen* | In het voorbeeld geen roepnaam of serienummer; groene melding *Dank je…*; in wp-admin Setprofielen een melding (of nieuw profiel + mailtje); daarna *Al gedeeld op …* | ☐ |
| B27 | Tabblad Set en stappen (win-v0.37) | Tabblad Set openen; Radio openen; `/radio#zoek` in de adresbalk | Set toont *Set instellen in 5 stappen*; Radio heeft geen Zoek mijn set meer en opent sneller; `/radio#zoek` springt naar Set → Zoek mijn set | ☐ |
| B28 | Door de stappen | Zoek mijn set → Gebruiken en bewaren → Luistertest → Opslaan + testuitzending | Voorstellen in het blok Zoek mijn set; na Gebruiken springt de pagina naar Luistertest met melding *Stap 3*; luistertest goed → Testuitzending met *Stap 4*; na de testuitzending blok **5 Werkte het?** in beeld | ☐ |
| B29 | Geen proeven op een ESP32/webcam (win-v0.38) | DigiRig + webcam + ESP32-bordje (LoRa) aangesloten; Zoek mijn set | Klaar binnen enkele seconden; zoeklog bij het ESP32-bordje *CAT proberen: nee (geen radio: Espressif …)*; alleen het voorstel DigiRig, geen webcam-voorstel | ☐ |
| B30 | Welke set hangt eraan? (win-v0.39, plugin v0.4.0) | Alleen DigiRig + UV-5R aangesloten; Zoek mijn set | Voorstel DigiRig met keuzelijst *Welke set hangt eraan?*; bovenaan *Met werkende instellingen: Baofeng UV-5R*; *Sets met een DigiRig die bij anderen werken* met TXDELAY en tips | ☐ |
| B31 | Set kiezen | Baofeng UV-5R kiezen, Gebruiken en bewaren; Handmatig instellen openen | TXDELAY 350 ms en modem 1200 uit het profiel | ☐ |
| B32 | Delen zonder CAT | Delen aan; testuitzending; bij Werkte het? staat UV-5R al gekozen; *Ja, het werkt: delen* | *Wat er verstuurd wordt* toont `cat_model` 0, `aansluiting` digirig, `set_naam`; in wp-admin telt het UV-5R-profiel 1 op. Zonder set gekozen: melding *Kies eerst welke set …* | ☐ |
| B33 | Nieuwe set intypen | Kies *weet ik niet*, typ *Wouxun KG-UV9D*; delen | In wp-admin een nieuwe set zonder merk met profiel *nieuw* (mailtje); pas na een merk in de keuzelijst | ☐ |
| B34 | Vragen zonder testuitzending (win-v0.40) | Vers geïnstalleerd (of nooit iets met het vinkje gedaan); Zoek mijn set, Gebruiken; tabblad Set | Bovenaan Set het blok *Werkt je set? Help anderen: deel het*, met een leeg veld voor je roepnaam; niets verstuurd zonder klik | ☐ |
| B35 | Strook op Chat | Set 10 minuten in gebruik, nog niet gedeeld; Chat openen (ook op de telefoon via de Pi) | Oranje strook *Werkt je set goed?* met link naar Set; *Later* verbergt hem; na delen geen strook meer | ☐ |
| B36 | Na delen weg, ook na herstart (win-v0.41) | Deel via *Werkt je set?*; AX25Chat afsluiten en opnieuw starten; Set en Chat openen | Geen blok *Werkt je set?* en geen strook meer (ook niet als je eerder met win-v0.40 deelde) | ☐ |
| B37 | FT-818 in PKT (win-v0.44) | FT-818 + SCU-17; Zoek mijn set, Gebruiken; Station op 144,900 (mode Automatisch of FM-D / PKT) | Set gaat naar **PKT**, niet naar FM; geen melding *FM gekozen*; zet je hem zelf op FM, dan staat hij binnen een minuut weer op PKT | ☐ |
| B38 | IC-705 (win-v0.46) | IC-705 met één USB-kabel (Windows: Icom USB-driver geïnstalleerd); Zoek mijn set | Eén voorstel *Icom IC-705*: CAT op poort A (*Serial Port A*), geluidskaart *USB Audio CODEC*; in het zoeklog geen proeven op poort B; geen voorstel voor *DisplayLink Audio* of een webcam | ☐ |
| B39 | Set controleren bij Zoek mijn set (win-v0.51) | FT-991A, Station op 2 m; menu 075 FM OUT LEVEL op 45; Zoek mijn set | In het voorstel oranje *Menu van de set: 1 menu-instelling … staat anders dan aangeraden*, regel *FM OUT LEVEL 45 (aangeraden: 55 tot 70)*; 077 FM PKT PORT SELECT *USB* met ✓ (de set antwoordt 1); zoeklog blok *Set controleren* met het getal tussen [ ] | ☐ |
| B40 | Knop Set controleren | Menu 075 op 60 zetten; Set → *Set controleren* | Groen *De menu-instellingen … staan goed voor packet*; in *Laatste acties* *Set gecontroleerd: …*; de set is niet veranderd (zelfde frequentie en mode) | ☐ |
| B41 | IC-9700 | IC-9700 (Pi of Linux, PTT via CAT); USB SEND op USB(B) RTS; *Set controleren* | Oranje regel *USB SEND USB(B) RTS (aangeraden: OFF)*; DATA MOD *USB* ✓; USB MOD Level in % | ☐ |
| B42 | IC-9700 Windows met RTS | Windows, PTT via CAT of via RTS op poort B, USB SEND op USB(B) RTS; *Set controleren* | USB SEND *USB(B) RTS* met ✓ (op Windows goed, ook bij PTT via CAT; op Pi/Linux bij PTT via CAT oranje) | ☐ |
| B43 | IC-7300 | IC-7300 op HF; *Set controleren* | DATA MOD, USB SEND, USB MOD Level, CI-V USB Port uitgelezen | ☐ |
| B44 | Set zonder controles | UV-5R + DigiRig, of FT-818; tabblad Set | Geen knop *Set controleren*; Zoek mijn set zonder blok *Menu van de set* | ☐ |
| B45 | Losse USB-seriële poort | IC-9700 plus een ESP32 (of ander USB-serieel bordje zonder geluidskaart); Zoek mijn set | 9700 binnen enkele seconden gevonden; zoeklog: ESP32-poort *overgeslagen: losse seriële poort*. Zonder set aan: de losse poort wordt wel geprobeerd | ☐ |
| B46 | Strook op Chat | FT-991A/IC-9700/IC-7300 met PTT via CAT; één menu-instelling expres verkeerd (bijv. FT-991A 075 op 30); AX25Chat starten, ± 1 min wachten op Chat | Oranje strook *1 menu-instelling van je set staat niet goed (…) · Bekijk*; Bekijk opent Set met de uitslag; *Verbergen* houdt hem weg na verversen; na terugzetten verdwijnt de strook binnen een minuut (of meteen met *Set controleren*); na herstart met een verkeerde preset komt de strook binnen ± 1 min; alles goed en dan een andere preset: strook binnen een kwartier | ☐ |
| B47 | HRI-200 (WIRES-X) aan USB (win-v0.80) | FT-991A of FTDX3000 op Windows, met een HRI-200 aangesloten; Zoek mijn set | Set binnen een halve minuut gevonden; zoeklog bij de HRI-200: *CAT proberen: nee (geen radio: Yaesu HRI-200 (WIRES-X))*; geen voorstel voor de HRI-200, en de set daaraan merkt er niets van | ☐ |
| B48 | SCU-17 zonder set ernaast (win-v0.81) | FT-991A en een SCU-17 zonder set aan USB; Zoek mijn set. Herhalen met de COM-poorten andersom | FT-991A gevonden binnen ongeveer een minuut; zoeklog: de twee poorten om de beurt geprobeerd | ☐ |
| B49 | Zoekcode van RigReady (Linux-PC) | Linux-PC met de FTM-200D aan de DigiRig; Zoek mijn set, daarna 2 Gebruiken en een luistertest | Voorstel DigiRig zoals voorheen; luistertest en zenden werken; zoeklog: *Zoekcode: RigReady 0.28* | ✅ 28-12 (Gert) |
| B50 | Icom met de nieuwe zoekcode (Linux-PC) | IC-9700, IC-7300 of IC-705 aan de Linux-PC; Zoek mijn set terwijl AX25Chat al met die set draait | Set gevonden met naam en 115200 baud (of je eigen snelheid), geen melding *poort bezet* door AX25Chat zelf; frequentie wisselen en zenden werken | ✅ 28-12 (Gert, IC-7300): gevonden op 19200 baud, ook terwijl AX25Chat ermee draaide |
| B51 | FT-818 met SCU-17: welke set (Linux-PC) | FT-818 aan de SCU-17; Zoek mijn set; voorstel *Yaesu FT-817, 818, 857 of 897*; 2 Gebruiken zonder keuze; daarna bij *Welke set is het?* FT-818 kiezen, 2 Gebruiken | Gevonden; zonder keuze vraagt de pagina om een set; de gekozen naam staat bij Mijn sets; mode PKT blijft staan en zenden werkt | ✅ 28-12 (Gert): gevonden in 6 s op 38400 baud |
| B52 | Terug naar het oude zoeken (Linux-PC) | AX25Chat sluiten, `AX25CHAT_ZOEKCODE=oud ax25chat`, Zoek mijn set | Zelfde set gevonden; zoeklog: *Zoekcode: AX25Chat* | ☐ |
| B53 | Icom op Windows met de zoekcode van RigReady (win-v0.82) | IC-7300 of IC-9700 op Windows; Zoek mijn set, 2 Gebruiken, luistertest, frequentie wisselen, zenden; daarna nog eens zoeken terwijl AX25Chat met de set draait | Set gevonden met naam en COM-poort, geluidskaart klopt; geen *poort bezet* door AX25Chat zelf; zoeklog: *Zoekcode: RigReady 0.30* | deels 28-12 (Gert, IC-9700): gevonden op COM5, luistertest en zenden goed; frequentie wisselen en IC-7300 nog doen |
| B54 | FT-818 met SCU-17 op Windows (win-v0.82) | Als B51, op Windows | Als B51 | ✅ 28-12 (Gert): gevonden op COM8, 38400 baud, luistertest en zenden goed |
| B55 | DigiRig op Windows (win-v0.82) | DigiRig met FTM-200D of UV-5R; Zoek mijn set, luistertest, zenden | Voorstel DigiRig met de goede COM-poort en geluidskaart; zenden werkt | ✅ 30-12 (Gert, win 0.86): DigiRig werkt; Voice Clarity stond weer aan, daarna moest het niveau lager |
| B56 | Poort bezet op Windows (win-v0.82) | WSJT-X met de Icom open laten; in AX25Chat Zoek mijn set | Melding dat de COM-poort bezet is, met WSJT-X erbij; na sluiten van WSJT-X wordt de set gevonden | ☐ |
| B57 | Zien dat het zoeken bezig is (win-v0.82) | IC-9700 en FT-818 met SCU-17 samen aan één pc; Zoek mijn set | Onder de knop een draaiend rondje met seconden, wat hij probeert en *Al gevonden: Icom IC-9700*; beide sets binnen ongeveer 35 seconden gevonden (met test.232 55 seconden) | ✅ 28-12 (Gert): 29 s met beide sets, rondje werkt |
| B58 | Wisselen tussen twee sets (win-v0.82) | IC-9700 in gebruik, FT-818 kiezen na Zoek mijn set, meteen daarna de luistertest | Rondje bij de knop, andere knoppen uit tot de set klaar is; uitslag *Gemeten met Yaesu FT-818* | ✅ 28-12 (Gert): uitslag noemt de FT-818 |
| B59 | Kabels omsteken (win-v0.82) | IC-9700 en FT-818 aan één Windows-pc, beide al eens gekozen; AX25Chat sluiten, USB-kabels omwisselen, AX25Chat starten, luistertest zonder te zoeken; daarna de andere set kiezen bij Mijn sets | Uitslag noemt de nieuwe naam van de goede kaart; oranje blok met de oude en de nieuwe naam en de tip over Audioverbeteringen; bij beide sets komt het geluid van die set binnen | ✅ 28-12 (Gert): 9700 van *2-* naar zonder nummer, FT-818 van *5-* naar *4-*; beide luistertests goed zonder te zoeken |
| B60 | AIOC herkennen (win-v0.83) | Quansheng UV-K5 of UV-5R aan een AIOC (Windows of Linux); Zoek mijn set, met een andere ontvanger erbij | Voorstel *AIOC* met de goede poort en geluidskaart, binnen enkele seconden; de portofoon zendt niet tijdens het zoeken | ☐ |
| B61 | Ontvangen en zenden met de AIOC (win-v0.83) | Na B60: 2 Gebruiken, luistertest, testuitzending | Geluid komt binnen; de portofoon zendt en stopt vanzelf; packet is op een tweede ontvanger te lezen | ☐ |
| B62 | Voice Clarity uitgeschakeld (Windows 11) | In Apparaatbeheer Voice Clarity uitschakelen, pc opnieuw starten; Audioverbeteringen van de set bekijken; daarna de kabel in een andere USB-poort en weer kijken; luistertest | Audioverbeteringen blijft uit, of de keuze Voice Clarity is weg; het niveau is voor en na het omsteken ongeveer gelijk | ❌ 29-12 (Gert, IC-9700): na herstart in een nieuwe USB-poort stond de microfoon weer op Voice Clarity; luistertest aan 57/63/65, uit 74/71/77, weer aan 61/63/58; met Apparaatbeheer weer ingeschakeld: aan 53/59/56, uit 75/78/72. Uitschakelen in Apparaatbeheer is niet genoeg; uitleg aangepast |
| B63 | Zoekcode van RigReady op de Pi | Set met CAT (IC-9700, IC-7300 of FT-818 met SCU-17) aan de Pi; Zoek mijn set, 2 Gebruiken, luistertest, testuitzending | Rondje met seconden tijdens het zoeken; set gevonden met de goede geluidskaart; ontvangen en zenden werken; zoeklog: *op Raspberry Pi* en *Zoekcode: RigReady* | ✅ 29-12 (Gert, IC-9700): gevonden, luistertest 57, zenden goed |
| B64 | DigiRig op de Pi | FTM-200D of UV-5R met DigiRig aan de Pi; Zoek mijn set, luistertest, testuitzending | Voorstel DigiRig zoals voorheen; ontvangen en zenden werken | ✅ 29-12 (Gert, FTM-200D): DigiRig gevonden, luistertest goed (piek 50,7%), testuitzending gedaan |
| B65 | Nog eens zoeken op de Pi | Met een CAT-set in gebruik nog een keer Zoek mijn set; daarna frequentie wisselen | Geen melding *poort bezet*; daarna werkt de CAT weer en wisselt de frequentie | ✅ 29-12 (Gert, IC-9700): wisselen van 144,925 naar 144,950 werkt, APRS-baken op 144,800 en tekstbaken op 144,950 ook; nog eens zoeken vindt de set weer (duurt iets langer, want rigctld moet eerst stoppen) |
| B66 | Delen zonder internet | Pi op zijn eigen hotspot; op Set het delen beantwoorden met Ja; op Status de hotspot tijdelijk uitschakelen (thuis-wifi) en 5 minuten wachten | Eerst *Delen wacht op internet*, zonder foutmelding; daarna is dat blok weg en staat de melding op ied.nl | ✅ 29-12 (Gert, FTM-200D): bewaard op de hotspot en daarna vanzelf verstuurd |
| B67 | Delen met je roepnaam (win-v0.84) | Testuitzending; bij *Werkte het?* je roepnaam invullen, *Ja, het werkt: delen*. Daarna nog eens met een leeg veld | Groene melding dat je roepnaam op de deelnemerslijst komt zodra hij is nagekeken; in wp-admin geel bij *Deelnemers*, met mail. Met een leeg veld komt er niets bij | ☐ |
| B68 | Roepnaam zonder internet | Als B66, met je roepnaam ingevuld | *Je antwoord werkt is bewaard, met je roepnaam …*; na het verbinden met internet staat hij bij *Deelnemers* | ☐ |
| B69 | Uitkomst van later versturen (win-v0.85) | Als B66 | Na het versturen staat op Set een groene regel *is verstuurd* met de set en de tijd; na *Gezien* is die weg | ☐ |
| B70 | Quansheng in de lijst (win-v0.86) | AIOC aangesloten; Zoek mijn set | Voorstel *AIOC*; bij *Welke set hangt eraan?* staan Quansheng UV-K5 en UV-K1 | ☐ |
| B71 | Bijwerken na een certificaatfout (win-v0.86) | Windows-pc waar *certificate has expired* kwam; Status, Controleren op nieuwe versie | De controle lukt. Zo niet, dan staat er uitleg met het adres van de releasepagina | ☐ |
| B72 | PTT en PTT met toon (win-v0.86) | Set → Handmatig instellen → PTT testen, met een set met CAT en een zonder (DigiRig of AIOC), op Windows en Linux; andere ontvanger erbij | PTT: 2 s draaggolf zonder geluid; met toon: 5 s packettonen; de set stopt steeds vanzelf, en daarna werkt chatten weer | ☐ (goed 30-12: FTM-200D, IC-9700 op Windows en DigiRig op Windows; Pi en AIOC nog open) |
| B73 | PTT testen vinden (win-v0.87) | Set → bij stap 4 op *Test dan de PTT*; daarna het menu Set → *PTT testen*; doe dan een PTT-test | Handmatig instellen klapt vanzelf open en de pagina springt naar *PTT testen*; na de test sta je weer bij dat blok en zie je de uitslag | De link bij stap 4 werkt (30-12, Gert, win 0.90); het menu ging pas bij de tweede klik goed, zie B78 ☐ |
| B74 | Korte luistertest (win-v0.88) | Windows, set met DigiRig of USB-geluidskaart: luistertest met Audioverbeteringen op *Voice Clarity*, op *Standaardeffecten* en op *Uit*; daarna met *Uit* het invoervolume veel te hoog | Aan of standaard met een verkeerd niveau: alleen de vraag om die uit te zetten; uit: het niveau met stappen, en het invoervolume klopt met Windows. *Geluid in Windows openen* opent het goede scherm | ✅ 30-12 (Gert, win 0.88, DigiRig op 25H2): met Voice Clarity aan de goede melding, met uit *Goed: 123* |
| B75 | Vinkje blijft staan (win-v0.88) | PTT testen: vinkje zetten, PTT (2 s), daarna meteen PTT met toon (5 s) | De tweede knop werkt zonder het vinkje opnieuw te zetten; na het openen van een andere pagina is het vinkje weer uit | ☐ |
| B76 | Meteen het goede geluidsscherm (win-v0.89) | Windows: bij de luistertest op *Geluid in Windows openen* | Het scherm van de microfoon van de set gaat open, met *Audioverbeteringen* en het volume; niet eerst het algemene scherm Geluid | ☐ |
| B77 | Geen valse melding (win-v0.90) | Windows 11 23H2 met IC-7300 (geen keuze *Audioverbeteringen* bij de microfoon): luistertest; daarna op 25H2 met Voice Clarity aan | 23H2: geen vraag om Audioverbeteringen uit te zetten; 25H2: die vraag komt wel | ☐ |
| B78 | Menu springt meteen goed (win-v0.91) | Tabblad Chat of Status open: menu Set → *Handmatig instellen*; ga terug en doe het met *PTT testen*, *Luistertest* en *Testuitzending*. Eén keer klikken en niets aanraken tot de lijst met geluidskaarten er staat | De pagina staat bij de eerste klik goed en blijft daar staan, ook als erboven nog iets geladen wordt; scrol je zelf, dan blijft de pagina van jou | ☐ |

## C. Frequentie en CAT

| # | Scenario | Hoe | Verwacht | OK |
|---|---|---|---|---|
| C1 | Frequentie zetten | Station: 144,875 MHz, opslaan (IC-9700) | Set springt naar 144,875 in datamode | ☐ |
| C2 | Bewaker | Draai aan de VFO van de IC-9700 | Binnen een minuut terug op de ingestelde frequentie | ☐ |
| C3 | IC-7300 op 2 m | Frequentie 144,900 met de IC-7300 | Melding dat de IC-7300 dat niet kan | ☐ |
| C1b | Mode | IC-9700 met de hand op USB-D zetten (Mode: Automatisch, 144,925) | Binnen een minuut terug op FM-D; tabblad Radio toont FM-D ✓ | ☐ |
| C1c | Mode zelf kiezen | Station: Mode USB-D, opslaan | Set gaat naar USB-D en blijft daar | ☐ |
| C5 | Mijn frequenties | Radio → Mijn frequenties: 144,775 USB-D toevoegen, bij Station kiezen, opslaan (IC-9700) | Set naar 144,775 in USB-D | ☐ |
| C6 | 9600 baud | 438,175 FM-D 9600 toevoegen en kiezen | Direwolf herstart met MODEM 9600 (Status-log) | ☐ |
| C7 | Voorkeuzelijst HF | IC-7300, Station: *10,1476 · USB-D · 300 baud · 30 m HF-APRS* kiezen, opslaan | Set naar 10,1476 in USB-D, Direwolf met MODEM 300; Mode-keuzelijst grijs | ☐ |
| C8 | Voorkeuzelijst aanpassen | Radio → Mijn frequenties → Voorkeuzelijst: een regel toevoegen, Opslaan; daarna een komma weghalen en Opslaan | Nieuwe frequentie staat bij Station; met de fout komt er een melding en blijft de oude lijst | ☐ |
| C9 | Terug naar standaard | Voorkeuzelijst → Terug naar standaard | De lijst van AX25Chat staat er weer | ☐ |
| C10 | CB alleen luisteren | IC-7300, Station: *27,235 · FM-D · 1200 baud · CB kanaal 24*, opslaan; daarna een chatbericht of CQ sturen, een BBS verbinden en een testuitzending doen | Set op 27,235 FM-D, balk toont *luisteren*; gehoorde pakketten in de Monitor; zenden wordt geweigerd met de CB-melding en de set zendt niet | ☐ |
| C4 | Zelf instellen | Station: *Zelf instellen op de set* | Pi laat de frequentie met rust | ☐ |
| C11 | Frequentie uit de balk (win-v0.60) | Chat open; tik op de frequentie rechtsboven, kies een frequentie uit Mijn frequenties (IC-9700, CAT) | Set wisselt, balk toont de nieuwe frequentie, groene melding *Gewisseld naar …*; je blijft in de chat; tabblad Radio → Station toont dezelfde keuze | ☐ |
| C12 | Balk zonder CAT | Set zonder CAT (bijv. UV-5R), kies in de balk een andere 2 m-frequentie | Oranje melding *zet hem zelf op deze frequentie*; balk toont de nieuwe frequentie | ☐ |
| C13 | Balk tijdens BBS | Verbind met een BBS, kies daarna in de balk een andere frequentie | Rode melding *Je bent verbonden met …*; balk en set blijven op de oude frequentie | ☐ |
| C14 | Balk smal en donker | PC-venster smal maken (of telefoon via Bereikbaar vanaf telefoon), thema Donker, klik op de frequentie; ook op de Pi-webpagina kijken | Lijst klapt open; kiezen werkt, ook op een andere pagina dan Chat (bijv. Kaart); op de Pi is de frequentie geen keuzelijst | ☐ |
| C16 | Mode volgt de balk (win-v0.61) | Station: Mode USB-D, opslaan; dan in de balk 438,175 kiezen, daarna 144,925 | 438,175 in FM-D 9600; 144,925 in FM-D 1200 (niet USB-D); Radio → Station toont Mode *Automatisch* | ☐ |
| C15 | Frequenties beheren… | Kies in de balk *Frequenties beheren…* | Pagina gaat naar Radio → Mijn frequenties; frequentie blijft ongewijzigd | ☐ |

## D. Luistertest en testuitzending

| # | Set | Hoe | Verwacht | OK |
|---|---|---|---|---|
| D1 | elke set | Squelch open, niveau goed, Luistertest | "Het ontvangstniveau is goed" (piek 20-80%) | ☐ |
| D1a | UV-5R + DigiRig (Pi/Linux) | Volumeknop bijna dicht, squelch open | "te zacht", tip volumeknop / schuif Ontvangstniveau (Capture) | ☐ |
| D1b | UV-5R + DigiRig (Pi/Linux) | Volumeknop half open | "overstuurd", tip volumeknop terug | ☐ |
| D1c | FTM-200D + DigiRig (win-v0.65) | Welke set hangt eraan? *Yaesu FTM-200D*; Ontvangstniveau laag, luistertest | "te zacht", tip: volumeknop doet niets, Ontvangstniveau hoger, meten met signaal, DATA BAND, pin 4 | ☐ |
| D1c | IC-7300 | Niveau te laag | "te zacht", tip AF Output Level | ☐ |
| D1d | Windows, elke set | Invoervolume Windows laag | "Ontvangstniveau N: te zacht", tip Windows Invoer | ☐ |
| D1e | Windows, elke set (win-v0.71) | Squelch open, Luistertest, kort na elkaar 3 keer | Elke keer binnen 20 s "Ontvangstniveau N (het midden van 3 metingen: …)", nooit "geen geluidsniveau"; *Log van Direwolf* loopt elke 5 s bij | ☐ |
| D1h | Windows, set met CAT (win-v0.75) | Niveau rond 7 | "te zacht", 10 tot 150 is goed; tip begint bij de set, daarna Windows | ☐ |
| D1j | FT-991A, Windows-opname 60 (win-v0.75) | Luistertest op 2 m en HF | "goed" (rond 26), geen andere standen nodig; Gehoorde stations vult zich | ☐ |
| D1k | FT-991A op HF, 14,102 USB-D, Windows 60, DATA OUT LEVEL 50 (win-v0.77) | Luistertest | Rond 5-9: "goed voor HF" met uitleg over bandruis | ☐ |
| D1i | Windows (win-v0.71) | Niveau rond 120 | "goed" (tot en met 0.70 heette dat "te hard") | ☐ |
| D1f | FT-991A of FTDX3000 (win-v0.70) | Stel op HF in (bijv. 14,1025), set eerst op NARROW, luistertest | Set gaat naar DATA-USB **en WIDE** (3000 Hz, geen *NAR* in beeld); luistertest geeft uitslag met DATA OUT LEVEL en Windows rond 50 | ☐ |
| D1g | FT-991A (win-v0.70) | Daarna 144,900 | DATA-FM, verder niets veranderd | ☐ |
| D2 | elke set | Volume dicht of verkeerde geluidskaart | "Er komt (bijna) geen geluid binnen" | ☐ |
| D3 | elke set | Opslaan + testuitzending | Set zendt kort; tweede ontvanger hoort packet | ☐ |
| D4 | elke set | Lang (6 s) | Set zendt ongeveer 6 seconden | ☐ |
| D5 | elke set | Een ander station zendt een packet | Station staat bij *Gehoorde stations* met niveau rond 50 | ☐ |

## E. Mijn sets (blok 2 Gebruiken)

| # | Scenario | Hoe | Verwacht | OK |
|---|---|---|---|---|
| E1 | Profiel bewaren | Na B1 en B5 | Beide in de lijst bij *2 Gebruiken* (Mijn sets) | ☐ |
| E2 | Wisselen | UV-5R aansluiten, profiel *Gebruiken* | Direwolf herstart met de DigiRig; testuitzending werkt | ☐ |
| E3 | Set niet aangesloten | Profiel gebruiken zonder de set | Waarschuwing "niet aangesloten" | ☐ |
| E5 | DigiRig (Pi/Linux) | Set → 4 Geluidsniveau | Schuif **Ontvangstniveau** (regelaar Mic) is er en staat gelijk aan Capture in alsamixer | ☐ |
| E6 | Niveaus per set | Set A: niveaus zetten, *Alleen opslaan*; set B gebruiken, andere niveaus, opslaan; terug naar A | Bij A staan de niveaus van A weer (schuif en alsamixer) | ☐ |
| E7 | DigiRig (Pi/Linux) | Bij 3 Luistertest de schuif Ontvangstniveau verzetten en *Luistertest* | Schuif blijft op de nieuwe stand; meting met die stand; alsamixer Capture gelijk | ☐ |
| E4 | Na herstart | Pi herstarten | Laatst gekozen set is nog actief | ☐ |

## F. Chatten

Nodig: een tegenstation. Dat kan een tweede AX25Chat-Pi zijn, of een telefoon met APRSdroid (met een
TNC of via geluid), of een set met APRS-berichten. Spreek een frequentie af.

| # | Scenario | Hoe | Verwacht | OK |
|---|---|---|---|---|
| F0 | Roepnamen (win-v0.74) | Radio → Station: roepnaam PD3PAM-7, APRS-baken: APRS-SSID -1 | Oranje: "BBS, node en tekstbaken als PD3PAM-7; chat … als PD3PAM-1"; met *zelfde als roepnaam*: "overal PD3PAM-7" | ☐ |
| F1 | CQ roepen | Chat → CQ (iedereen), typ een bericht, Zenden | Set zendt één keer; tegenstation ziet het bericht aan CQ | ☐ |
| F2 | CQ ontvangen | Tegenstation stuurt een bericht aan CQ | Verschijnt bij CQ (iedereen), met de roepnaam erboven | ☐ |
| F3 | Bericht met bevestiging | + Nieuw gesprek, roepnaam tegenstation, bericht sturen | Eerst *verzonden*, na de ack *bevestigd ✓✓* | ☐ |
| F4 | Bericht ontvangen | Tegenstation stuurt een bericht aan mijn roepnaam (met SSID) | Verschijnt in het gesprek; tegenstation krijgt een bevestiging | ☐ |
| F5 | Geen antwoord | Bericht aan een roepnaam die niet in de lucht is | 5 keer herhaald, daarna *niet bevestigd* en knop Opnieuw | ☐ |
| F5b | Herhalen stoppen | Bericht aan een roepnaam die niet antwoordt, dan **Stop** | Niet meer herhaald; *gestopt, niet bevestigd* en knop Opnieuw | ☐ |
| F6 | Lang bericht | Bericht van meer dan 67 tekens | Opgesplitst in delen, elk bevestigd | ☐ |
| F7 | APRSdroid | Bericht van en naar APRSdroid | Beide kanten zien het bericht en de bevestiging | ☐ |
| F8 | Monitor | Op 144,800 luisteren | APRS-verkeer verschijnt in de Monitor | ☐ |
| F9 | Telefoon en laptop tegelijk | Beide de chatpagina open | Een bericht verschijnt op beide meteen | ☐ |
| F10 | Na herstart | Pi herstarten, chatpagina openen | Eerdere berichten staan er nog | ☐ |
| F11 | Digipeater | Station: pad `WIDE1-1`, bericht op 144,800 | In de Monitor komt het bericht terug met `WIDE1-1*` (niet als nieuw bericht) | ☐ |
| F12 | Wissen | In een gesprek, CQ en de Monitor op **Wissen** drukken en bevestigen | Dat scherm is leeg (ook op een tweede telefoon); de andere schermen, Station en Mijn frequenties zijn onveranderd | ☐ |
| F13 | Bericht via internet | Station op 144,800, iGate in de buurt; stuur vanaf aprs.fi (Messaging) of APRSdroid via internet een bericht aan je APRS-roepnaam | Bericht staat bij de afzender met *via internet (iGate …)*; afzender krijgt de bevestiging | ☐ |
| F14 | Gewone CQ-tekst (win-v0.95) | Ander station stuurt met een packetterminal losse tekst aan CQ (JSTHOST: F9, `U CQ`, daarna de tekst) | Staat in de Monitor én bij CQ (iedereen), met roepnaam en *gewone tekst*; een minuut of langer later nog eens dezelfde tekst: één keer in CQ, met de nieuwe tijd | ☐ |

## G. BBS (connected mode)

| # | Wat | Hoe | Verwacht | OK |
|---|-----|-----|----------|----|
| G1 | BBS toevoegen | Radio: Mijn frequenties 144,925 FM-D 1200. BBS: PD4R-1 met die frequentie | PD4R-1 staat in de lijst met *144,925 MHz · FM-D · 1200 baud* | ☐ |
| G2 | Verbinden | Op 144,900: PD4R-1 kiezen in de keuzelijst, Verbinden | Set gaat naar 144,925; *Verbonden met PD4R-1*; welkomsttekst van de BBS | ☐ |
| G3 | Lijst en lezen | L, daarna R en een nummer | Lijst met berichten, daarna het bericht | ☐ |
| G4 | Afmelden | B | BBS zegt gedag en verbreekt; *Niet verbonden* | ☐ |
| G5 | Verbreken | Opnieuw verbinden, dan de rode knop Verbreken | Na een paar seconden *Niet verbonden* | ☐ |
| G6 | Geen antwoord | Verbinden met een roepnaam die er niet is | Na ongeveer een halve minuut *Geen antwoord van…* | ☐ |
| G7 | Andere snelheid | BBS op 438,175 (9600, Mijn frequenties) | Direwolf herstart, daarna wordt er verbonden | ☐ |
| G8 | Oude Pi | Pi van voor deze versie: Bijwerken | Direwolf herstart één keer; BBS-verbinding werkt | ☐ |
| G9 | Node | Verbinden met PD4R-12 | Knoppen *Node*: CONNECT, BYE, INFO, NODES, … zoals in de prompt | ☐ |
| G10 | Node → BBS → node | BBS, daarna B | Knoppen wisselen naar L, R, S, K, B en daarna terug naar de node-knoppen | ☐ |
| G11 | Chat | CHAT, daarna /B | Knoppen /U, /H, /B; na /B weer de node-knoppen | ☐ |
| G12 | Nieuwe roepnaam | Keuzelijst: *Andere roepnaam…*, PD4R-12 invullen, Verbinden | Na het verbinden staat PD4R-12 in de keuzelijst; na herladen van de pagina staat de laatst gekozen BBS al gekozen | ☐ |
| G13 | Sessielog | Verbinden met PD4R-12, BBS, L, daarna B. Onder de terminal: *Sessielogs* | Bovenaan PD4R-12 met datum en tijd (tijdens de verbinding *nu bezig*); Lezen toont alle tekst met `> BBS` en `> L`; Kopiëren en Opslaan werken (PC: venster Opslaan als) | ☐ |
| G14 | Sessielog verwijderen | Bij een oud log: Verwijderen | Log is weg uit de lijst; het log van de verbinding van nu heeft geen knop Verwijderen | ☐ |
| G15 | Opnieuw verbinden | Verbonden met PD4R-12, dan de antenne eraf (of de set van de node weg) | *Verbinding met PD4R-12 verloren… Over 30 s opnieuw verbinden (poging 1 van 3)*; antenne terug: na de volgende poging weer *Verbonden met PD4R-12* | ☐ |
| G16 | Opgeven of afbreken | Zelfde, maar antenne eraf laten. Daarna nog eens, en tijdens het wachten Afbreken | Na poging 3: *Ook na 3 keer…*, *Niet verbonden*. Met Afbreken stopt het meteen | ☐ |
| G17 | Uit, of netjes afmelden | Vinkje weg en G15 nog eens; daarna vinkje aan en afmelden met B | Geen nieuwe poging; na B ook niet | ☐ |
| G18 | Bericht schrijven | Verbonden met de BBS van PD4R: Bericht schrijven, Aan PD3PAM, SP, onderwerp *Test*, twee regels tekst, Versturen | In de terminal: `> SP PD3PAM`, de vraag om de titel, `> Test`, de vraag om de tekst, de regels, `> /EX`; daarna *Bericht aan PD3PAM verstuurd* en het venster gaat dicht. Met L staat het bericht in de lijst | ☐ |
| G19 | Bericht openen en antwoorden | R en het nummer van G18; Bericht openen; Antwoorden | Alleen het bericht in een eigen vak; Antwoorden vult Aan (afzender) en *Re: Test* in | ☐ |
| G20 | Versturen mislukt | Bulletin (SB) aan ALL@NLD op een BBS die dat niet toestaat, of de verbinding verbreken tijdens het versturen | Melding in de terminal dat het niet verstuurd is; de tekst blijft in het venster | ☐ |
| G21 | Via de node naar de BBS | PD4R-12 kiezen, Wijzigen: Commando's na verbinden `BBS`, Opslaan. Verbinden | Na de node-prompt gaat vanzelf `> BBS`; daarna de BBS-prompt en de knoppen L, R, S, K, B | ☐ |
| G22 | Post ophalen | Bij PD4R-12 ook *Post automatisch ophalen* aan; laat Dennis (of jezelf via G18) een bericht aan je sturen. Verbinden | `> BBS`, `> LM`, *1 nieuw(e) bericht(en)…*, `> R nn` met het bericht, *Klaar met post ophalen*; Bericht openen toont het | ☐ |
| G23 | Geen post, of node zonder BBS | Nog eens verbinden (alles gelezen); daarna `BBS` weghalen bij Commando's na verbinden | *Geen nieuwe post.*; zonder BBS: melding dat je `BBS` moet invullen, geen LM naar de node | ☐ |
| G24 | Via in de lijst | Kaart → Onlangs gehoord: zoek een station dat PD4R-12 hoort (of vraag Dennis). BBS: PD4R-12 kiezen, Wijzigen, Via: die roepnaam, Opslaan. Verbinden | Keuzelijst: *PD4R-12 … via PD0ABC*; bovenaan *Verbinden met PD4R-12 via PD0ABC...*; in de Monitor het pad met die roepnaam; daarna *Verbonden met PD4R-12* | ☐ |
| G25 | Via handmatig | Andere roepnaam…: `PD4R-1 via PD0ABC` (BBS die nog niet in de lijst staat), Verbinden | Verbinden via PD0ABC; daarna staat PD4R-1 met *via PD0ABC* in de keuzelijst | ☐ |
| G26 | Via weer leeg | PD4R-12 Wijzigen, Via leegmaken, Opslaan, Verbinden | *via* is weg uit de keuzelijst; rechtstreeks verbonden | ☐ |
| G27 | Foute invoer | Via: `A,B,C` of de roepnaam van de BBS zelf, Opslaan | Melding, er wordt niets bewaard | ☐ |
| G28 | Gebeld worden (win-v0.95) | Tabblad Chat open. Ander station (tweede AX25Chat of JSTHOST, zelfde frequentie, 1200 baud) verbindt met jouw roepnaam | Strook *… heeft verbinding met je gemaakt* met link naar BBS; de ander krijgt je welkomsttekst; heen en weer typen werkt; na verbreken is de strook weg | ☐ |
| G29 | Gebeld worden op de telefoon (app 0.17) | Zelfde, app op de achtergrond | Melding op de telefoon; tik erop: tabblad BBS opent | ☐ |
| G30 | Eigen welkomsttekst | BBS → Gebeld worden: tekst invullen, Opslaan, nog eens laten bellen. Ook `é` proberen | De ander krijgt jouw tekst; bij `é` een foutmelding en niets bewaard | ☐ |
| G31 | Gebeld worden uit | Vinkje weg, Opslaan, laten bellen. Daarna zelf met PD4R-12 verbinden | De ander krijgt geen antwoord; zelf verbinden werkt nog | ☐ |
| G32 | Ander valt weg | Tijdens een inkomende verbinding de set van de ander uitzetten | Na een tijdje *Verbinding met … verloren*; AX25Chat belt niet terug | ☐ |

## H. APRS-baken

| # | Wat | Hoe | Verwacht | OK |
|---|-----|-----|----------|----|
| H1 | Vaste positie | Radio → APRS-baken: vaste positie, aan, opslaan; Station 144,800; Nu een baken zenden | Baken in de Monitor; na een paar minuten op aprs.fi | ☐ |
| H2 | GPS | u-blox in de Pi, Zoek GPS | GPS gevonden; na een tijdje buiten *GPS heeft een positie* met coördinaten | ☐ |
| H3 | Stilstaan | Baken aan, GPS, een uur stilstaan | Eén baken, daarna niets (tenzij *Ook stilstaand eens per uur*) | ☐ |
| H4 | Rijden | Rijden met *Vaker tijdens het rijden* | Op de snelweg elke ~3 min, in de stad minder vaak; na een bocht een extra baken | ☐ |
| H5 | Andere frequentie | IC-9700, Station op 144,925, Nu een baken zenden | Set gaat even naar 144,800 FM-D, zendt, en na ~8 s terug naar 144,925; baken op aprs.fi | ☐ |
| H5b | Andere snelheid | Station op 438,175 (9600) | Status: *Wacht: op 438,175 MHz wordt 9600 baud gebruikt…*; set blijft staan | ☐ |
| H5c | Chat tijdens baken | Op 144,925 een bericht versturen terwijl het baken zendt | Bericht gaat pas na terugkeer op 144,925 de lucht in | ☐ |
| H6 | BBS-verbinding | Verbinden met PD4R-12 (op 144,800 of een andere frequentie) | Status: *Gepauzeerd*; na verbreken weer *Baken staat aan* | ☐ |
| H7 | Telefoon als bron | Positie uit = GPS van de telefoon, app dicht | Status: *Wacht op de positie van de telefoon*; met de app aan: bakens | ☐ |
| H8 | HF-baken, Station op 10,1476 | IC-7300, Station 10,1476 USB-D, baken *Waar zenden* = HF 30 m, vaste positie, *Ook stilstaand* aan; Nu een baken zenden | Baken in de Monitor zonder pad; binnen een paar bakens op aprs.fi (raw packets: HF-iGate) | ☐ |
| H9 | HF-baken vanaf 20 m | IC-7300, Station 14,1025 USB-D 300, baken HF; Nu een baken zenden | Set gaat even naar 10,1476 USB-D, zendt, en na ~15 s terug naar 14,1025 | ☐ |
| H10 | HF-baken weigert | IC-9700 met baken HF; of Station op 144,925 (1200 baud) met baken HF | Status *kan niet op HF* resp. *300 baud*; set blijft staan | ☐ |
| H11 | Interval op HF | Baken HF, elke 30 minuten, een uur laten staan | Twee bakens, niet vaker | ☐ |
| H12 | Wachten tot Direwolf zendt | IC-9700 met CAT, Station 144,925, baken 2 m met pad; Nu een baken zenden | Set gaat naar 144,800, zendt, gaat pas daarna terug; bij Laatste baken *Door Direwolf gezonden om …* | ☐ |
| H13 | Digipeater gehoord | Als H12, binnen bereik van een digipeater | *herhaald door* (roepnaam digipeater); binnen een minuut op aprs.fi | ☐ |
| H14 | Eigen APRS-frequentie | IC-9700 met CAT aan een dummyload, Station 144,925; Radio → APRS-baken: APRS-frequentie 144,390, opslaan; Nu een baken zenden. Daarna veld leegmaken en opslaan | Set gaat naar 144,390 en terug naar 144,925; na leegmaken weer naar 144,800 | ☐ |

## H2. Tekstbaken

| # | Test | Stappen | Verwacht | ✓ |
|---|------|---------|----------|---|
| T1 | Op de eigen frequentie | Station 144,925; Radio → Tekstbaken: tekst invullen, frequentie *Waar Station staat*, opslaan; Nu zenden | Melding *Tekstbaken verzonden*; in de Monitor `PD3PAM>ID:...`; een tweede station (of PD4R) ziet de regel | ☐ |
| T2 | Interval | Tekstbaken aan, elke 10 minuten, half uur laten staan | Drie tekstbakens, niet vaker; melding *het volgende om ongeveer ...* | ☐ |
| T3 | Even naar een andere frequentie | IC-9700 met CAT, Station 144,900, tekstbaken op 144,925; Nu zenden | Set gaat naar 144,925, zendt, en gaat terug naar 144,900 | ☐ |
| T4 | Andere snelheid of geen CAT | Station 438,175 (9600) met tekstbaken op 144,925; of een set zonder CAT | Melding *Wacht: ... baud* resp. *geen CAT*; er wordt niets gezonden | ☐ |
| T5 | BBS-verbinding | Verbinden met PD4R-12 terwijl het tekstbaken aan staat | Melding *Gepauzeerd*; na verbreken weer *Tekstbaken staat aan* | ☐ |
| T6 | Samen met het APRS-baken | Beide bakens aan, beide Nu zenden kort na elkaar | Ze zenden na elkaar, nooit tegelijk; de set komt steeds terug op Station | ☐ |

## H3. Rapportage (PSKReporter, PC)

| # | Test | Stappen | Verwacht | ✓ |
|---|------|---------|----------|---|
| R1 | Tabblad | Linux-PC: tabblad Rapportage openen; op de Pi kijken | PC: tabblad met formulier, *Melden staat uit*; Pi: geen tabblad Rapportage | ☐ |
| R2 | Melden | Station 144,925; Rapportage aan, Chatfrequentie aan, locator invullen; opslaan; wachten tot er iemand gehoord is | Binnen ~10 min *... station(s) gemeld aan PSKReporter via IPv6* (of IPv4); op psk-analysis (op dezelfde PC geopend) staat het pakketje | ☐ |
| R3 | Niet op APRS | Station op 144,800 zetten | *Gemeld wordt nu op: geen*; niets gemeld | ☐ |
| R4 | Via digipeater | Een frame horen dat via een digipeater kwam (bijv. `PA1ABC>ID,PI1APA*`) | Gemeld wordt PI1APA, niet PA1ABC | ☐ |
| R5 | Op de kaart | Een uur laten staan | Op pskreporter.info (link onder het formulier) sta je als luisteraar met PKT-meldingen; elk station hoogstens eens per 5 min | ☐ |
| R6 | Samen | PD3F en PD3PAM beide Rapportage aan, chat of tekstbaken naar elkaar | Beide roepnamen op de kaart, met een lijn | ☐ |
| R7 | Geen APRS melden | Rapportage aan, Station 144,925, set met dual receive hoort ook 144,800 (of iemand stuurt een APRS-positie op 144,925) | *Laatst gehoord*: *niet gemeld: APRS-pakket*; geen APRS-stations op 144,925 op de PSKReporter-kaart | ☐ |
| R8 | Set staat ergens anders | IC-7300 met CAT, Rapportage aan, Station op 144,925 zetten; wachten tot er op HF iets gehoord wordt | Melding dat de IC-7300 niet op 144,925 kan; *Laatst gehoord*: *de set staat op …, niet op 144,925 MHz*; niets op PSKReporter | ☐ |

## I. Kaart

| # | Wat | Hoe | Verwacht | OK |
|---|-----|-----|----------|----|
| I1 | Kaart downloaden | Pi met internet (thuis-wifi), Radio → Offline kaart: je woonplaats, 50 km, aanbevolen; Kaart downloaden | Voortgang telt op; na een paar minuten *Kaart gedownload* met ongeveer 7.000 tegels | ☐ |
| I2 | Zonder internet | Geen internet en geen thuis-wifi bekend (of `ax25chat-kaart --niet-wisselen`) | Meteen een melding *Geen internet…*; vorige kaart blijft | ☐ |
| I3 | Gehoorde stations | Station op 144,800, een kwartier luisteren, tabblad Kaart | Stations met symbool en roepnaam; blauw direct, oranje via digipeater; tik geeft tijd en *Bericht sturen* | ☐ |
| I4 | Live | Kaart open laten, APRSdroid of een tweede set een positie laten zenden | Station verschijnt of verplaatst zonder herladen | ☐ |
| I5 | Mic-E | Een Kenwood/Yaesu-set of tracker met Mic-E in de buurt | Staat op de goede plek (vergelijk met aprs.fi) | ☐ |
| I6 | Zelf | Vaste positie of GPS bij het baken | Jij met groene rand | ☐ |
| I7 | Bericht sturen | Tik op een station, Bericht sturen | Chat opent met de roepnaam al ingevuld | ☐ |
| I8 | Zonder internet kijken | Telefoon alleen op de hotspot (mobiele data uit), tabblad Kaart | Kaart met ondergrond, inzoomen rond het midden geeft straten | ☐ |
| I9 | Pi Zero, alleen hotspot | Radio → Kaart downloaden terwijl je op de hotspot zit | Hotspot verdwijnt een paar minuten; daarna terug en *Kaart gedownload* | ☐ |
| I10 | Via ssh | Via de hotspot: `ax25chat-kaart Deventer` | Uitleg op het scherm, ssh valt weg; na een paar minuten `ax25chat-kaart --status` geeft de nieuwe kaart | ☐ |
| I11 | Via ssh met internet | Via de thuis-wifi of kabel: `ax25chat-kaart --straal 25` | Voortgang telt op in het scherm; *Klaar* | ☐ |
| I12 | Verder na onderbreking | Download halverwege afbreken (Ctrl+C), opnieuw starten | Gaat snel door tot waar hij was | ☐ |
| I13 | Locator uit baken | Een node die zijn locator als gewone tekst in het baken zet, tabblad Kaart | Paars vierkantje met stippelvak; tik geeft de locator, *uit zijn baken* en de baktekst | ☐ |
| I14 | Locator zelf invullen | Onder de kaart: PD4R-12, JO32CD, Opslaan | Vierkantje bij Warnsveld, *zelf ingevuld*; Verwijderen haalt het weg | ☐ |
| I15 | APRS gaat voor | Een station met een locator stuurt ook een APRS-positie | Vierkantje weg, station op de APRS-positie | ☐ |
| I16 | Onlangs gehoord | Een tijdje luisteren op 144,800, dan Kaart openen | Onder de kaart de lijst met roepnaam, tijd, rechtstreeks/via, frequentie, afstand en aantal pakketten; *Op de kaart* zoomt in | ☐ |
| I17 | APRS op 144,800 zonder CAT | Set zonder CAT met dual receive (bijv. FTM-200D, A 144,925 en B 144,800), Station op 144,925; een tijdje luisteren, dan Kaart → Onlangs gehoord | APRS-stations (bijv. DB0PBG-5, PA1ES-7) staan op *144,800*; PD4R-12 (node) en chatpartners op *144,925* | ☐ |
| I18 | Met CAT niets anders | Set met CAT (bijv. IC-9700) op 144,925 | Alles wat binnenkomt staat op 144,925, ook een APRS-positie | ☐ |
| I19 | Online kaart buiten Nederland | PC met internet, Radio → Kaart: *Alleen online*, Opslaan; tabblad Kaart, uitzoomen naar België en Duitsland | Overal een echte ondergrond (OpenStreetMap), geen grijs; rechtsonder *© OpenStreetMap-bijdragers* (opent in de browser) | ☐ |
| I20 | Automatisch | Als I19 met *Automatisch* en een gedownloade kaart | Rond je eigen plek de PDOK-kaart, daarbuiten OpenStreetMap; rechtsonder beide bronnen | ☐ |

## J. Android-app

| # | Wat | Hoe | Verwacht | OK |
|---|-----|-----|----------|----|
| J1 | Installeren | APK van de release op de telefoon, onbekende bronnen toestaan | App installeert; vraagt om meldingen toe te staan | ☐ |
| J2 | Verbinden onderweg | Telefoon op de hotspot van de Pi, *Verbonden blijven*, mobiele data aan | Bovenaan *● verbonden*; berichten van de Pi staan in Chat | ☐ |
| J3 | Verbinden thuis | Pi en telefoon op de thuis-wifi, adres invullen bij Instellingen | *● verbonden* | ☐ |
| J4 | CQ en bericht | CQ sturen; bericht aan een station dat terugbevestigt | CQ *verzonden*; bericht wordt *bevestigd ✓✓* | ☐ |
| J5 | Melding | App naar de achtergrond, scherm uit, iemand stuurt je een bericht | Melding met afzender en tekst; tik opent dat gesprek | ☐ |
| J6 | Buiten bereik | Weg van de hotspot en terug | *○ geen verbinding*; na terugkomst binnen ~10 s weer verbonden | ☐ |
| J7 | Kaart en BBS | Tabbladen Kaart en BBS | Pagina's van de Pi zonder hun eigen kop; *Bericht sturen* op de kaart opent de chat | ☐ |
| J8 | Bijwerken | Nieuwe release over de oude heen installeren | Installeert zonder de oude te verwijderen | ☐ |
| J9 | GPS van de telefoon | App: Instellingen → positie naar de Pi aan; Pi: baken *Positie uit* = telefoon, aan | App: *Positie naar de Pi gestuurd*; Pi: status baken met de positie; baken in de Monitor en op aprs.fi | ☐ |
| J10 | GPS op de achtergrond | Scherm uit, een stuk rijden | Bakens tijdens het rijden (vaker bij hogere snelheid); jij beweegt op het tabblad Kaart | ☐ |
| J11 | Frequentie wisselen | Knop *Frequentie*, kies een eigen frequentie (★) | Set gaat erop (CAT), bovenaan staat de nieuwe frequentie; webpagina Radio → Station toont hem ook | ☐ |
| J12 | Gesprekkenlijst | Chat met 4+ stations, dan Chat → **Gesprekken (n) ▾** | Bovenaan alleen CQ, Monitor, open gesprek en Gesprekken; lijst nieuwste eerst met tijd en laatste bericht; tik opent | ☐ |
| J13 | Ongelezen | Ander gesprek open laten; iemand stuurt je een bericht | Rode ● achter *Gesprekken* en achter dat station in de lijst; na openen weg | ☐ |
| J14 | Verwijderen | In de lijst ✕ achter een station → Verwijderen | Gesprek weg uit de app én van de webpagina | ☐ |
| J15 | Stoppen met luisteren | Een paar berichtmeldingen laten staan, dan Instellingen → **Stoppen met luisteren en app sluiten** | App dicht; vaste melding *AX25Chat luistert* én de berichtmeldingen weg; GPS-symbool van Android weg | ☐ |
| J16 | Zelf stoppen zonder verbinding | Instellingen → *Stoppen* op 5 min; app naar de achtergrond; Pi of PC uitzetten; 5 minuten wachten | Vaste melding weg; app niet meer in de lijst met recente apps; geen AX25Chat-icoon meer in de statusbalk (behalve bij ongelezen berichten) | ☐ |
| J17 | Weer starten | Na J16: open de app (Pi of PC weer aan) | App verbindt weer; *AX25Chat luistert* terug | ☐ |
| J18 | App op het scherm | Pi of PC uit, app 6 minuten open laten op Chat | App blijft proberen (zelf stoppen telt niet zolang de app op het scherm staat) | ☐ |

## K. PC: telefoon en nieuwe versie

| # | Wat | Hoe | Verwacht | OK |
|---|-----|-----|----------|----|
| K1 | Standaard uit | PC: tabblad Status → Telefoon en app | *Uit*; vanaf de telefoon is `http://<adres PC>:8080` niet te openen | ☐ |
| K2 | Aanzetten | Wachtwoord twee keer, **Bereikbaar maken vanaf telefoon** | *Aan* met het adres van de PC (bijv. 192.168.1.50:8080) | ☐ |
| K3 | App | App → Instellingen: dat adres met `:8080`, opslaan | *● verbonden*; Chat, CQ, BBS, Kaart en frequentie wisselen werken | ☐ |
| K4 | Inloggen | Browser op de telefoon: Radio | Vraagt om inloggen (beheer + wachtwoord); op de PC zelf niet | ☐ |
| K5 | Blijft bewaard | AX25Chat sluiten en weer starten | Nog steeds *Aan*, zelfde adres; app verbindt weer | ☐ |
| K6 | Uitzetten | **Uitzetten** | App: *geen verbinding*; op de PC werkt alles gewoon | ☐ |
| K7 | Nieuwe versie | Linux: `git -C ~/AX25Chat reset --hard HEAD~1`, AX25Chat opnieuw starten, half minuutje wachten, **niet** verversen | Popup *Nieuwe versie beschikbaar*; **Bijwerken** → Status, Bijwerken met **Nu bijwerken**. Daarnaast midden in de balk *Nieuwe versie beschikbaar · Bijwerken*, naast (niet in) de frequentie (smal venster: strook onder de balk); klik erop gaat naar Bijwerken, niet naar de frequentiekeuze | ☐ |
| K7b | Later | Als K7, in de popup **Later**, daarna naar Chat, Kaart en Radio | Popup komt niet terug; balkmelding blijft. AX25Chat opnieuw starten: popup komt weer | ☐ |
| K8 | Zonder internet | Internet uit, AX25Chat starten | Geen balk en geen foutmelding | ☐ |
| K9 | Windows: firewall | Windows 0.8: Status → Telefoon en app → aanzetten | Windows vraagt toestemming; *Ja*: regel *AX25Chat (telefoon, poort 8080)*, app verbindt. *Nee*: melding in AX25Chat | ☐ |
| K10 | Windows: bijwerken | Windows 0.7: Status → Bijwerken → Nu bijwerken | Installer 0.8 start; daarna staat Telefoon en app op Status en Over… toont 0.8 | ☐ |
| K11 | Direwolf start traag | PC met IC-7300 (CAT): AX25Chat starten, Chat open laten, **niet** verversen | Eerst oranje *Direwolf start nog op*; zodra Status *draait* toont, is de melding vanzelf weg | ☐ |
| K12 | Direwolf echt stuk | Geluidskaart van de set loskoppelen, AX25Chat starten, ruim een minuut wachten | Oranje melding wordt rood *Direwolf draait niet*; kabel terug → melding verdwijnt vanzelf | ☐ |
| K13 | rigctld net herstart | Linux-PC met IC-9700 (CAT): Zoek mijn set → Toepassen, meteen tabblad Set | *De set wordt uitgelezen…* en daarna frequentie/mode, geen *Connection refused* | ☐ |
| K14 | rigctld krijgt de set niet | CAT-kabel los, tabblad Set | Melding plus uitklapregel *rigctld: ...* met de laatste logregels | ☐ |
| K15 | Laptop dichtklappen (Linux) | Linux-laptop, AX25Chat starten, Status → *Wakker houden*; klep dicht, 5 minuten wachten, iemand stuurt je een bericht | Status: *Aan. Geen slaapstand en dichtklappen mag*; na openen staat het bericht in de chat, Direwolf draait nog; `systemd-inhibit --list` toont AX25Chat met *sleep:handle-lid-switch* | ☐ |
| K16 | Scherm gaat uit | Als K15, klep open, niets doen tot de schermbeveiliging/het scherm uit gaat | Scherm gaat gewoon uit (AX25Chat houdt alleen de slaapstand tegen) | ☐ |
| K17 | Uitzetten | Status → Wakker houden → **Uitzetten**, AX25Chat herstarten | Blijft *Uit*; `systemd-inhibit --list` toont AX25Chat niet meer; klep dicht = slaapstand | ☐ |
| K18 | Windows | Windows 0.45: Status → Wakker houden; als beheerder `powercfg /requests` | *Aan*; onder SYSTEM staat AX25Chat.exe; na een tijdje niets doen geen slaapstand. Klep dicht: volgt de Windows-instelling (zie procedure) | ☐ |
| K19 | Kleur kiezen (win-v0.69) | Webpagina: rondje rechts in de balk → *Groen*, daarna *Donker*, dan *Oranje*, *Paars*, *Antraciet*, *Blauw* | Balk, knoppen, links en gekozen tabblad wisselen meteen van kleur, in licht en donker; groen/rood/oranje meldingen blijven gelijk; na verversen of herstart van het venster blijft de keuze staan | ☐ |
| K20 | Kleur in de app (app-v0.15) | App: Instellingen → Weergave → Kleur *Paars* | App en tabbladen Kaart en BBS worden paars; de webpagina in de browser houdt zijn eigen keuze | ☐ |

## L. Klok van de Pi

| # | Test | Hoe | Verwacht | ✓ |
|---|---|---|---|---|
| L1 | Thuis | Pi op thuiswifi met internet: Status → Raspberry Pi | *Klok: … · gelijk met internettijd* | ☐ |
| L2 | Onderweg, app | Pi een uur uit, dan opstarten op de hotspot zonder internet; app openen | Status → Raspberry Pi: *gelijkgezet met de app om …*, tijd gelijk aan de telefoon; nieuwe berichten in de chat met de goede tijd | ☐ |
| L3 | Onderweg, webpagina | Als L2, maar zonder app: in de browser http://10.42.0.1 openen | *gelijkgezet met de telefoon om …* | ☐ |
| L4 | Bewaard | Na L2 de Pi herstarten (Status → Pi herstarten), weer zonder internet | Tijd begint niet weer bij de oude tijd van vóór L2 | ☐ |
| L5 | PC | AX25Chat op een PC: Status | Geen klokregel bij de Pi; de PC-klok wordt niet aangeraakt | ☐ |

## M. Probleem melden (win-v0.76)

Eerst de setprofielen-plugin v0.12.0 op ied.nl zetten en bij Setprofielen → Instellingen *Probleemmeldingen naar* invullen.

| # | Test | Hoe | Verwacht | ✓ |
|---|---|---|---|---|
| M1 | Menu | Status-menu en Over… | *Probleem melden* in het Status-menu en de knop *Probleem melden…* in Over gaan naar het blok onderaan Status | ☐ |
| M1b | Rustig scherm (win-v0.79) | Status → Probleem melden | Alleen **Versturen**; Opslaan als bestand en Zelf mailen pas na een mislukte poging (M6) | ☐ |
| M1c | Vanuit Over, al op Status | Status → Diensten, dan **Over…** → **Probleem melden…** | Over gaat dicht en je staat bij het blok *Probleem melden* | ☐ |
| M2 | Bekijken | Iets typen, **Bekijk wat er meegaat** openklappen; daarna vinkje *Logboeken meesturen* uit | Samenvatting met versie, set, CAT, PTT en je tekst, daarna de logboeken en het zoeklog; zonder vinkje alleen de samenvatting | ☐ |
| M3 | Versturen | Tekst en eigen e-mailadres, **Versturen** | Groen *Dank je, je melding is verstuurd*; mail op het adres van Instellingen met de tekst, bijlage `ax25chat-probleem-<roepnaam>-….txt`; Beantwoorden gaat naar het ingevulde adres | ☐ |
| M4 | Adres onthouden | Pagina verversen | E-mailadres staat er nog | ☐ |
| M5 | Lege tekst | Niets typen, Versturen | Rood *Schrijf eerst kort wat er misging*; er gaat niets weg | ☐ |
| M6 | Geen internet | Pi als hotspot (of PC zonder internet): Versturen | Rood *Versturen lukte niet … Sla de melding op als bestand*; je tekst staat er nog | ☐ |
| M7 | Opslaan | Na M6: **Opslaan als bestand** (browser, Linux-venster, Windows-venster) | `ax25chat-probleem.txt` met dezelfde inhoud als bij M2; in het venster op de PC kies je zelf waar | ☐ |
| M8 | Zelf mailen | Na M6: **Zelf mailen** | Mailprogramma opent met ieddev@gmail.com, onderwerp *AX25Chat: probleem* en je tekst | ☐ |
| M9 | Oude plugin | Vóór de update van de plugin: Versturen | *Versturen lukte niet (de server kent deze melding nog niet)* met de raad om op te slaan | ☐ |
| M10 | Doneren (win-v0.94, app 0.16) | **Over…** op de pc en *Over AX25Chat…* in de app, daarna **Doneren via PayPal** | De PayPal-pagina van *Innovative Electronics & Datasystems* opent in de gewone browser, met een knop om te betalen | ☐ |

## N. Taal: Nederlands, Engels, Duits (win-v0.94, app 0.16)

| # | Test | Hoe | Verwacht | ✓ |
|---|---|---|---|---|
| N1 | Wisselen | Rechts in de balk **NL** → *English*, daarna *Deutsch*, daarna *Nederlands* | Pagina staat meteen in die taal; je blijft op hetzelfde tabblad | ☐ |
| N2 | Alle tabbladen | In EN en DE langs Chat, BBS, Kaart, Radio, Set, Rapportage, Status en Over… | Geen Nederlandse zinnen, geen rare afbrekingen of knoppen die buiten beeld vallen | ☐ |
| N3 | Bewaard | *Deutsch* kiezen, AX25Chat afsluiten en opnieuw starten | Pagina en venster zijn Duits | ☐ |
| N4 | Zoek mijn set | In EN of DE: set zoeken, gebruiken, luistertest, testuitzending | Werkt als in het Nederlands; voortgang en uitslag in de gekozen taal | ☐ |
| N5 | Chat en BBS | In EN of DE: verbinden met een node of BBS, bericht lezen en schrijven, verbinding verbreken | Knoppen en lijst met berichten werken als in het Nederlands; de tekst van de node verandert niet | ☐ |
| N6 | Baken | In EN of DE: baken en tekstbaken zenden | Over de lucht gaat precies wat je zelf hebt ingevuld | ☐ |
| N7 | Meldingen | In EN of DE: USB-kabel van de set los, foute roepnaam opslaan, bericht zonder ack | Foutmeldingen in de gekozen taal | ☐ |
| N8 | Kaart buiten Nederland | Vaste positie van het baken op 48,14 / 11,58 (München), Midden leeg laten, **Kaart downloaden** | Melding dat de plek buiten Nederland ligt; een eerder gedownloade kaart blijft staan. Bij *Automatisch* zie je daar met internet gewoon OpenStreetMap | ☐ |
| N9 | Alleen online | Radio → Kaart: *Alleen online* kiezen, Opslaan, daarna terug naar *Automatisch* | Het blok *Offline kaart* verdwijnt meteen en blijft na Opslaan weg; bij *Automatisch* is het terug, met je gedownloade kaart | ☐ |
| N10 | Kaart elders in de wereld | *Alleen online*, taal EN, vaste positie van het baken op 12,15 / -68,27 (Bonaire); tabblad Kaart | Kaart opent rond die positie; je kunt uitzoomen tot de hele wereld | ☐ |
| N11 | Windows: Audioverbeteringen | Set zoeken met Voice Clarity aan, dan met de knop *Geluid in Windows openen* uitzetten | Bij 1 *Zoek mijn set* én 3 *Luistertest* verandert de oranje waarschuwing binnen een paar seconden in *Audioverbeteringen uit ✓*, zonder te verversen; andersom ook | ☐ |
| N12 | Installeren in de eigen taal | Windows-installer starten op een Duitse of Engelse Windows; op Linux `installeer.sh` met `LANG=de_DE.UTF-8` ervoor | Alle vensters, de pictogrammen in het Startmenu en de meldingen in die taal; na bijwerken vanuit AX25Chat dezelfde taal als in AX25Chat | ☐ |
| N13 | Android-app in drie talen | App (testversie) openen op een telefoon in het Nederlands; daarna *Instellingen → Taal* op English en Deutsch, een bericht sturen, een gesprek openen, de vaste melding bekijken | App start Nederlands; elke keuze werkt meteen en blijft na sluiten bewaard; geen Nederlandse resten, behalve in Kaart en BBS als de Pi of PC op NL staat | ☐ |
