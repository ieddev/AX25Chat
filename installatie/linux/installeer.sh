#!/bin/bash
# =============================================================================
#  AX25Chat - installeren en bijwerken op een gewone Linux-PC of laptop (zonder Pi)
#
#  Debian, Ubuntu, Linux Mint en dergelijke (apt). Als gewone gebruiker, niet met sudo:
#
#     bash <(curl -sL https://raw.githubusercontent.com/ieddev/AX25Chat/main/installatie/linux/installeer.sh)
#
#  Nog een keer draaien = bijwerken. Je instellingen (~/.local/share/ax25chat) blijven bewaard.
#  Daarna staat AX25Chat in het menu van je bureaublad, of start je het met:  ax25chat
# =============================================================================
set -e
REPO="https://github.com/ieddev/AX25Chat"
DOEL="$HOME/AX25Chat"
BIN="$HOME/.local/bin"
MENU="$HOME/.local/share/applications"

rood()  { printf '\033[1;31m%s\033[0m\n' "$*"; }
groen() { printf '\033[1;32m%s\033[0m\n' "$*"; }
stap()  { printf '\n\033[1;34m== %s\033[0m\n' "$*"; }

# De taal volgt dezelfde regels als AX25Chat zelf (ax25chat_taal.py): eerst de gekozen taal; wie AX25Chat al gebruikte
# houdt Nederlands; anders de taal van het systeem, en Engels als dat geen Nederlands of Duits is.
kies_taal() {
  local map="${AX25CHAT_MAP:-$HOME/.local/share/ax25chat}" taal="${AX25CHAT_TAAL:-}"
  [ -n "$taal" ] || taal="$(sed -n 's/.*"taal": *"\([a-z]*\)".*/\1/p' "$map/taal.json" 2>/dev/null || true)"
  if [ -z "$taal" ] && [ -f "$map/station.json" ]; then taal=nl; fi
  [ -n "$taal" ] || taal="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"
  case "$taal" in nl*) echo nl ;; de*) echo de ;; *) echo en ;; esac
}
AX25CHAT_TAAL="$(kies_taal)"

# Alle meldingen in de taal van AX25Chat:  t "Nederlands" "English" "Deutsch"
t() { case "$AX25CHAT_TAAL" in en) printf '%s' "$2" ;; de) printf '%s' "$3" ;; *) printf '%s' "$1" ;; esac; }

[ "$(id -u)" = "0" ] && { rood "$(t "Start dit NIET met sudo, maar als gewone gebruiker." \
  "Do NOT run this with sudo, but as a normal user." \
  "Starte das NICHT mit sudo, sondern als normaler Benutzer.")"; exit 1; }
command -v apt-get >/dev/null 2>&1 || { rood "$(t \
  "Dit script is voor Debian/Ubuntu (apt). Zie docs/PROCEDURE.md voor andere systemen." \
  "This script is for Debian/Ubuntu (apt). See docs/PROCEDURE.md for other systems (in Dutch)." \
  "Dieses Skript ist für Debian/Ubuntu (apt). Für andere Systeme siehe docs/PROCEDURE.md (Niederländisch).")"; exit 1; }

stap "$(t "Pakketten installeren (vraagt om je wachtwoord)" "Installing packages (asks for your password)" \
  "Pakete installieren (fragt nach deinem Passwort)")"
sudo apt-get update -qq
sudo apt-get install -y -qq git python3 direwolf libhamlib-utils alsa-utils
# Het eigen venster (pywebview met GTK-WebKit). Lukt dat niet, dan opent AX25Chat in de browser.
VENSTER=1
if ! sudo apt-get install -y -qq python3-webview python3-gi gir1.2-webkit2-4.1 2>/dev/null; then
  if ! sudo apt-get install -y -qq python3-webview python3-gi gir1.2-webkit2-4.0 2>/dev/null; then
    VENSTER=0
    rood "   $(t "pywebview niet gevonden: AX25Chat opent straks in de browser in plaats van in een eigen venster." \
      "pywebview not found: AX25Chat will open in the browser instead of in its own window." \
      "pywebview nicht gefunden: AX25Chat öffnet sich im Browser statt in einem eigenen Fenster.")"
  fi
fi

# Direwolf van het pakket niet automatisch laten starten: AX25Chat start zijn eigen Direwolf
sudo systemctl disable -q --now direwolf 2>/dev/null || true

stap "$(t "Toegang tot de USB-poorten en de geluidskaart" "Access to the USB ports and the sound card" \
  "Zugriff auf die USB-Anschlüsse und die Soundkarte")"
NIEUW_GROEP=0
for g in dialout audio; do
  if ! id -nG "$USER" | grep -qw "$g"; then sudo usermod -aG "$g" "$USER"; NIEUW_GROEP=1; fi
done

stap "$(t "AX25Chat ophalen van GitHub naar $DOEL" "Fetching AX25Chat from GitHub into $DOEL" \
  "AX25Chat von GitHub nach $DOEL holen")"
if [ -d "$DOEL/.git" ]; then
  git -C "$DOEL" fetch -q origin main && git -C "$DOEL" reset -q --hard origin/main
else
  git clone -q "$REPO" "$DOEL"
fi
echo "   $(t versie version Version): $(git -C "$DOEL" log -1 --format='%h %cd' --date=format:'%Y-%m-%d %H:%M')"
mkdir -p "$HOME/.local/share/ax25chat"
git -C "$DOEL" log -1 --format="%h %cd" --date=format:"%Y-%m-%d" > "$HOME/.local/share/ax25chat/versie.txt"

stap "$(t "Snelkoppeling in het menu en de opdracht 'ax25chat'" "Menu shortcut and the command 'ax25chat'" \
  "Menüeintrag und der Befehl 'ax25chat'")"
mkdir -p "$BIN" "$MENU"
cat > "$BIN/ax25chat" <<SCRIPT
#!/bin/sh
exec python3 "$DOEL/pc/ax25chat_venster.py" "\$@"
SCRIPT
chmod +x "$BIN/ax25chat"
cat > "$MENU/ax25chat.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=AX25Chat
Comment=Packet radio chat, BBS and APRS via Direwolf
Comment[nl]=Packet-radio chat, BBS en APRS via Direwolf
Comment[de]=Packet-Radio-Chat, BBS und APRS über Direwolf
Exec=python3 "$DOEL/pc/ax25chat_venster.py"
Icon=$DOEL/pc/ax25chat.svg
Terminal=false
Categories=HamRadio;Network;Chat;
DESKTOP
update-desktop-database "$MENU" 2>/dev/null || true

groen ""
groen "$(t "AX25Chat is geïnstalleerd." "AX25Chat has been installed." "AX25Chat ist installiert.")"
echo "   $(t "Starten: AX25Chat in het menu, of typ  ax25chat" "To start: AX25Chat in the menu, or type  ax25chat" \
  "Starten: AX25Chat im Menü, oder tippe  ax25chat")"
[ "$VENSTER" = "0" ] && echo "   ($(t "opent in de browser" "opens in the browser" "öffnet im Browser"): http://localhost:8080)"
[ "$NIEUW_GROEP" = "1" ] && rood "   $(t \
  "Log één keer uit en weer in (of herstart), anders ziet AX25Chat de USB-poorten en geluidskaart niet." \
  "Log out and back in once (or reboot), otherwise AX25Chat cannot see the USB ports and the sound card." \
  "Melde dich einmal ab und wieder an (oder starte neu), sonst sieht AX25Chat die USB-Anschlüsse und die Soundkarte nicht.")"
echo "   $(t "Uitleg: $DOEL/docs/PROCEDURE.md, deel 'AX25Chat op een PC'." \
  "Manual: $DOEL/docs/PROCEDURE.md (in Dutch)." "Anleitung: $DOEL/docs/PROCEDURE.md (Niederländisch).")"
