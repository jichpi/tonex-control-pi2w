#!/bin/bash
# Bascule auto concert — version robuste (v2)
LOG=/tmp/concert-watch.log
echo "$(date) start" >> $LOG
# Attendre que NM stabilise (max 2 min)
for i in $(seq 1 24); do
  sleep 5
  if /usr/sbin/iw dev wlan0 link 2>/dev/null | grep -q "Bbox-368D8792"; then
    echo "$(date) bbox ok" >> $LOG; exit 0
  fi
done
# Pas de Bbox → hotspot concert (idempotent)
if ! nmcli -t -f NAME,DEVICE,STATE con show | grep -q "Pi2w-Tonex:wlan0:activated"; then
  echo "$(date) → hotspot" >> $LOG
  nmcli con up Pi2w-Tonex >> $LOG 2>&1
fi
