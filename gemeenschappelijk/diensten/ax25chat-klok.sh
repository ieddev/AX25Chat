#!/bin/sh
# AX25Chat: klok van de Pi gelijkzetten met de tijd van de telefoon. Draait als root (via sudo vanuit de webserver).
# Alleen als de Pi geen internettijd (NTP) heeft. Argument: seconden sinds 1970 (UTC).
# Uitvoer: "gezet" of "ntp" (dan is er niets veranderd).
case "$1" in
  ''|*[!0-9]*) echo "ongeldige tijd" >&2; exit 2 ;;
esac
if [ "${#1}" -gt 10 ] || [ "$1" -lt 1767225600 ]; then echo "tijd buiten bereik" >&2; exit 2; fi
if [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = "yes" ]; then echo "ntp"; exit 0; fi
date -u -s "@$1" >/dev/null || exit 1
# zodat de Pi na het volgende opstarten niet weer bij de oude tijd begint
if command -v fake-hwclock >/dev/null 2>&1; then fake-hwclock save >/dev/null 2>&1 || true; fi
echo "gezet"
