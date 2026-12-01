<?php
// ==========================================
// ۱. تنظیمات ربات تلگرام
// ==========================================
$token        = 'YOUR_TELEGRAM_BOT_TOKEN';      // توکن دریافتی از @BotFather
$admin_id     = '123456789';                    // آیدی عددی تلگرام ادمین اصلی
$site_url     = 'https://yourdomain.com';       // آدرس سایت یا مینی‌اپ (اختیاری)
$channel_id   = '@YourChannelUsername';         // آیدی کانال عضویت اجباری (برای غیرفعال کردن خالی بگذارید)
$support_id   = 'YourSupportUsername';          // یوزرنیم پشتیبانی بدون @
$bot_username = 'YourBotUsername';              // یوزرنیم ربات بدون @ (جهت دکمه بازگشت پس از پرداخت)

// ==========================================
// ۲. تنظیمات اتصال به هسته CoreinetPay (VPS ایران)
// ==========================================
// حتماً روی پورت استاندارد 80/443 (Nginx + SSL) باشد تا فایروال cPanel مسدود نکند
$cp_base_url    = 'https://pay.yourdomain.ir';
// باید دقیقاً با API_SECRET_KEY تنظیم‌شده در سرور ایران (.env یا پنل /admin) یکی باشد
$cp_api_key     = 'CHANGE_THIS_TO_A_STRONG_RANDOM_KEY';
// آدرس اینترنتی فایل coreinetpay_webhook.php روی همین هاست cPanel
$cp_webhook_url = 'https://yourdomain.com/bot/coreinetpay_webhook.php';

// ==========================================
// ۳. تنظیمات دیتابیس MySQL در cPanel
// ==========================================
$db_host = 'localhost';
$db_name = 'your_cpanel_db_name';
$db_user = 'your_cpanel_db_user';
$db_pass = 'your_cpanel_db_password';
