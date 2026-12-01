# ⚡ CoreinetPay — درگاه پرداخت کارت‌به‌کارت خودکار + مثال ربات تلگرام

**CoreinetPay** یک درگاه پرداخت کارت‌به‌کارت تمام‌خودکار بر پایه وب‌اپلیکیشن بلوبانک (بانک سامان) است که با معماری **دو-سروره** طراحی شده است: هسته پردازش بانکی روی یک **VPS ایران** اجرا می‌شود و وب‌سایت یا ربات تلگرام شما (حتی روی **هاست اشتراکی cPanel خارج بدون دسترسی ترمینال**) از طریق REST API و Webhook به آن متصل می‌شود.

---

## ✨ امکانات کلیدی

* **تطبیق یکتای مبلغ (بدون نیاز به ارسال فیش):** افزودن خودکار ۳ رقم یکان رندوم به هر فاکتور برای شناسایی ۱۰۰٪ دقیق واریزی‌ها در بازه ۲ ساعته.
* **لینک پرداخت اختصاصی برای هر سفارش:** صدور آدرس یکتا (`/pay/cp_...`) با رابط کاربری ۳ گام (مبلغ ریالی/تومانی، کارت بانکی شبیه‌سازی‌شده، کپی یک‌کلیکه، تایمر زنده و رادار تایید آنی).
* **امنیت کامل پنل مدیریت (`/admin`):**
  * تعیین رمز عبور مدیر در **اولین ورود** به `/admin` (ذخیره‌سازی هش‌شده با `PBKDF2-SHA256`).
  * محافظت کامل از صفحه پنل، اسکرین‌شات زنده (`/debug.png`) و تمام APIهای مدیریت در برابر دسترسی غیرمجاز و حملات Brute-Force.
* **جریان هوشمند ورود اول بلوبانک و کد پیامکی (OTP):** نمایشگر زنده مرورگر بانکی، ورود خودکار، کادر اختصاصی ثبت کد تایید پیامکی (OTP) و ذخیره دائمی سشن (`blu_session.json`).
* **مثال کامل آماده اجرا (`exam/`):** شامل ربات فروش تلگرام PHP مخصوص cPanel (با دکمه‌های رنگی نیتیو، پنل ادمین، تغییر آنی قیمت، آمار فروش و پیام همگانی)، فایل دیتابیس و مثال‌های اتصال API و شخصی‌سازی CSS.

---

## 🏗 معماری سیستم

```text
[کاربر / خریدار]
      │
      ▼
[ربات تلگرام یا سایت شما (مثلاً cPanel)] ──(POST /api/v1/create)──▶ [CoreinetPay روی VPS ایران]
      ▲                                                                       │
      └───────────────────────(Webhook: payment.paid)─────────────────────────┤
                                                                              ▼
                                                                    [وب‌اپلیکیشن بلوبانک]
```

---

## 📁 ساختار پوشه‌های پروژه

```text
CoreinetPay/
├── gateway/                          # هسته اصلی درگاه (نصب روی VPS ایران)
│   ├── app.py                        # سرور Flask + موتور Playwright + پنل امن /admin
│   ├── requirements.txt              # کتابخانه‌های پایتون
│   ├── .env.example                  # نمونه فایل تنظیمات محیطی
│   ├── deploy/                       # نمونه فایل‌های Systemd و Nginx
│   └── static/
│       ├── style.css                 # قالب گرافیکی درگاه و پنل مدیریت
│       └── fonts/                    # محل آپلود فونت‌ها (راهنما در بخش پایین)
└── exam/                             # پوشه مثال‌ها و پیاده‌سازی‌های نمونه
    ├── api-examples/                 # مثال ساده اتصال به API با PHP و Python
    ├── theme-example/                # نمونه شخصی‌سازی CSS و رنگ‌بندی درگاه
    └── telegram-bot-cpanel/          # مثال کامل ربات تلگرام PHP برای هاست cPanel
        ├── config.example.php
        ├── database.sql
        ├── coreinetpay_core.php
        ├── coreinetpay_webhook.php
        └── bot.php
```

---

## 🔤 راهنمای آپلود فونت‌ها

به دلیل رعایت حقوق کپی‌رایت فونت‌های تجاری، فایل فونت داخل مخزن قرار داده نشده است. فایل‌های فونت مورد نظر خود را با فرمت `woff2` در مسیر **`gateway/static/fonts/`** روی سرور ایران آپلود کنید.

اولویت بارگذاری فونت‌ها در `style.css` به ترتیب زیر تعریف شده است:

| نام دقیق فایل | نوع فونت | کاربرد و وضعیت |
| :--- | :--- | :--- |
| **`Vazirmatn.woff2`** | آزاد و رایگان (پیشنهادی) | فونت اصلی فارسی (نسخه Variable یا Regular) |
| **`JetBrainsMono.woff2`** | آزاد و رایگان (پیشنهادی) | فونت مونو برای شماره کارت ۱۶ رقمی، مبالغ و کد پیگیری |
| **`IRANYekanX.woff2`** | تجاری (اختیاری) | در صورت داشتن لایسنس؛ جایگزین عالی با ظاهر بانکی |
| **`irsans.woff2`** | تجاری (اختیاری) | در صورت داشتن لایسنس؛ فونت پشتیبان فارسی |

> کافی است حداقل دو فایل رایگان `Vazirmatn.woff2` و `JetBrainsMono.woff2` را در پوشه `gateway/static/fonts/` قرار دهید تا ظاهر صفحات دقیقاً مطابق طراحی استاندارد نمایش داده شود.

---

## 🚀 بخش ۱: نصب و راه‌اندازی هسته درگاه روی VPS ایران (Ubuntu)

> **نکته حیاتی:** بلوبانک دسترسی از IPهای خارج از ایران را مسدود می‌کند؛ بنابراین پوشه `gateway/` باید حتماً روی **سرور مجازی ایران (Ubuntu 22.04 / 24.04)** اجرا شود.

### ۱. نصب پیش‌نیازهای سیستم و کلون مخزن
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip nginx git
git clone [https://github.com/YOUR_USERNAME/CoreinetPay.git](https://github.com/YOUR_USERNAME/CoreinetPay.git)
cd CoreinetPay/gateway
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

### ۳. تنظیم فایل `.env`
```bash
cp .env.example .env
nano .env
```
مقادیر زیر را در `.env` پر کنید:
* `API_SECRET_KEY`: یک رمز تصادفی و قوی (باید با رمز داخل ربات یا سایت شما یکی باشد).
* `PUBLIC_BASE_URL`: آدرس ساب‌دامنه درگاه شما (مثلاً `https://pay.yourdomain.ir`).
* `DEST_CARD_NUMBER` و `DEST_CARD_OWNER`: شماره کارت ۱۶ رقمی بلوبانک و نام صاحب حساب.

### ۴. اجرای دائمی با Systemd
```bash
cp deploy/coreinetpay.service.example /tmp/coreinetpay.service
# در صورت متفاوت بودن نام کاربری لینوکس یا مسیر پوشه، فایل را ویرایش کنید:
nano /tmp/coreinetpay.service

sudo mv /tmp/coreinetpay.service /etc/systemd/system/coreinetpay.service
sudo systemctl daemon-reload
sudo systemctl enable coreinetpay
sudo systemctl start coreinetpay
sudo systemctl status coreinetpay --no-pager
```

### ۵. اتصال دامنه و فعال‌سازی HTTPS با Nginx و Certbot
> **مهم برای هاست‌های cPanel:** اکثر هاست‌های اشتراکی پورت `5000` را در فایروال خروجی می‌بندند. حتماً درگاه را با Nginx روی پورت استاندارد `80/443` قرار دهید.

1. در پنل DNS دامنه خود، یک رکورد **`A`** (مثلاً `pay`) به IP سرور ایران ثبت کنید (**پروکسی/ابر کلودفلر باید خاموش باشد**).
2. کانفیگ Nginx را فعال کنید:
   ```bash
   sudo cp deploy/nginx.conf.example /etc/nginx/sites-available/coreinetpay
   sudo nano /etc/nginx/sites-available/coreinetpay   # دامنه pay.yourdomain.ir را جایگزین کنید
   sudo ln -sf /etc/nginx/sites-available/coreinetpay /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   ```
3. دریافت گواهی SSL رایگان:
   ```bash
   sudo apt install -y certbot python3-certbot-nginx
   sudo certbot --nginx -d pay.yourdomain.ir
   ```

---

## 🔐 بخش ۲: راه‌اندازی اولیه پنل `/admin` و ورود اول به بلوبانک (OTP)

1. آدرس `https://pay.yourdomain.ir/admin` را در مرورگر باز کنید.
2. **تعیین رمز عبور مدیر (فقط بار اول):** در اولین بازدید، صفحه **ساخت رمز عبور مدیریت** باز می‌شود. یک رمز امن (حداقل ۸ کاراکتر) انتخاب و ثبت کنید. از این پس، تمام صفحات `/admin` و `/debug.png` فقط با ورود به این حساب قابل مشاهده خواهند بود.
3. **ورود اول به بلوبانک و تایید کد پیامکی (OTP):**
   * پس از ورود به داشبورد `/admin`، در بخش **«اتصال و ورود به بلوبانک»** نام کاربری و رمز عبور حساب بلوبانک خود را وارد کرده و روی دکمه **«ذخیره و ورود به بلوبانک»** کلیک کنید.
   * در اولین ورود روی سرور جدید، بلوبانک یک **کد تایید پیامکی (OTP)** به شماره موبایل شما ارسال می‌کند.
   * به محض رسیدن به مرحله کد تایید، **کادر وارد کردن کد پیامکی (OTP)** به صورت خودکار در پنل مدیریت ظاهر و هایلایت می‌شود (همچنین می‌توانید صفحه زنده مرورگر را در سمت راست پنل ببینید و در صورت نیاز روی آن کلیک کنید).
   * کد پیامکی را وارد کرده و دکمه **«ثبت کد تایید»** را بزنید.
   * پس از ورود موفق به صفحه Home بلوبانک، سشن به صورت خودکار در فایل `blu_session.json` ذخیره می‌شود و موتور `CoreinetPay` آماده اسکن خودکار تراکنش‌ها خواهد بود.

> **فراموشی رمز پنل مدیریت:** اگر رمز `/admin` را فراموش کردید، در ترمینال سرور ایران با اجرای دستور زیر می‌توانید رمز را ریست کنید تا صفحه تعیین رمز دوباره باز شود:
> ```bash
> sqlite3 ~/CoreinetPay/gateway/coreinetpay.db "DELETE FROM admin_config WHERE key='admin_password_hash';"
> sudo systemctl restart coreinetpay
> ```

---

## 🤖 بخش ۳: راه‌اندازی مثال ربات تلگرام PHP روی هاست cPanel (`exam/telegram-bot-cpanel`)

### ۱. ساخت ربات و دریافت توکن از تلگرام
1. در تلگرام به ربات رسمی [`@BotFather`](https://t.me/BotFather) پیام دهید و دستور `/newbot` را ارسال کنید.
2. نام و یوزرنیم ربات (مثلاً `MyShopBot`) را وارد کرده و **Bot Token** دریافتی را ذخیره کنید.
3. آیدی عددی اکانت تلگرام خودتان (جهت دسترسی ادمین) را از طریق ربات‌هایی مثل `@userinfobot` به دست آورید.

### ۲. ساخت دیتابیس MySQL در cPanel
1. وارد پنل **cPanel** شوید و بخش **MySQL® Database Wizard** را باز کنید.
2. یک دیتابیس جدید بسازید، یک کاربر (Database User) همراه با رمز عبور قوی تعریف کنید و در مرحله آخر تیک **ALL PRIVILEGES** را بزنید.
3. وارد **phpMyAdmin** شوید، دیتابیس ساخته‌شده را انتخاب کنید و فایل `exam/telegram-bot-cpanel/database.sql` را از تب **Import** وارد کنید *(در صورت وارد نکردن دستی، فایل `coreinetpay_core.php` جداول را به صورت خودکار نیز می‌سازد)*.

### ۳. آپلود فایل‌ها و تنظیم `config.php`
1. تمام فایل‌های داخل پوشه `exam/telegram-bot-cpanel/` را از طریق **File Manager** در مسیر دلخواه (مثلاً `public_html/bot/`) آپلود کنید.
2. فایل `config.example.php` را به **`config.php`** تغییر نام داده و اطلاعات زیر را در آن وارد کنید:
   * توکن ربات تلگرام و آیدی عددی ادمین
   * مشخصات دیتابیس MySQL ساخته‌شده در مرحله قبل
   * آدرس درگاه ایران (`https://pay.yourdomain.ir`) و همان کلید `API_SECRET_KEY`
   * آدرس وب‌هوک فایل `coreinetpay_webhook.php` روی هاست شما (مثلاً `https://yourdomain.com/bot/coreinetpay_webhook.php`)

### ۴. تنظیم وب‌هوک تلگرام
آدرس زیر را با جایگزینی توکن و دامنه واقعی خود، یک بار در مرورگر باز کنید:
```text
[https://api.telegram.org/bot](https://api.telegram.org/bot)<YOUR_BOT_TOKEN>/setWebhook?url=[https://yourdomain.com/bot/bot.php](https://yourdomain.com/bot/bot.php)
```
در صورت موفقیت، خروجی `{"ok":true,"result":true,"description":"Webhook was set"}` نمایش داده می‌شود.

---

## 🔌 مستندات سریع REST API درگاه

تمام درخواست‌های API باید کلید امنیتی را در هدر `X-API-Key` یا فیلد `api_key` در بدنه JSON ارسال کنند.

| متد و مسیر | توضیح |
| :--- | :--- |
| `POST /api/v1/create` | ساخت فاکتور و دریافت لینک پرداخت اختصاصی (`/pay/cp_...`) و مبلغ یکتا |
| `POST /api/v1/verify/<token>` | بررسی فوری واریز در بلوبانک و تایید فاکتور |
| `GET /api/v1/status/<token>` | استعلام سریع وضعیت فعلی فاکتور از دیتابیس بدون اسکن مجدد |

نمونه کامل کدهای اتصال به این API در پوشه `exam/api-examples/` قرار داده شده است.

---

## ⚠️ سلب مسئولیت (Disclaimer)

این پروژه صرفاً جهت اهداف آموزشی و تسهیل مدیریت پرداخت‌های شخصی منتشر شده است. هرگونه استفاده از این کد، حفظ امنیت کلیدها و اطلاعات بانکی و رعایت قوانین و مقررات بانکی/کشوری تماماً بر عهده کاربر نهایی است.

## 📄 لایسنس

این پروژه تحت لایسنس [MIT](LICENSE) منتشر شده است.
