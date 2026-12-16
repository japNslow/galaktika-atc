#!/usr/bin/env bash
# Установка «умирающей АТС» в WSL2 (Ubuntu/Debian) или обычный Debian/Ubuntu.
# Запуск: sudo bash install-wsl.sh
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "[*] Проект: $PROJECT_DIR"

if [ "$(id -u)" -ne 0 ]; then
  echo "Запустите через sudo: sudo bash install-wsl.sh"
  exit 1
fi

echo "[*] Устанавливаю пакеты (asterisk, ffmpeg, numpy)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq asterisk asterisk-core-sounds-ru-wav ffmpeg python3 python3-numpy

echo "[*] Копирую конфиги Asterisk в /etc/asterisk/..."
mkdir -p /etc/asterisk
for f in asterisk/*.conf; do
  cp "$f" "/etc/asterisk/$(basename "$f")"
done
sed -i "s#@PROJECT_DIR@#$PROJECT_DIR#g" /etc/asterisk/extensions.conf

echo "[*] Копирую звуки в /var/lib/asterisk/sounds/galaktika/..."
SOUNDS=/var/lib/asterisk/sounds/galaktika
mkdir -p "$SOUNDS"
cp -f audio/prompts/*.wav "$SOUNDS"/ 2>/dev/null || true
cp -f audio/sfx/*.wav "$SOUNDS"/ 2>/dev/null || true
chown -R asterisk:asterisk /var/lib/asterisk/sounds/galaktika /etc/asterisk 2>/dev/null || true
chmod -R a+rX /var/lib/asterisk/sounds/galaktika

echo "[*] Перезапускаю Asterisk..."
if command -v systemctl >/dev/null 2>&1 && systemctl list-unit-files 2>/dev/null | grep -q '^asterisk'; then
  systemctl enable asterisk >/dev/null 2>&1 || true
  systemctl restart asterisk || true
else
  echo "    systemd недоступен — запустите вручную в отдельном окне: sudo asterisk -f -vvv"
fi

cat <<'EOT'

Готово! Что проверить:
  sudo asterisk -rx 'pjsip show endpoints'      # должны быть 1001..1003
  sudo asterisk -rx 'pjsip show transports'     # transport-udp 0.0.0.0:5060

Телефон (Linphone) в той же сети:
  Домен/сервер: <LAN-IP компьютера с WSL>  (порт 5060 не обязателен)
  Логин: 1001   Пароль: galaktika1001   Транспорт: UDP
  Кодеки: PCMU/ulaw первым; DTMF: Auto/RFC2833

Windows Firewall (PowerShell от админа), если телефон не видит сервер:
  New-NetFirewallRule -DisplayName "Asterisk SIP/RTP" -Direction Inbound -Protocol UDP -LocalPort 5060,10000-10100 -Action Allow

Для WSL2 включите mirrored networking в C:\Users\<user>\.wslconfig:
  [wsl2]
  networkingMode=mirrored
затем: wsl --shutdown  (и заново откройте Ubuntu)

Номера для набора: 79273840910, 79273840911, 74954916712, 79231509081, 100
EOT
