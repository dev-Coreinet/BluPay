<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:050507,55:0b2545,100:0096c7&height=210&section=header&text=BluPay&fontSize=74&fontColor=9cc9ff&fontAlignY=38&desc=Automated%20Card-to-Card%20Payment%20Gateway%20%E2%80%A2%20Dual-Server%20Architecture&descSize=15&descAlignY=63&descColor=cbd5e1&animation=fadeIn" width="100%" alt="BluPay Banner" />

<a href="#-معماری-سیستم">
  <img src="https://readme-typing-svg.demolab.com?font=JetBrains+Mono&weight=700&size=17&duration=2800&pause=1000&color=00F2FE&center=true&vCenter=true&width=720&lines=Automated+Blubank+Card-to-Card+Payment+Gateway;Dual-Server+Core+(Iran+VPS+%2B+Shared+cPanel);Unique+Amount+Matching+%E2%80%A2+Instant+Webhook+Delivery;Zero+Fees+%E2%80%A2+PBKDF2+Admin+Security+%E2%80%A2+Live+OTP+Console" alt="BluPay Typing Animation" />
</a>

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-9cc9ff?style=for-the-badge&logo=python&logoColor=050507&labelColor=0d1117)
![Flask](https://img.shields.io/badge/Flask-3.0+-00f2fe?style=for-the-badge&logo=flask&logoColor=050507&labelColor=0d1117)
![Playwright](https://img.shields.io/badge/Playwright-Automated-34d399?style=for-the-badge&logo=playwright&logoColor=050507&labelColor=0d1117)
![PHP](https://img.shields.io/badge/PHP-cPanel_Ready-a78bfa?style=for-the-badge&logo=php&logoColor=050507&labelColor=0d1117)
![License](https://img.shields.io/badge/License-MIT-fbbf24?style=for-the-badge&logo=opensourceinitiative&logoColor=050507&labelColor=0d1117)

<br/>

**[💠 ویژگی‌ها](#-ویژگی‌های-کلیدی)** &nbsp;◈&nbsp;
**[🧭 معماری](#-معماری-سیستم)** &nbsp;◈&nbsp;
**[🖋️ فونت‌ها](#-راهنمای-تنظیم-فونت‌ها)** &nbsp;◈&nbsp;
**[🖥️ نصب سرور ایران](#-بخش-۱-راه‌اندازی-هسته-درگاه-روی-vps-ایران)** &nbsp;◈&nbsp;
**[🛡️ پنل ادمین و OTP](#-بخش-۲-راه‌اندازی-اولیه-پنل-admin-و-احراز-بلوبانک)** &nbsp;◈&nbsp;
**[🛰️ ربات تلگرام](#-بخش-۳-راه‌اندازی-مثال-ربات-تلگرام-php-روی-cpanel)** &nbsp;◈&nbsp;
**[📡 مستندات API](#-مستندات-rest-api-و-وب‌هوک)**

</div>

---

**BluPay** یک موتور درگاه پرداخت کارت‌به‌کارت تمام‌خودکار و متن‌باز بر پایه وب‌اپلیکیشن بلوبانک (بانک سامان) است. این سیستم با **معماری دو-سروره** طراحی شده است تا هسته بانکی روی یک **VPS ایران** با بالاترین پایداری اجرا شود و ربات تلگرام یا وب‌سایت شما — حتی روی **هاست اشتراکی cPanel خارج بدون دسترسی SSH و Composer** — از طریق REST API و Webhook به آن متصل گردد.

---

## 💠 ویژگی‌های کلیدی

| بخش | قابلیت و جزئیات فنی |
| :--- | :--- |
| ◈ **تطبیق یکتای مبلغ** | تولید خودکار ۳ رقم یکان تصادفی برای هر فاکتور و تطبیق ۱۰۰٪ دقیق واریزی‌ها در پنجره زمانی ۲ ساعته (حذف کامل نیاز به ارسال فیش). |
| ◈ **صفحه پرداخت اختصاصی** | صدور لینک یکتا (`/pay/cp_...`) با رابط کاربری ۳ گام، تم شیشه‌ای Ice-Cyber، کارت بانکی شبیه‌سازی‌شده، کپی یک‌کلیکه، تایمر زنده و رادار تایید آنی. |
| ◈ **امنیت پیشرفته پنل `/admin`** | تعیین رمز عبور مدیر در اولین ورود (`/admin/setup`) با هش `PBKDF2-SHA256`، محدودیت ضد Brute-Force، کوکی `HttpOnly` و مسدودسازی کامل دسترسی غیرمجاز به `/debug.png` و APIها. |
| ◈ **کنسول زنده و مدیریت OTP** | مشاهده لحظه‌ای مرورگر بانکی، کلیک و تایپ از راه دور، تشخیص خودکار صفحه کد پیامکی (OTP) بلوبانک و ذخیره دائمی نشست (`blu_session.json`). |
| ◈ **وب‌هوک خودکار + ضدتکرار** | ارسال آنی رویداد `payment.paid` پس از واریز، صف تلاش مجدد خودکار و تایید اتمی در دیتابیس برای جلوگیری از شارژ یا ثبت تکراری. |
| ◈ **پکیج نمونه آماده (`exam/`)** | ربات فروش تلگرام PHP مخصوص cPanel با دکمه‌های رنگی نیتیو، پنل ادمین (تغییر آنی قیمت، آمار فروش و پیام همگانی)، فایل SQL و نمونه‌های API و تم. |

---

## 🧭 معماری سیستم

```mermaid
flowchart LR
    A(["👤 خریدار"]) -->|۱. ثبت سفارش| B["🛰️ ربات تلگرام / سایت<br/>(Shared cPanel / Host)"]
    B -->|۲. POST /api/v1/create| C["🖥️ هسته BluPay<br/>(Iran VPS • Flask + Nginx)"]
    C -->|۳. لینک پرداخت + مبلغ یکتا| B
    A -.->|۴. کارت‌به‌کارت| D[("🏦 وب‌اپلیکیشن بلوبانک<br/>(Playwright Engine)")]
    C <-->|۵. اسکن خودکار تراکنش| D
    C -->|۶. Webhook: payment.paid| B
```

---

## 🗂️ ساختار مخزن

```text
BluPay/
├── .gitignore
├── LICENSE
├── README.md
├── gateway/                          # هسته اصلی درگاه (نصب روی VPS ایران)
│   ├── app.py                        # سرور Flask + موتور Playwright + کنسول امن /admin
│   ├── requirements.txt              # وابستگی‌های پایتون
│   ├── .env.example                  # نمونه متغیرهای محیطی
│   ├── deploy/                       # نمونه فایل‌های Systemd و Nginx
│   └── static/
│       ├── style.css                 # استایل اختصاصی درگاه و پنل مدیریت
│       └── fonts/                    # محل قرارگیری فونت‌های woff2
└── exam/                             # پیاده‌سازی‌های نمونه و مستندات کاربردی
    ├── api-examples/                 # مثال ساده اتصال با PHP و Python
    ├── theme-example/                # نمونه شخصی‌سازی رنگ‌بندی و CSS
    └── telegram-bot-cpanel/          # مثال کامل ربات تلگرام PHP برای cPanel
        ├── config.example.php
        ├── database.sql
        ├── coreinetpay_core.php
        ├── coreinetpay_webhook.php
        └── bot.php
```

---

## 🖋️ راهنمای تنظیم فونت‌ها

> [!NOTE]
> جهت رعایت حقوق کپی‌رایت فونت‌های تجاری، هیچ فایل فونتی داخل مخزن قرار داده نشده است. فونت‌های مورد نظر خود را با فرمت `woff2` در مسیر `gateway/static/fonts/` روی سرور ایران آپلود کنید.

اولویت بارگذاری فونت‌ها در `gateway/static/style.css` به شکل زیر تعریف شده است:

| نام دقیق فایل | وضعیت لایسنس | کاربرد در رابط کاربری |
| :--- | :--- | :--- |
| `Vazirmatn.woff2` | آزاد و رایگان *(پیشنهادی)* | فونت اصلی متون فارسی (نسخه Variable یا Regular) |
| `JetBrainsMono.woff2` | آزاد و رایگان *(پیشنهادی)* | فونت مونو برای شماره کارت ۱۶ رقمی، مبالغ و کد پیگیری |
| `IRANYekanX.woff2` | تجاری *(اختیاری)* | در صورت داشتن لایسنس؛ جایگزین با حس‌وحال بانکی |
| `irsans.woff2` | تجاری *(اختیاری)* | در صورت داشتن لایسنس؛ فونت پشتیبان فارسی |

---

## 🖥️ بخش ۱: راه‌اندازی هسته درگاه روی VPS ایران

> [!IMPORTANT]
> وب‌اپلیکیشن بلوبانک دسترسی از IPهای خارج از ایران را مسدود می‌کند؛ بنابراین پوشه `gateway/` باید حتماً روی **سرور مجازی ایران (Ubuntu 22.04 / 24.04)** اجرا شود.

### ۱. نصب پیش‌نیازها و دریافت سورس
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx git
git clone [https://github.com/YOUR_USERNAME/BluPay.git](https://github.com/YOUR_USERNAME/BluPay.git)
cd BluPay/gateway
```

### ۲. ساخت محیط مجازی و نصب Playwright
```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
playwright install-deps chromium
```

### ۳. پیکربندی متغیرهای محیطی (`.env`)
```bash
cp .env.example .env
nano .env
```
مقادیر کلیدی زیر را تنظیم کنید:
* `API_SECRET_KEY`: یک رشته تصادفی قوی (باید با کلید سمت ربات/سایت کاملاً یکسان باشد).
* `PUBLIC_BASE_URL`: آدرس دامنه درگاه با HTTPS (مانند `https://pay.yourdomain.ir`).
* `DEST_CARD_NUMBER` و `DEST_CARD_OWNER`: شماره کارت ۱۶ رقمی بلوبانک و نام صاحب حساب.

### ۴. اجرای دائمی با Systemd
```bash
cp deploy/coreinetpay.service.example /tmp/blupay.service
nano /tmp/blupay.service   # مسیر پوشه و نام کاربری لینوکس را بررسی کنید

sudo mv /tmp/blupay.service /etc/systemd/system/blupay.service
sudo systemctl daemon-reload
sudo systemctl enable blupay
sudo systemctl start blupay
sudo systemctl status blupay --no-pager
```

### ۵. اتصال دامنه و دریافت SSL رایگان (Nginx + Certbot)

> [!TIP]
> اکثر هاست‌های اشتراکی cPanel پورت `5000` را در فایروال خروجی مسدود می‌کنند. عبور ترافیک از Nginx روی پورت استاندارد `80/443` اتصال پایدار و بدون خطا را تضمین می‌کند.

1. در پنل DNS دامنه خود یک رکورد **`A`** (مثلاً `pay`) به IP سرور ایران بسازید (**ابر پروکسی Cloudflare حتماً خاموش باشد**).
2. کانفیگ Nginx را فعال کنید:
   ```bash
   sudo cp deploy/nginx.conf.example /etc/nginx/sites-available/blupay
   sudo nano /etc/nginx/sites-available/blupay   # دامنه pay.yourdomain.ir را جایگزین کنید
   sudo ln -sf /etc/nginx/sites-available/blupay /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   ```
3. فعال‌سازی HTTPS با Certbot:
   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d pay.yourdomain.ir
   ```

---

## 🛡️ بخش ۲: راه‌اندازی اولیه پنل `/admin` و احراز بلوبانک

1. **تعیین رمز عبور مدیر (اولین بازدید):**
   آدرس `https://pay.yourdomain.ir/admin` را باز کنید. در بار اول به صفحه `/admin/setup` هدایت می‌شوید تا یک رمز عبور قوی (حداقل ۸ کاراکتر) تعیین کنید. پس از ثبت، تمام صفحات مدیریت و تصویر زنده `/debug.png` پشت احراز هویت امن قرار می‌گیرند.
2. **ورود اول به بلوبانک و ثبت کد پیامکی (OTP):**
   * وارد تب **«ورود بلوبانک و OTP»** شوید، نام کاربری و رمز عبور بلوبانک را وارد کرده و روی **«ذخیره و ورود به بلوبانک»** کلیک کنید.
   * در اولین ورود روی سرور جدید، بلوبانک یک کد تایید پیامکی ارسال می‌کند و کادر وارد کردن **OTP** به‌صورت خودکار در پنل نمایان می‌شود.
   * کد را ثبت کنید تا مرورگر وارد صفحه Home شده و نشست بانکی به‌صورت دائمی در `blu_session.json` ذخیره گردد.

<details>
<summary><b>🔑 بازیابی رمز عبور پنل مدیریت (در صورت فراموشی)</b></summary>

در ترمینال سرور ایران دستور زیر را اجرا کنید تا هش رمز عبور پاک شود و صفحه `/admin/setup` دوباره در دسترس قرار گیرد:

```bash
sqlite3 ~/BluPay/gateway/coreinetpay.db "DELETE FROM admin_config WHERE key='admin_password_hash';"
sudo systemctl restart blupay
```

</details>

---

## 🛰️ بخش ۳: راه‌اندازی مثال ربات تلگرام PHP روی cPanel

1. **دریافت توکن ربات:** در تلگرام از طریق `@BotFather` دستور `/newbot` را اجرا کرده و توکن ربات را دریافت کنید. آیدی عددی خود را برای دسترسی مدیریت از `@userinfobot` بگیرید.
2. **ساخت دیتابیس در cPanel:** از بخش **MySQL® Database Wizard** یک دیتابیس و کاربر با دسترسی **ALL PRIVILEGES** بسازید و فایل `exam/telegram-bot-cpanel/database.sql` را در **phpMyAdmin** ایمپورت کنید *(در صورت عدم ایمپورت دستی، جداول به صورت خودکار ساخته می‌شوند)*.
3. **آپلود و پیکربندی:** فایل‌های پوشه `exam/telegram-bot-cpanel/` را در هاست آپلود کرده، `config.example.php` را به `config.php` تغییر نام دهید و مشخصات دیتابیس، توکن ربات، آدرس درگاه (`https://pay.yourdomain.ir`) و `API_SECRET_KEY` را وارد کنید.
4. **اتصال وب‌هوک تلگرام:** آدرس زیر را یک بار در مرورگر باز کنید:
   ```text
   [https://api.telegram.org/bot](https://api.telegram.org/bot)<YOUR_BOT_TOKEN>/setWebhook?url=[https://yourdomain.com/bot/bot.php](https://yourdomain.com/bot/bot.php)
   ```

---

## 📡 مستندات REST API و وب‌هوک

تمام درخواست‌ها باید کلید امنیتی را در هدر `X-API-Key` یا فیلد `api_key` در بدنه JSON ارسال کنند.

| متد | مسیر | عملکرد |
| :--- | :--- | :--- |
| `POST` | `/api/v1/create` | ایجاد فاکتور جدید و دریافت `pay_url` و `unique_amount` |
| `POST` | `/api/v1/verify/<token>` | بررسی فوری تراکنش در بلوبانک و تایید آنی |
| `GET / POST` | `/api/v1/status/<token>` | استعلام سریع وضعیت فاکتور از دیتابیس بدون اسکن مجدد |

<details>
<summary><b>🧩 مشاهده نمونه ساختار Request و Webhook Payload</b></summary>

**درخواست ساخت فاکتور (`POST /api/v1/create`):**
```json
{
  "amount": 50000,
  "order_id": "ORD-1024",
  "user_ref": "8973524329",
  "description": "شارژ کیف پول",
  "callback_url": "[https://yourdomain.com/bot/coreinetpay_webhook.php](https://yourdomain.com/bot/coreinetpay_webhook.php)",
  "return_url": "[https://t.me/YourBotUsername](https://t.me/YourBotUsername)"
}
```

**بدنه وب‌هوک ارسالی پس از تایید واریز (`POST callback_url`):**
```json
{
  "event": "payment.paid",
  "token": "cp_9f8a7b6c5d4e3f",
  "order_id": "ORD-1024",
  "user_ref": "8973524329",
  "base_amount": 50000,
  "paid_amount": 50426,
  "bank_tx_id": "BLU-504260-202612011830",
  "paid_at": "2026-12-01T18:30:15+03:30",
  "api_key": "YOUR_API_SECRET_KEY"
}
```

</details>

نمونه کدهای آماده اتصال برای پروژه‌های دیگر در پوشه `exam/api-examples/` قرار دارد.

---

## ⚖️ سلب مسئولیت و لایسنس

> [!CAUTION]
> پروژه **BluPay** صرفاً با هدف آموزشی و تسهیل مدیریت پرداخت‌های شخصی منتشر شده است. مسئولیت حفظ امنیت سرور، کلیدهای API، اطلاعات دسترسی بانکی و رعایت قوانین و مقررات مربوطه تماماً بر عهده کاربر نهایی است.

منتشر شده تحت لایسنس **[MIT](LICENSE)**.

<div align="center">
  <img src="https://capsule-render.vercel.app/api?type=waving&color=0:0096c7,45:0b2545,100:050507&height=95&section=footer" width="100%" alt="BluPay Footer" />
</div>
