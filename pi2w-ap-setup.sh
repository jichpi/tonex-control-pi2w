#!/bin/bash
# AP Wi-Fi "Pi2w-Tonex" sur uap0 + partage vers wlan0 (client Bbox)
set -e

CONF=/etc/hostapd/hostapd-uap0.conf

# Mot de passe du hotspot :
# 1. variable d'environnement TONEX_AP_PASS si définie
# 2. sinon question interactive (8 caractères minimum)
# 3. sinon mot de passe par défaut
DEFAULT_PASS="tonex2026"
AP_PASS="${TONEX_AP_PASS:-}"
if [ -z "$AP_PASS" ] && [ -t 0 ]; then
  read -r -s -p "Mot de passe Wi-Fi du hotspot Pi2w-Tonex [défaut : $DEFAULT_PASS] : " AP_PASS
  echo
fi
AP_PASS="${AP_PASS:-$DEFAULT_PASS}"
if [ "${#AP_PASS}" -lt 8 ]; then
  echo "Erreur : le mot de passe Wi-Fi doit faire au moins 8 caractères." >&2
  exit 1
fi

cat > $CONF <<EOF
interface=uap0
driver=nl80211
ssid=Pi2w-Tonex
hw_mode=g
wmm_enabled=0
macaddr_acl=0
auth_algs=1
wpa=2
wpa_passphrase=$AP_PASS
wpa_key_mgmt=WPA-PSK
rsn_pairwise=CCMP
EOF
chmod 600 $CONF

# Canal = canal courant du lien wlan0 (AP obligé même canal en mode concurrent)
CH=$(/usr/sbin/iw dev wlan0 link | grep -oP 'freq:\s*\K\d+' | head -1)
case $CH in 2412) C=1;; 2417) C=2;; 2422) C=3;; 2427) C=4;; 2432) C=5;; 2437) C=6;; 2442) C=7;; 2447) C=8;; 2452) C=9;; 2457) C=10;; 2462) C=11;; *) C=1;; esac
grep -q "^channel=" $CONF || echo "channel=$C" >> $CONF

# uap0 interface
/usr/sbin/iw dev wlan0 interface add uap0 type __ap 2>/dev/null || true

# DHCP sur uap0
apt-get install -y -qq dnsmasq >/dev/null 2>&1 || true
cat > /etc/dnsmasq-uap0.conf <<'EOF'
interface=uap0
bind-interfaces
dhcp-range=192.168.54.10,192.168.54.60,12h
address=/#/192.168.54.1
EOF

cat > /etc/systemd/system/pi2w-ap.service <<EOF
[Unit]
Description=AP WiFi Pi2w-Tonex (uap0)
After=network.target

[Service]
Type=forking
ExecStartPre=/usr/sbin/iw dev wlan0 interface add uap0 type __ap
ExecStartPre=/usr/sbin/ip addr add 192.168.54.1/24 dev uap0
ExecStartPre=/usr/sbin/dnsmasq -C /etc/dnsmasq-uap0.conf -x /run/dnsmasq-uap0.pid
ExecStart=/usr/sbin/hostapd -B $CONF
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now pi2w-ap.service 2>&1
sleep 3
/usr/sbin/iw dev | grep -A2 uap0
ip addr show uap0 | grep inet
