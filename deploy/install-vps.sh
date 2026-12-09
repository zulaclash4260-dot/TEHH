#!/usr/bin/env bash
# نصب پلتفرم روی یک VPS اوبونتو/دبیان.
#   sudo bash deploy/install-vps.sh
# توکن و آیدی را در .env بگذارید؛ هیچ‌چیز به‌صورت آرگومان پاس نمی‌شود.
#
# دو حالت پشتیبانی می‌شود:
#   ۱) دامنه دارد:  PLATFORM_DOMAIN=bots.example.com  (SSL خودکار با Traefik)
#   ۲) دامنه ندارد: PLATFORM_DOMAIN خالی و PLATFORM_IP=1.2.3.4
#      (هر ربات روی http://IP:PORT اختصاصی خودش بالا می‌آید)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

say() { printf '\n\033[1;36m— %s\033[0m\n' "$*"; }
die() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "این اسکریپت باید با sudo اجرا شود."
command -v apt-get >/dev/null || die "فقط روی اوبونتو/دبیان تست شده است."

[[ -f .env ]] || die "فایل .env پیدا نشد. از .env.example کپی و BOT_TOKEN/OWNER_ID را پر کنید؛ دامنه یا IP هم لازم است."

env_get() { grep -E "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2- || true; }
env_set() {
  local key="$1" value="$2" escaped
  escaped="${value//&/\\&}"
  if grep -qE "^$key=" .env; then
    sed -i "s|^$key=.*|$key=${escaped}|" .env
  else
    printf '%s=%s\n' "$key" "$value" >> .env
  fi
}

is_ip() { [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; }

detect_ip() {
  local ip=""
  ip="$(curl -fsS --max-time 6 https://api.ipify.org 2>/dev/null || true)"
  if [[ -z "$ip" ]]; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
  fi
  printf '%s' "$ip"
}

say "بررسی تنظیمات"
[[ -n "$(env_get BOT_TOKEN)" ]] || die "BOT_TOKEN در .env خالی است."
[[ -n "$(env_get OWNER_ID)" ]] || die "OWNER_ID در .env خالی است."

domain="$(env_get PLATFORM_DOMAIN)"
ip="$(env_get PLATFORM_IP)"

# اگر به‌جای دامنه، IP در PLATFORM_DOMAIN گذاشته شده باشد، همان را به IP منتقل می‌کنیم
if is_ip "$domain"; then
  if [[ -z "$ip" ]]; then
    env_set PLATFORM_IP "$domain"
    ip="$domain"
  fi
  env_set PLATFORM_DOMAIN ""
  domain=""
fi
if [[ "$domain" == "example.com" ]]; then
  env_set PLATFORM_DOMAIN ""
  domain=""
fi

tls=1
if [[ -z "$domain" ]]; then
  tls=0
  if [[ -z "$ip" ]]; then
    ip="$(detect_ip)"
    is_ip "$ip" || die "PLATFORM_IP خالی است و IP سرور هم پیدا نشد؛ PLATFORM_IP را در .env بگذارید."
    env_set PLATFORM_IP "$ip"
    say "PLATFORM_IP روی $ip تنظیم شد"
  fi
  is_ip "$ip" || die "PLATFORM_IP باید یک آی‌پی معتبر باشد (مقدار فعلی: $ip)."
  say "حالت بدون دامنه: ربات‌ها با http://${ip}:PORT سرو می‌شوند"
else
  say "حالت دامنه: https://<username>.${domain}"
fi

if [[ -z "$(env_get SECRET_KEY)" ]]; then
  env_set SECRET_KEY "$(openssl rand -hex 32)"
  say "SECRET_KEY ساخته شد (بکاپ بگیرید: توکن‌های رمزنگاری‌شده به آن وابسته‌اند)"
fi

if [[ -z "$(env_get POSTGRES_PASSWORD)" || "$(env_get POSTGRES_PASSWORD)" == "change-me" ]]; then
  env_set POSTGRES_PASSWORD "$(openssl rand -hex 16)"
  say "POSTGRES_PASSWORD ساخته شد"
fi

if [[ $tls -eq 1 ]]; then
  [[ -n "$(env_get ACME_EMAIL)" ]] || env_set ACME_EMAIL "admin@${domain#*.}"
fi
env_set DEPLOY_MODE docker
[[ -n "$(env_get DEPLOY_ROOT)" ]] || env_set DEPLOY_ROOT /srv/faoxima-bots
[[ -n "$(env_get TRAEFIK_NETWORK)" ]] || env_set TRAEFIK_NETWORK fxweb
[[ -n "$(env_get HTTP_PORT_BASE)" ]] || env_set HTTP_PORT_BASE 18000
chmod 600 .env

say "نصب پیش‌نیازها"
apt-get update -qq
apt-get install -y -qq ca-certificates curl git openssl >/dev/null

if ! command -v docker >/dev/null; then
  say "نصب Docker"
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
  sh /tmp/get-docker.sh >/dev/null
fi
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 پیدا نشد."

say "رفع DNS داکر (در صورت نیاز)"
# روی بعضی VPSها /etc/resolv.conf به استاب محلی systemd-resolved (127.0.0.53)
# اشاره میکند که از درون کانتینرهای بیلد در دسترس نیست و بیلد با
# «Temporary failure resolving 'deb.debian.org'» شکست میخورد.
if ! getent hosts deb.debian.org >/dev/null 2>&1; then
  if grep -qE 'nameserver[[:space:]]+127\.' /etc/resolv.conf; then
    # اگر resolv.conf سیم‌لینک استاب systemd-resolved است، با نوشتن روی آن بازنویسی می‌شود؛
    # پس اول بکاپ می‌گیریم و سیم‌لینک را برمی‌داریم.
    if [[ -f /etc/resolv.conf.fxbackup ]]; then :; elif [[ -L /etc/resolv.conf ]]; then
      cp "$(readlink -f /etc/resolv.conf)" /etc/resolv.conf.fxbackup 2>/dev/null || true
      rm -f /etc/resolv.conf
    else
      cp /etc/resolv.conf /etc/resolv.conf.fxbackup
    fi
    printf 'nameserver 8.8.8.8\nnameserver 1.1.1.1\n' > /etc/resolv.conf
    say "resolv.conf اصلاح شد (بکاپ: /etc/resolv.conf.fxbackup)"
  fi
fi
# DNS مستقیم برای داکر؛ هم بیلدها و هم ربات‌های کاربران از آن استفاده میکنند
daemon_json=/etc/docker/daemon.json
if [[ ! -f $daemon_json ]]; then
  printf '{\n  "dns": ["8.8.8.8", "1.1.1.1"]\n}\n' > "$daemon_json"
  systemctl restart docker 2>/dev/null || service docker restart || true
  say "daemon.json با DNS عمومی ساخته شد و داکر ری‌استارت شد"
elif ! grep -q '"dns"' "$daemon_json"; then
  if command -v python3 >/dev/null; then
    python3 - "$daemon_json" <<'PY'
import json, sys
p = sys.argv[1]
with open(p) as f: d = json.load(f)
d["dns"] = ["8.8.8.8", "1.1.1.1"]
with open(p, "w") as f: json.dump(d, f, indent=2)
PY
    systemctl restart docker 2>/dev/null || service docker restart || true
    say "dns به daemon.json اضافه شد و داکر ری‌استارت شد"
  fi
fi
getent hosts deb.debian.org >/dev/null 2>&1 || die "DNS سرور کار نمیکند؛ رزولور سرور را بررسی کنید (nameserver 8.8.8.8 در /etc/resolv.conf)."

say "آماده‌سازی شبکه و مسیرها"
network="$(env_get TRAEFIK_NETWORK)"
deploy_root="$(env_get DEPLOY_ROOT)"
docker network inspect "$network" >/dev/null 2>&1 || docker network create "$network" >/dev/null
mkdir -p "$deploy_root"
# compose فایل .env را از پوشهٔ خودِ compose می‌خواند؛ این لینک آن را به .env ریشه وصل می‌کند
ln -sfn ../../.env deploy/platform/.env

say "بالا آوردن سرویس‌ها"
compose=(docker compose --env-file .env -f deploy/platform/docker-compose.yml)
extra=()
if [[ $tls -eq 1 ]]; then
  extra=(--profile domain)
fi
"${compose[@]}" "${extra[@]}" up -d --build || {
  say "بیلد/بالا آوردن شکست خورد؛ تلاش دوباره با پاک‌سازی کش بیلد"
  "${compose[@]}" "${extra[@]}" build --no-cache bot || die "بیلد ایمیج شکست خورد. اگر خطای «Temporary failure resolving» بود، DNS سرور را بررسی کنید (بکاپ: /etc/resolv.conf.fxbackup)."
  "${compose[@]}" "${extra[@]}" up -d
}
"${compose[@]}" ps

say "بررسی سلامت"
ok=0
for _ in $(seq 1 30); do
  if "${compose[@]}" logs --tail=200 bot 2>/dev/null | grep -qE "is up|BOT_TOKEN تنظیم نشده"; then ok=1; break; fi
  sleep 2
done
if "${compose[@]}" logs --tail=200 bot 2>/dev/null | grep -q "BOT_TOKEN تنظیم نشده"; then
  die "ربات بالا نیامد: BOT_TOKEN خالی است."
fi
if [[ $ok -eq 1 ]]; then
  botname="$("${compose[@]}" logs --tail=200 bot 2>/dev/null | grep -o '@[A-Za-z0-9_]\{4,\}' | tail -1 | tr -d '@')"
  if [[ -n "$botname" ]]; then
    say "ربات بالا آمد (@$botname)"
  else
    say "ربات بالا آمد"
  fi
else
  say "ربات لاگ موفقیت نداد؛ وضعیت و آخرین خطاها:"
  "${compose[@]}" ps || true
  bot_status="$("${compose[@]}" ps --format '{{.Status}}' bot 2>/dev/null || true)"
  if [[ "$bot_status" == *Restarting* || "$bot_status" == *Exited* ]]; then
    say "کانتینر ربات پایدار نیست (Status: ${bot_status:-نامشخص})"
  fi
  "${compose[@]}" logs --tail=25 bot 2>/dev/null || true
  say "اگر «Network is unreachable» یا «Connection failed» دیدید، کانتینر به تلگرام نمی‌رسد:"
  say "  DNS داکر (/etc/docker/daemon.json) و اجازهٔ خروج به 149.154.160.0/20 روی پورت 443 را بررسی کنید."
fi

port_base="$(env_get HTTP_PORT_BASE)"

cat <<EOF

— نصب تمام شد.
  لاگ:      docker compose --env-file .env -f deploy/platform/docker-compose.yml logs -f bot
  ری‌استارت: docker compose --env-file .env -f deploy/platform/docker-compose.yml restart bot
  آپدیت:    git pull && sudo bash deploy/install-vps.sh
EOF

if [[ $tls -eq 1 ]]; then
  cat <<EOF

  یادآوری DNS: رکورد A دامنه و رکورد wildcard (*.${domain}) به IP همین سرور اشاره کند،
  وگرنه Traefik برای ربات‌های کاربران گواهی SSL نمی‌گیرد.
EOF
else
  port_range="${port_base}:$((port_base + 100))/tcp"
  if command -v ufw >/dev/null; then
    fw_hint="ufw allow ${port_range}"
  elif command -v firewall-cmd >/dev/null; then
    fw_hint="firewall-cmd --permanent --add-port=${port_base}-$((port_base + 100))/tcp && firewall-cmd --reload"
  else
    fw_hint="iptables -I INPUT -p tcp --dport ${port_base}:$((port_base + 100)) -j ACCEPT
    (برای ماندگاری: netfilter-persistent save — یا قانون معادل در nftables)"
  fi
  cat <<EOF

  حالت بدون دامنه فعال است:
    ربات اصلی از طریق Telegram (polling) کار می‌کند و به پورت عمومی نیاز ندارد.
    هر ربات کاربر روی http://${ip}:PORT (از پورت ${port_base} به بالا) بالا می‌آید.
  این پورت‌ها باید در فایروال باز شوند:
    ${fw_hint}
    (در پنل‌های ابری هم Security Group / Firewall همین بازه را باز کند)
EOF
fi
