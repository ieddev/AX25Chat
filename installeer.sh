#!/bin/bash
# =============================================================================
#  AX25Chat - installatie en bijwerken op een Raspberry Pi (Zero 2W of 4)
#
#  Op een verse Pi met Raspberry Pi OS Lite (64-bit), internet via wifi of kabel:
#
#     bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installeer.sh)
#
#  Nog een keer draaien = bijwerken (instellingen blijven bewaard).
#  Opnieuw alle vragen beantwoorden:   ... installeer.sh --opnieuw
#
#  De opzet komt uit Noodnet (github.com/ieddev/noodnet).
# =============================================================================
set -e
REPO="https://github.com/ieddev/AX25Chat"
RAW="https://raw.githubusercontent.com/ieddev/AX25Chat/main"
BRON="$HOME/ax25chat-bron"
DOEL="$HOME/ax25chat"
GEBRUIKER="$(id -un)"

rood()  { printf '\033[1;31m%s\033[0m\n' "$*"; }
groen() { printf '\033[1;32m%s\033[0m\n' "$*"; }
stap()  { printf '\n\033[1;34m== %s\033[0m\n' "$*"; }

# Alle meldingen in de taal van AX25Chat:  t "Nederlands" "English" "Deutsch"
t() { case "$AX25CHAT_TAAL" in en) printf '%s' "$2" ;; de) printf '%s' "$3" ;; *) printf '%s' "$1" ;; esac; }

OPNIEUW=0; [ "$1" = "--opnieuw" ] && OPNIEUW=1
# De taal. Een verse Pi staat meestal op Engels, ook bij wie Nederlands wil: daarom vragen, en niet raden. Bij bijwerken
# geldt de taal die in AX25Chat gekozen is (taal.json); zonder keuze is dat Nederlands, net als in ax25chat_taal.py.
if [ -z "$AX25CHAT_TAAL" ]; then
  AX25CHAT_TAAL="$(sed -n 's/.*"taal": *"\([a-z]*\)".*/\1/p' "$DOEL/taal.json" 2>/dev/null || true)"
  if [ ! -f "$DOEL/station.json" ] || [ "$OPNIEUW" = "1" ]; then
    case "$AX25CHAT_TAAL" in en) STD=2 ;; de) STD=3 ;; *) STD=1 ;; esac
    echo
    echo "   1 = Nederlands   2 = English   3 = Deutsch"
    while true; do
      read -r -p "   Taal / Language / Sprache [$STD]: " KEUS
      case "${KEUS:-$STD}" in 1) AX25CHAT_TAAL=nl ;; 2) AX25CHAT_TAAL=en ;; 3) AX25CHAT_TAAL=de ;; *) continue ;; esac
      break
    done
    TAAL_GEKOZEN=1
  fi
fi
export AX25CHAT_TAAL="${AX25CHAT_TAAL:-nl}" TAAL_GEKOZEN="${TAAL_GEKOZEN:-0}"

# ---------------------------------------------------------------------------
# 0. Bootstrap: haal de nieuwste versie van GitHub en start die
# ---------------------------------------------------------------------------
if [ "${AX25CHAT_UIT_BRON:-0}" != "1" ]; then
  [ "$(id -u)" = "0" ] && { rood "$(t "Start dit NIET met sudo, maar als gewone gebruiker." \
    "Do NOT run this with sudo, but as a normal user." \
    "Starte das NICHT mit sudo, sondern als normaler Benutzer.")"; exit 1; }
  stap "$(t "AX25Chat ophalen van GitHub" "Fetching AX25Chat from GitHub" "AX25Chat von GitHub holen")"
  if ! command -v git >/dev/null 2>&1; then sudo apt-get update -qq && sudo apt-get install -y -qq git; fi
  if [ -d "$BRON/.git" ]; then
    git -C "$BRON" fetch -q origin main && git -C "$BRON" reset -q --hard origin/main
  else
    git clone -q "$REPO" "$BRON"
  fi
  echo "   $(t versie version Version): $(git -C "$BRON" log -1 --format='%h %cd' --date=format:'%Y-%m-%d %H:%M')"
  AX25CHAT_UIT_BRON=1 exec bash "$BRON/installeer.sh" "$@"
fi

# ---------------------------------------------------------------------------
# 1. Vragen (alleen bij de eerste installatie of met --opnieuw)
# ---------------------------------------------------------------------------
mkdir -p "$DOEL"
[ "$TAAL_GEKOZEN" = "1" ] && printf '{"taal": "%s"}' "$AX25CHAT_TAAL" > "$DOEL/taal.json"      # ook voor de webpagina
NIEUW=0
if [ ! -f "$DOEL/station.json" ] || [ "$OPNIEUW" = "1" ]; then
  NIEUW=1
  clear || true
  cat <<TXT
 ===========================================================
   AX25Chat - $(t installatie installation Installation)
 ===========================================================
TXT
  while true; do
    read -r -p "   $(t "Je roepnaam met SSID (bijv. PD3PAM-7)" "Your callsign with SSID (e.g. PD3PAM-7)" "Dein Rufzeichen mit SSID (z. B. PD3PAM-7)"): " RN
    RN="$(echo "$RN" | tr '[:lower:]' '[:upper:]' | tr -d ' ')"
    [[ "$RN" =~ ^[A-Z0-9]{3,6}(-([0-9]|1[0-5]))?$ ]] && break
    rood "   $(t "Gebruik je roepnaam, eventueel met streepje-SSID, bijvoorbeeld PD3PAM-7" \
      "Use your callsign, optionally with a dash and SSID, for example PD3PAM-7" \
      "Nimm dein Rufzeichen, eventuell mit Bindestrich und SSID, zum Beispiel PD3PAM-7")"
  done
  echo
  echo "   $(t "De Pi maakt een eigen wifi-hotspot 'AX25Chat-$RN'." "The Pi creates its own Wi-Fi hotspot 'AX25Chat-$RN'." \
    "Der Pi macht einen eigenen WLAN-Hotspot 'AX25Chat-$RN'.")"
  while true; do
    read -r -p "   $(t "Wachtwoord voor die hotspot (min. 8 tekens, Enter = zelf laten kiezen)" \
      "Password for that hotspot (at least 8 characters, Enter = choose one for me)" \
      "Passwort für diesen Hotspot (mindestens 8 Zeichen, Enter = automatisch wählen)"): " HPW
    [ -z "$HPW" ] && HPW="$(tr -dc 'a-hjkmnp-z2-9' </dev/urandom | head -c 10)"
    [ ${#HPW} -ge 8 ] && break
    rood "   $(t "Minstens 8 tekens." "At least 8 characters." "Mindestens 8 Zeichen.")"
  done
  echo "   $(t "Hotspot-wachtwoord: $HPW   (schrijf dit op; staat ook op het tabblad Status)" \
    "Hotspot password: $HPW   (write this down; it is also on the Status tab)" \
    "Hotspot-Passwort: $HPW   (schreib es auf; es steht auch auf dem Tab Status)")"
  python3 - "$DOEL/station.json" "$RN" <<'PY'
import json, os, sys
pad, rn = sys.argv[1], sys.argv[2]
s = {}
if os.path.exists(pad):
    s = json.load(open(pad, encoding="utf-8"))
s.update(roepnaam=rn)
s.setdefault("frequentie", 144900000)
json.dump(s, open(pad, "w", encoding="utf-8"), indent=2)
PY
fi

# ---------------------------------------------------------------------------
# 2. Pakketten
# ---------------------------------------------------------------------------
export DEBIAN_FRONTEND=noninteractive
APT_OPT=(-y -qq -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold)
stap "$(t "Raspberry Pi OS bijwerken (de eerste keer kan dit 10-20 minuten duren)" \
  "Updating Raspberry Pi OS (the first time this can take 10-20 minutes)" \
  "Raspberry Pi OS aktualisieren (beim ersten Mal kann das 10-20 Minuten dauern)")"
sudo apt-get update -qq
sudo -E apt-get full-upgrade "${APT_OPT[@]}"
sudo apt-get autoremove -y -qq || true

stap "$(t "Pakketten installeren" "Installing packages" "Pakete installieren")"
sudo -E apt-get install "${APT_OPT[@]}" git python3 direwolf alsa-utils iw curl hostapd dnsmasq-base rfkill libhamlib-utils
sudo usermod -aG dialout,audio,plugdev,systemd-journal "$GEBRUIKER" || true
# De standaard-dienst van het pakket direwolf niet gebruiken (AX25Chat heeft een eigen)
sudo systemctl disable -q --now direwolf 2>/dev/null || true

# Logboek bewaren tussen herstarts (max. 64 MB): journalctl -b -1
if [ ! -f /etc/systemd/journald.conf.d/ax25chat.conf ]; then
  sudo install -d -m 0755 /etc/systemd/journald.conf.d
  printf '[Journal]\nStorage=persistent\nSystemMaxUse=64M\n' | sudo tee /etc/systemd/journald.conf.d/ax25chat.conf >/dev/null
  sudo install -d -m 2755 -g systemd-journal /var/log/journal
  sudo systemctl restart systemd-journald || true
fi

# ---------------------------------------------------------------------------
# 3. Programma's kopiëren (instellingen en gegevens blijven staan)
# ---------------------------------------------------------------------------
stap "$(t "AX25Chat-programma's naar $DOEL" "AX25Chat programs to $DOEL" "AX25Chat-Programme nach $DOEL")"
cp "$BRON"/gemeenschappelijk/*.py "$BRON"/gemeenschappelijk/*.sh "$DOEL"/
cp "$BRON"/chat/*.py "$DOEL"/
cp "$BRON"/gemeenschappelijk/setprofielen-meegeleverd.json "$DOEL"/      # setprofielen zonder internet
cp "$BRON"/gemeenschappelijk/rigready-kopie.json "$DOEL"/      # welke versie van de zoekcode uit RigReady
mkdir -p "$DOEL/taal" && cp "$BRON"/gemeenschappelijk/taal/*.json "$DOEL/taal/"   # vertalingen (Engels, Duits)
mkdir -p "$DOEL/leaflet" && cp "$BRON"/gemeenschappelijk/leaflet/* "$DOEL/leaflet/"   # kaart (tabblad Kaart)
chmod +x "$DOEL"/*.sh
git -C "$BRON" log -1 --format='%h %cd' --date=format:'%Y-%m-%d' > "$DOEL/versie.txt"

# Eerste direwolf.conf: de eerste USB-geluidskaart, PTT via VOX. Daarna via Zoek mijn set (tabblad Radio).
if [ ! -f "$DOEL/direwolf.conf" ]; then
  (cd "$DOEL" && python3 -c "
import ax25chat_radio as r, ax25chat_usb as u
k = next((g['kaart'] for g in u.inventaris() if g['kaart']), '')
inst = r.instellingen(); inst.update(geluidskaart=k)
r.maak_direwolf(r.station()['roepnaam'], inst)
print('   direwolf.conf:', k or '?')")
fi

# ---------------------------------------------------------------------------
# 4. Diensten, rechten, wachtwoord
# ---------------------------------------------------------------------------
stap "$(t Diensten Services Dienste)"
plaats() { sed -e "s#@GEBRUIKER@#$GEBRUIKER#g" -e "s#@MAP@#$DOEL#g" "$1" \
             | sudo tee "/etc/systemd/system/$(basename "$1")" >/dev/null; }
for f in "$BRON"/gemeenschappelijk/diensten/*.service "$BRON"/gemeenschappelijk/diensten/*.timer "$BRON"/chat/diensten/*.service; do plaats "$f"; done

# Bijwerken en wifi wisselen vanaf de webpagina: deze scripts draaien als root, dus van root en niet te wijzigen.
# (via een tijdelijke naam + mv: dit script kan zelf het bijwerken uitvoeren dat nu loopt)
sudo install -d -m 0755 /usr/local/lib/ax25chat
for s in ax25chat-bijwerken.sh ax25chat-wifi.sh ax25chat-klok.sh; do
  sudo install -m 0755 -o root -g root "$BRON/gemeenschappelijk/diensten/$s" "/usr/local/lib/ax25chat/.$s.nieuw"
  sudo mv -f "/usr/local/lib/ax25chat/.$s.nieuw" "/usr/local/lib/ax25chat/$s"
done
# tijdelijke sudo-regel van het bijwerken (stroom eraf tijdens bijwerken) wordt bij het opstarten opgeruimd
echo "r /etc/sudoers.d/ax25chat-bijwerken-tijdelijk" | sudo tee /etc/tmpfiles.d/ax25chat-bijwerken.conf >/dev/null

# De webpagina mag deze diensten herstarten (en Direwolf even stoppen voor de luistertest), de Pi uitzetten,
# bijwerken starten, de hotspot tijdelijk uit- en weer aanzetten en de klok gelijkzetten met de telefoon
SC="$(command -v systemctl)"
REGEL="$GEBRUIKER ALL=(root) NOPASSWD: $SC restart ax25chat-rigctld, $SC restart ax25chat-direwolf"
REGEL="$REGEL, $SC stop ax25chat-direwolf, $SC start ax25chat-direwolf, $SC poweroff, $SC reboot"
REGEL="$REGEL, $SC start --no-block ax25chat-bijwerken"
REGEL="$REGEL, $SC start --no-block ax25chat-wifi@thuiswifi, $SC start --no-block ax25chat-wifi@hotspot"
REGEL="$REGEL, /usr/local/lib/ax25chat/ax25chat-klok.sh"
TMP=$(mktemp); echo "$REGEL" > "$TMP"
sudo visudo -cf "$TMP" >/dev/null && sudo install -m 0440 "$TMP" /etc/sudoers.d/ax25chat; rm -f "$TMP"

DIENSTEN="ax25chat-rigctld ax25chat-direwolf ax25chat-web"
sudo systemctl daemon-reload
for d in $DIENSTEN; do sudo systemctl enable -q "$d"; done
sudo systemctl enable -q --now ax25chat-hotspot.timer   # bewaker: hotspot aan als de wifi nergens mee verbonden is

if [ ! -f "$DOEL/web_wachtwoord.json" ]; then
  stap "$(t "Wachtwoord voor de tabbladen Set, Radio en Status (gebruiker: beheer)" \
    "Password for the Transceiver, Radio and Status tabs (user: beheer)" \
    "Passwort für die Tabs Funkgerät, Funk und Status (Benutzer: beheer)")"
  until (cd "$DOEL" && python3 ax25chat_web.py --wachtwoord); do rood "   $(t "Probeer opnieuw." "Try again." "Versuche es noch einmal.")"; done
fi

# Opdracht om later bij te werken
sudo tee /usr/local/bin/ax25chat-bijwerken >/dev/null <<EOB
#!/bin/bash
exec bash <(curl -sL $RAW/installeer.sh) "\$@"
EOB
sudo chmod +x /usr/local/bin/ax25chat-bijwerken

# Opdracht om de offline kaart via ssh te downloaden (zie docs/PROCEDURE.md, Kaart)
sudo tee /usr/local/bin/ax25chat-kaart >/dev/null <<EOB
#!/bin/bash
cd "$DOEL" && exec python3 "$DOEL/ax25chat_kaart.py" "\$@"
EOB
sudo chmod +x /usr/local/bin/ax25chat-kaart

# ---------------------------------------------------------------------------
# 5. Hotspot (als laatste; actief na herstart)
# ---------------------------------------------------------------------------
if [ "$NIEUW" = "1" ] && [ -n "$HPW" ]; then
  stap "Wifi-hotspot"
  bash "$DOEL/hotspot.sh" installeer "AX25Chat-$RN" "$HPW"
else
  stap "Wifi-hotspot"
  bash "$DOEL/hotspot.sh" repareer || rood "   $(t "Hotspot bijwerken mislukt: zie hierboven." "Updating the hotspot failed: see above." "Hotspot aktualisieren fehlgeschlagen: siehe oben.")"
fi

if [ "$NIEUW" = "1" ]; then
  stap "$(t Klaar Done Fertig)"
  groen "   $(t "Herstart nu de Pi" "Now restart the Pi" "Starte den Pi jetzt neu"):  sudo reboot"
  case "$AX25CHAT_TAAL" in
  en) cat <<TXT ;;

   After restarting:
   - connect your phone or laptop to the Wi-Fi network  AX25Chat-$RN  (password: $HPW)
   - open  http://10.42.0.1
   - Transceiver tab (user: beheer): Find my transceiver, then the listening test and the test transmission
   - ssh works through the hotspot:  ssh $GEBRUIKER@10.42.0.1
   Updating: Status tab, button Switch off the hotspot temporarily (the Pi then uses your home Wi-Fi),
   or via ssh:  ax25chat-bijwerken
TXT
  de) cat <<TXT ;;

   Nach dem Neustart:
   - verbinde dein Handy oder deinen Laptop mit dem WLAN  AX25Chat-$RN  (Passwort: $HPW)
   - öffne  http://10.42.0.1
   - Tab Funkgerät (Benutzer: beheer): Mein Funkgerät suchen, dann Hörtest und Testsendung
   - ssh geht über den Hotspot:  ssh $GEBRUIKER@10.42.0.1
   Aktualisieren: Tab Status, Knopf Hotspot vorübergehend ausschalten (der Pi nutzt dann dein WLAN zu Hause),
   oder über ssh:  ax25chat-bijwerken
TXT
  *) cat <<TXT ;;

   Na het opstarten:
   - verbind je telefoon of laptop met wifi  AX25Chat-$RN  (wachtwoord: $HPW)
   - open  http://10.42.0.1
   - tabblad Set (gebruiker: beheer): Zoek mijn set, dan luistertest en testuitzending
   - ssh werkt via de hotspot:  ssh $GEBRUIKER@10.42.0.1
   Bijwerken: tabblad Status, knop Hotspot tijdelijk uitschakelen (de Pi gaat dan via je thuis-wifi),
   of via ssh:  ax25chat-bijwerken
TXT
  esac
else
  stap "$(t "Bijwerken: diensten herstarten" "Updating: restarting services" "Aktualisieren: Dienste neu starten")"
  for d in $DIENSTEN; do sudo systemctl restart "$d" 2>/dev/null || true; done
  V="$(cat "$DOEL/versie.txt")"
  groen "   $(t "Bijgewerkt naar $V. Instellingen zijn bewaard." "Updated to $V. Your settings have been kept." \
    "Aktualisiert auf $V. Deine Einstellungen sind erhalten geblieben.")"
  if [ -f /var/run/reboot-required ]; then
    rood "   $(t "Er is een nieuwe kernel of systeembibliotheek geïnstalleerd: herstart de Pi (sudo reboot)." \
      "A new kernel or system library has been installed: restart the Pi (sudo reboot)." \
      "Ein neuer Kernel oder eine neue Systembibliothek wurde installiert: Starte den Pi neu (sudo reboot).")"
  fi
fi
