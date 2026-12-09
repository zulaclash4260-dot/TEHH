# پلتفرم ربات‌ساز تلگرام (Faoxima Bot Hosting)

پلتفرمی که یک ربات تلگرام است: کاربر می‌آید، پلن می‌خرد، توکن ربات خودش را می‌دهد، و پلتفرم برایش یک ربات **فاکسیما** جدا روی سرور بالا می‌آورد — هر کاربر یک دامنه، یک پورت، یک پوشه و یک کانتینر مستقل.

- زبان: Python 3.12 + **Kurigram** (فریم‌ورک MTProto تلگرام)
- دیتابیس: PostgreSQL (یا SQLite برای تست)
- اجرای ربات‌های کاربران: Docker + Traefik (SSL خودکار Let's Encrypt)
- رمزنگاری توکن‌ها: Fernet (کلید `SECRET_KEY`)

---

## ۱. پیش‌نیازها

| مورد | مقدار پیشنهادی |
| --- | --- |
| سرور | Ubuntu 22.04 یا 24.04 (Debian 12 هم کار می‌کند) |
| منابع | ۲ هسته / ۲ گیگ رم / ۲۰ گیگ دیسک (برای چند ربات) |
| دامنه | یک دامنه که DNS آن به IP سرور اشاره کند |
| توکن ربات | از [@BotFather](https://t.me/BotFather) |
| شناسه عددی | آیدی عددی خودت در تلگرام (از [@userinfobot](https://t.me/userinfobot)) |

> دامنه و زیردامنه‌ها: هر ربات کاربر روی `SUBDOMAIN.PLATFORM_DOMAIN` بالا می‌آید. رکورد **A** دامنه و رکورد **A** با wildcard (`*.bots.example.com`) هر دو به IP سرور اشاره دهند.

---

## ۲. نصب (یک دستور)

روی سرور، با کاربر root:

```bash
# ۱) کد را بگیر
apt-get update && apt-get install -y git
git clone <آدرس-ریپو> /opt/botsaz && cd /opt/botsaz

# ۲) فایل تنظیمات را بساز و پرش کن
cp .env.example .env
nano .env          # فقط BOT_TOKEN، OWNER_ID، PLATFORM_DOMAIN و SUPPORT_USERNAME را پر کن

# ۳) نصب
sudo bash deploy/install-vps.sh
```

اسکریپت خودش این کارها را انجام می‌دهد:

1. بررسی روت بودن و وجود `.env`
2. تولید `SECRET_KEY` (کلید رمزنگاری توکن) اگر خالی باشد
3. تولید `POSTGRES_PASSWORD` تصادفی اگر خالی باشد
4. تنظیم `ACME_EMAIL` از روی دامنه برای SSL
5. گذاشتن `DEPLOY_MODE=docker` و `DEPLOY_ROOT=/srv/faoxima-bots`
6. نصب Docker اگر نصب نباشد
7. ساخت شبکه `fxweb` و پوشه‌ی ربات‌ها
8. بالا آوردن سه سرویس: `bot`، `db`، `traefik`

در پایان اگر `bot | ... bot @YourBot is up` را در لاگ دیدی، همه‌چیز درست است.

---

## ۳. متغیرهای `.env`

| متغیر | توضیح |
| --- | --- |
| `BOT_TOKEN` | توکن ربات اصلی پلتفرم (از BotFather) |
| `OWNER_ID` | آیدی عددی مالک؛ چند نفر با کاما. **پنل ادمین فقط برای این آیدی‌ها دیده می‌شود** |
| `API_ID` / `API_HASH` | از <https://my.telegram.org>. مقدار پیش‌فرض هم کار می‌کند |
| `SECRET_KEY` | کلید رمزنگاری توکن‌های ذخیره‌شده. خالی بگذاری اسکریپت می‌سازد. **بعد از نصب عوضش نکن** وگرنه توکن‌های قبلی باز نمی‌شوند |
| `DATABASE_URL` | داخل Docker لازم نیست؛ compose خودش به Postgres وصل می‌کند |
| `DEPLOY_MODE` | `docker` روی سرور، `simulate` برای تست بدون داکر |
| `DEPLOY_ROOT` | مسیر نگه‌داری پوشه‌های ربات‌ها (`/srv/faoxima-bots`) |
| `FAOXIMA_REPO` | ریپوی فاکسیما که برای هر کاربر کلون می‌شود |
| `PLATFORM_DOMAIN` | دامنه‌ی اصلی؛ ربات‌ها روی زیردامنه‌ی آن سرو می‌شوند |
| `TRAEFIK_NETWORK` | نام شبکه‌ی داکر مشترک (`fxweb`) |
| `HTTP_PORT_BASE` | شروع پورت‌های داخلی هر استقرار (۱۸۰۰۰) |
| `DEFAULT_TRIAL_DAYS` | طول دوره‌ی آزمایشی (۷ روز) |
| `DEFAULT_TRIAL_MAX_BOTS` | تعداد ربات مجاز در دوره‌ی آزمایشی |
| `SUPPORT_USERNAME` | آیدی پشتیبانی که در منو نمایش داده می‌شود |
| `POSTGRES_PASSWORD` | رمز دیتابیس؛ اسکریپت خودش می‌سازد |

---

## ۴. دستورهای روزمره

```bash
cd /opt/botsaz

# وضعیت سرویس‌ها
docker compose -f deploy/platform/docker-compose.yml ps

# لاگ زنده‌ی ربات پلتفرم
docker compose -f deploy/platform/docker-compose.yml logs -f bot

# ری‌استارت
docker compose -f deploy/platform/docker-compose.yml restart bot

# آپدیت کد
git pull
docker compose -f deploy/platform/docker-compose.yml up -d --build

# بکاپ دیتابیس
docker compose -f deploy/platform/docker-compose.yml exec db \
  pg_dump -U botsaz botsaz | gzip > ~/botsaz-$(date +%F).sql.gz

# بازگردانی
gunzip -c ~/botsaz-2026-01-01.sql.gz | \
  docker compose -f deploy/platform/docker-compose.yml exec -T db psql -U botsaz -d botsaz
```

---

## ۵. ربات چطور کار می‌کند

### کاربر عادی
1. `/start` → منوی رنگی با ایموجی پریمیوم
2. **🛍 خرید محصول** → انتخاب پلن (۷ / ۳۰ / ۹۰ روز)
3. ارسال توکن ربات خودش (از BotFather)
4. پلتفرم توکن را با `getMe` اعتبارسنجی می‌کند و دامنه‌ی آزاد می‌دهد
5. **کارت تأیید نهایی** نشان داده می‌شود؛ کاربر تأیید می‌کند → استقرار شروع می‌شود
6. **🤖 ربات‌های من** → وضعیت، لاگ، توقف/شروع/ری‌استارت

### پنل ادمین (فقط `OWNER_ID`)
- آمار کاربران، ربات‌ها و درآمد
- دادن اشتراک دستی (۷/۳۰/۹۰ روز) با ثبت در `admin_actions`
- لغو اشتراک با تأیید دوباره
- جستجوی کاربر با آیدی عددی
- لیست استقرارها و لاگ هر کدام

---

## ۶. تست بدون سرور

بدون داکر هم می‌شود کل منطق را دید:

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env    # BOT_TOKEN و OWNER_ID را بگذار

pytest -q               # ۱۸ تست
DEPLOY_MODE=simulate python -m bot.main
```

در حالت `simulate` هر استقرار یک پوشه در `instances/` می‌سازد و فایل `simulated_state.json` را می‌نویسد؛ داکر لازم نیست.

---

## ۷. عیب‌یابی

| نشانه | علت و راه حل |
| --- | --- |
| `BOT_TOKEN تنظیم نشده است` | `.env` پر نشده یا داخل Docker `env_file` پیدا نشد |
| `ConnectionError` / `Unable to connect` هنگام بالا آمدن | سرور به دیتاسنترهای تلگرام (پورت ۴۴۳ به IPهای `149.154.x.x`) دسترسی ندارد؛ فایروال یا تحریم شبکه را چک کن |
| صفحه‌ی ربات کاربر باز نمی‌شود | رکورد wildcard دامنه ست نشده یا پورت ۸۰/۴۴۳ بسته است |
| `ظرفیت تخصیص دامنه پر شده است` | همه‌ی پورت‌های بازه اشغال شده؛ `HTTP_PORT_BASE` را ببر بالاتر |
| توکن کاربر نامعتبر | `getMe` رد می‌کند؛ پیام خطای خود تلگرام نمایش داده می‌شود |
| SSL گرفته نمی‌شود | `ACME_EMAIL` خالی یا دامنه به سرور اشاره نمی‌کند |

---

## ۸. ساختار پروژه

```
bot/                 کد ربات پلتفرم
  handlers/          منو، خرید، اشتراک، پنل ادمین
  services/          تلگرام، اشتراک‌ها، استقرار
  runner/            اجرای استقرار (docker_compose / simulate)
  ui/                متن‌ها، کیبوردها، ایموجی پریمیوم
deploy/
  platform/          Dockerfile و docker-compose پلتفرم
  faoxima/           autoconfig.php و nginx برای ربات‌های کاربران
  install-vps.sh     نصب یک‌دستوری
skills/              (اختیاری) اسکیل‌های طراحی/انتی‌اسلاپ — همراه این ریپو آپلود نشده‌اند
tests/               تست‌های pytest
```

---

## ۹. امنیت

- توکن‌های کاربران با Fernet رمزنگاری و در دیتابیس ذخیره می‌شوند؛ متن خام آن‌ها در لاگ‌ها نمایش داده نمی‌شود.
- `SECRET_KEY` را بکاپ بگیر و عمومی نکن.
- پنل ادمین فقط با `OWNER_ID` باز می‌شود؛ برای چند ادمین، آیدی‌ها را با کاما جدا کن.
- پورت‌های داکر فقط روی شبکه‌ی داخلی باز هستند و ترافیک از Traefik می‌گذرد.
