#!/usr/bin/env bash
# نصب پلتفرم روی یک VPS اوبونتو/دبیان.
#   sudo bash deploy/install-vps.sh
# توکن و آیدی را در .env بگذارید؛ هیچ‌چیز به‌صورت آرگومان پاس نمی‌شود.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

say() { printf '\n\033[1;36m— %s\033[0m\n' "$*"; }
die() { printf '\033[1;31m✗ %s\033[0m\n' "$*" >&2; exit 1; }

[[ $EUID -eq 0 ]] || die "این اسکریپت باید با sudo اجرا شود."
command -v apt-get >/dev/null || die "فقط روی اوبونتو/دبیان تست شده است."

[[ -f .env ]] || die "فایل .env پیدا نشد. از .env.example کپی و BOT_TOKEN/OWNER_ID/SECRET_KEY/PLATFORM_DOMAIN را پر کنید."

env_get() { grep -E "^$1=" .env 2>/dev/null | head -1 | cut -d= -f2- || true; }
env_set() {
  if grep -qE "^$1=" .env; then
    sed -i "s|^$1=.*|$1=$2|" .env
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}

say "بررسی تنظیمات"
[[ -n "$(env_get BOT_TOKEN)" ]] || die "BOT_TOKEN در .env خالی است."
[[ -n "$(env_get OWNER_ID)" ]] || die "OWNER_ID در .env خالی است."
domain="$(env_get PLATFORM_DOMAIN)"
[[ -n "$domain" && "$domain" != "example.com" ]] || die "PLATFORM_DOMAIN را در .env تنظیم کنید (مثلاً bots.example.com)."

if [[ -z "$(env_get SECRET_KEY)" ]]; then
  env_set SECRET_KEY "$(openssl rand -hex 32)"
  say "SECRET_KEY ساخته شد (بکاپ بگیرید: توکن‌های رمزنگاری‌شده به آن وابسته‌اند)"
fi

if [[ -z "$(env_get POSTGRES_PASSWORD)" || "$(env_get POSTGRES_PASSWORD)" == "change-me" ]]; then
  env_set POSTGRES_PASSWORD "$(openssl rand -hex 16)"
  say "POSTGRES_PASSWORD ساخته شد"
fi

[[ -n "$(env_get ACME_EMAIL)" ]] || env_set ACME_EMAIL "admin@${domain#*.}"
env_set DEPLOY_MODE docker
[[ -n "$(env_get DEPLOY_ROOT)" ]] || env_set DEPLOY_ROOT /srv/faoxima-bots
[[ -n "$(env_get TRAEFIK_NETWORK)" ]] || env_set TRAEFIK_NETWORK fxweb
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

say "آماده‌سازی شبکه و مسیرها"
network="$(env_get TRAEFIK_NETWORK)"
deploy_root="$(env_get DEPLOY_ROOT)"
docker network inspect "$network" >/dev/null 2>&1 || docker network create "$network"
mkdir -p "$deploy_root"

say "بالا آوردن سرویس‌ها"
compose=(docker compose -f deploy/platform/docker-compose.yml)
"${compose[@]}" up -d --build
"${compose[@]}" ps

say "بررسی سلامت"
ok=0
for _ in $(seq 1 30); do
  if "${compose[@]}" logs --tail=50 bot 2>/dev/null | grep -qE "is up|BOT_TOKEN تنظیم نشده"; then ok=1; break; fi
  sleep 2
done
if "${compose[@]}" logs --tail=100 bot 2>/dev/null | grep -q "BOT_TOKEN تنظیم نشده"; then
  die "ربات بالا نیامد: BOT_TOKEN خالی است."
fi
[[ $ok -eq 1 ]] && say "ربات بالا آمد (@$(grep -o '@[A-Za-z0-9_]*_bot' <<<"$("${compose[@]}" logs --tail=200 bot 2>/dev/null)" | tail -1 | tr -d '@'))" \
  || say "ربات هنوز لاگ موفقیت نداده؛ با دستور زیر تماشا کنید"

cat <<EOF

— نصب تمام شد.
  لاگ:    docker compose -f deploy/platform/docker-compose.yml logs -f bot
  ری‌استارت: docker compose -f deploy/platform/docker-compose.yml restart bot
  آپدیت:  git pull && docker compose -f deploy/platform/docker-compose.yml up -d --build

  یادآوری DNS: رکورد A دامنه و رکورد A با wildcard (*.${domain}) به IP همین سرور اشاره کند،
  وگرنه Traefik برای ربات‌های کاربران گواهی SSL نمی‌گیرد.
EOF
