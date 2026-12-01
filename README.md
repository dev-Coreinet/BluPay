<div align="center">

<br/>

<img src="./blu.svg" width="84" alt="BluPay Logo" />

<br/>

<img src="https://readme-typing-svg.demolab.com?font=Outfit&weight=800&size=46&duration=1200&pause=999999&color=9CC9FF&center=true&vCenter=true&repeat=false&width=360&height=64&lines=BluPay" alt="BluPay" />

<img src="https://readme-typing-svg.demolab.com?font=Plus+Jakarta+Sans&weight=500&size=15&duration=2600&pause=1600&color=94A3B8&center=true&vCenter=true&width=640&height=34&lines=Automated+Blubank+Card-to-Card+Payment+Gateway;Iran+VPS+Core+%2B+Shared+cPanel+Integration;Unique+Amount+Matching+and+Instant+Webhooks" alt="BluPay Subtitle" />

<br/>

![Python](https://img.shields.io/badge/Python-3.10+-9cc9ff?style=flat-square&logo=python&logoColor=050507&labelColor=0d1117)
![Flask](https://img.shields.io/badge/Flask-3.0+-00f2fe?style=flat-square&logo=flask&logoColor=050507&labelColor=0d1117)
![Playwright](https://img.shields.io/badge/Playwright-Headless-34d399?style=flat-square&logo=playwright&logoColor=050507&labelColor=0d1117)
![PHP](https://img.shields.io/badge/PHP-cPanel_Ready-a78bfa?style=flat-square&logo=php&logoColor=050507&labelColor=0d1117)
![License](https://img.shields.io/badge/License-MIT-fbbf24?style=flat-square&labelColor=0d1117)

</div>

---

**BluPay** یک درگاه پرداخت کارت‌به‌کارت تمام‌خودکار و متن‌باز بر پایه وب‌اپلیکیشن بلوبانک (بانک سامان) است. هسته پردازش بانکی روی یک **VPS ایران** اجرا می‌شود و ربات تلگرام یا وب‌سایت شما — حتی روی **هاست اشتراکی cPanel بدون دسترسی SSH و Composer** — از طریق REST API و Webhook به آن متصل می‌گردد.

---

## ویژگی‌های کلیدی

| بخش | توضیحات فنی |
| :--- | :--- |
| **تطبیق یکتای مبلغ** | تولید خودکار ۳ رقم یکان تصادفی برای هر فاکتور و تطبیق دقیق واریزی‌ها در بازه ۲ ساعته بدون نیاز به ارسال فیش. |
| **صفحه پرداخت اختصاصی** | صدور لینک یکتا (`/pay/cp_...`) با رابط کاربری ۳ گام، کارت بانکی شبیه‌سازی‌شده، کپی یک‌کلیکه، تایمر زنده و بررسی آنی. |
| **امنیت پنل `/admin`** | تعیین رمز عبور مدیر در اولین ورود (`/admin/setup`) با هش `PBKDF2-SHA256`، محدودیت ضد Brute-Force، کوکی `HttpOnly` و مسدودسازی دسترسی غیرمجاز به `/debug.png` و APIها. |
| **کنسول زنده و OTP** | نمایشگر لحظه‌ای مرورگر بانکی، کلیک و تایپ از راه دور، تشخیص خودکار صفحه کد پیامکی (OTP) و ذخیره دائمی نشست (`blu_session.json`). |
| **وب‌هوک ضدتکرار** | ارسال آنی رویداد `payment.paid` پس از واریز، صف تلاش مجدد خودکار و تایید اتمی در دیتابیس. |
| **نمونه آماده (`exam/`)** | ربات فروش تلگرام PHP مخصوص cPanel (پنل ادمین، تغییر آنی قیمت، آمار و پیام همگانی)، فایل SQL و مثال‌های API و CSS. |

---

## ساختار مخزن

```text
BluPay/
├── blu.svg
├── .gitignore
├── LICENSE
├── README.md
├── gateway/                          # هسته اصلی درگاه (نصب روی VPS ایران)
│   ├── app.py                        # سرور Flask + موتور Playwright + پنل امن /admin
│   ├── requirements.txt
│   ├── .env.example
│   ├── deploy/                       # نمونه فایل‌های Systemd و Nginx
│   └── static/
│       ├── style.css
│       └── fonts/                    # محل آپلود فونت‌ها
└── exam/                             # پیاده‌سازی‌های نمونه
    ├── api-examples/                 # مثال ساده اتصال با PHP و Python
    ├── theme-example/                # نمونه شخصی‌سازی CSS
    └── telegram-bot-cpanel/          # ربات تلگرام PHP آماده برای cPanel
        ├── config.example.php
        ├── database.sql
        ├── coreinetpay_core.php
        ├── coreinetpay_webhook.php
        └── bot.php
```

---

## فونت‌ها

فایل‌های فونت به دلیل کپی‌رایت در مخزن قرار داده نشده‌اند. فونت‌های دلخواه را با فرمت `woff2` در مسیر `gateway/static/fonts/` قرار دهید:

* **پیشنهادی (رایگان):** `Vazirmatn.woff2` (متون فارسی) و `JetBrainsMono.woff2` (شماره کارت و اعداد)
* **اختیاری (در صورت داشتن لایسنس):** `IRANYekanX.woff2` یا `irsans.woff2`

---

## بخش ۱: راه‌اندازی هسته درگاه روی VPS ایران

> [!IMPORTANT]
> بلوبانک دسترسی از IPهای خارج از ایران را مسدود می‌کند؛ پوشه `gateway/` باید روی **سرور مجازی ایران (Ubuntu 22.04 / 24.04)** اجرا شود.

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

### ۳. پیکربندی فایل `.env`
```bash
cp .env.example .env
nano .env
```
مقادیر زیر را تنظیم کنید:
* `API_SECRET_KEY`: کلید امنیتی تصادفی و قوی (باید با کلید سمت ربات یا سایت یکسان باشد).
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
> اغلب هاست‌های اشتراکی cPanel پورت `5000` را در فایروال خروجی می‌بندند. عبور ترافیک از Nginx روی پورت استاندارد `80/443` ارتباط پایدار را تضمین می‌کند.

1. در پنل DNS دامنه یک رکورد `A` (مثلاً `pay`) به IP سرور ایران ثبت کنید (**ابر پروکسی Cloudflare خاموش باشد**).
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

## بخش ۲: راه‌اندازی اولیه پنل `/admin` و احراز بلوبانک

1. **تعیین رمز عبور مدیر (اولین بازدید):** آدرس `https://pay.yourdomain.ir/admin` را باز کنید. در اولین ورود، صفحه `/admin/setup` نمایش داده می‌شود تا یک رمز عبور (حداقل ۸ کاراکتر) تعیین کنید. پس از ثبت، تمام صفحات مدیریت و تصویر زنده `/debug.png` فقط پس از ورود مجاز در دسترس خواهند بود.
2. **ورود اول به بلوبانک و ثبت کد پیامکی (OTP):**
   * در تب **«ورود بلوبانک و OTP»** نام کاربری و رمز عبور بلوبانک را وارد کرده و روی **«ذخیره و ورود به بلوبانک»** کلیک کنید.
   * در اولین ورود روی سرور جدید، بلوبانک کد تایید پیامکی ارسال می‌کند و کادر وارد کردن **OTP** به‌صورت خودکار در پنل نمایان می‌شود.
   * پس از ثبت کد، نشست بانکی به‌صورت دائمی در فایل `blu_session.json` ذخیره می‌شود.

<details>
<summary><b>بازیابی رمز عبور پنل مدیریت (در صورت فراموشی)</b></summary>

```bash
sqlite3 ~/BluPay/gateway/coreinetpay.db "DELETE FROM admin_config WHERE key='admin_password_hash';"
sudo systemctl restart blupay
```

</details>

---

## بخش ۳: راه‌اندازی مثال ربات تلگرام PHP روی cPanel

1. **دریافت توکن ربات:** در تلگرام از طریق `@BotFather` دستور `/newbot` را اجرا کرده و توکن ربات را ذخیره کنید. آیدی عددی خود را برای دسترسی مدیریت از `@userinfobot` بگیرید.
2. **ساخت دیتابیس در cPanel:** از بخش **MySQL Database Wizard** یک دیتابیس و کاربر با دسترسی **ALL PRIVILEGES** بسازید و فایل `exam/telegram-bot-cpanel/database.sql` را در **phpMyAdmin** ایمپورت کنید (در صورت عدم ایمپورت دستی، جداول به صورت خودکار ساخته می‌شوند).
3. **آپلود و پیکربندی:** فایل‌های `exam/telegram-bot-cpanel/` را در هاست آپلود کنید، `config.example.php` را به `config.php` تغییر نام دهید و مشخصات دیتابیس، توکن ربات، آدرس درگاه (`https://pay.yourdomain.ir`) و `API_SECRET_KEY` را وارد کنید.
4. **تنظیم وب‌هوک تلگرام:** آدرس زیر را یک بار در مرورگر باز کنید:
   ```text
   [https://api.telegram.org/bot](https://api.telegram.org/bot)<YOUR_BOT_TOKEN>/setWebhook?url=[https://yourdomain.com/bot/bot.php](https://yourdomain.com/bot/bot.php)
   ```

---

## مستندات REST API و وب‌هوک

تمام درخواست‌ها باید کلید امنیتی را در هدر `X-API-Key` یا فیلد `api_key` در بدنه JSON ارسال کنند.

| متد | مسیر | عملکرد |
| :--- | :--- | :--- |
| `POST` | `/api/v1/create` | ایجاد فاکتور جدید و دریافت `pay_url` و `unique_amount` |
| `POST` | `/api/v1/verify/<token>` | بررسی فوری تراکنش در بلوبانک و تایید آنی |
| `GET / POST` | `/api/v1/status/<token>` | استعلام سریع وضعیت فاکتور از دیتابیس |

<details>
<summary><b>نمونه ساختار Request و Webhook Payload</b></summary>

**ساخت فاکتور (`POST /api/v1/create`):**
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

**وب‌هوک ارسالی پس از تایید واریز (`POST callback_url`):**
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

نمونه کدهای اتصال برای سایر پروژه‌ها در پوشه `exam/api-examples/` قرار دارد.

---

## سلب مسئولیت و لایسنس

> [!CAUTION]
> پروژه **BluPay** صرفاً با هدف آموزشی و تسهیل مدیریت پرداخت‌های شخصی منتشر شده است. مسئولیت حفظ امنیت سرور، کلیدهای API، اطلاعات بانکی و رعایت قوانین مربوطه تماماً بر عهده کاربر نهایی است.

منتشر شده تحت لایسنس **[MIT](LICENSE)**.
