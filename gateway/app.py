import os
import re
import json
import uuid
import time
import hmac
import random
import hashlib
import secrets
import sqlite3
import asyncio
import threading
import urllib.request
from functools import wraps
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from flask import (
    Flask, request, jsonify, render_template_string,
    send_file, make_response, session, redirect
)
from playwright.async_api import async_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DB_FILE = os.path.join(BASE_DIR, "coreinetpay.db")
SESSION_FILE = os.path.join(BASE_DIR, "blu_session.json")
CREDS_FILE = os.path.join(BASE_DIR, "blu_credentials.json")
DEBUG_IMG = os.path.join(BASE_DIR, "debug.png")
BLU_URL = "https://app.blubank.com"

HOME_TAB_XY = (348, 815)
TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))
MAX_TX_AGE_SECONDS = 7200  # 2 hours

ALLOWED_INCOMING_TITLES = [
    "دریافت از کارت",
    "دریافت از سپرده"
]
REJECTED_OUTGOING_TITLES = [
    "خرید اینترنتی", "انتقال به کارت", "انتقال به سپرده",
    "پرداخت قبض", "خرید شارژ", "برداشت", "کارمزد"
]
PERSIAN_MONTHS = {
    "فروردین": 1, "اردیبهشت": 2, "خرداد": 3,
    "تیر": 4, "مرداد": 5, "شهریور": 6,
    "مهر": 7, "آبان": 8, "آذر": 9,
    "دی": 10, "بهمن": 11, "اسفند": 12
}

# محدودیت ضد Brute-Force برای صفحه ورود /admin
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_SECONDS = 600
_login_attempts = {}


# ==================== دیتابیس و تنظیمات امنیتی ====================
def get_db():
    conn = sqlite3.connect(DB_FILE, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=30000;")
    return conn


def init_db():
    conn = get_db()
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS admin_config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            order_id TEXT DEFAULT '',
            user_ref TEXT DEFAULT '',
            description TEXT DEFAULT '',
            base_amount INTEGER NOT NULL,
            unique_amount INTEGER NOT NULL,
            callback_url TEXT DEFAULT '',
            return_url TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            bank_tx_id TEXT UNIQUE,
            webhook_sent INTEGER DEFAULT 0,
            webhook_attempts INTEGER DEFAULT 0,
            created_at DATETIME NOT NULL,
            paid_at DATETIME
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_inv_status ON invoices(status, created_at);")
    conn.commit()
    conn.close()


init_db()


def get_cfg(key, env_key=None, default=""):
    conn = get_db()
    row = conn.execute("SELECT value FROM admin_config WHERE key = ?", (key,)).fetchone()
    conn.close()
    if row and row["value"] != "":
        return row["value"]
    if env_key:
        env_val = os.getenv(env_key, "").strip()
        if env_val:
            return env_val
    return default


def set_cfg(key, value):
    conn = get_db()
    conn.execute(
        "INSERT INTO admin_config (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value).strip())
    )
    conn.commit()
    conn.close()


def ensure_flask_secret():
    secret = get_cfg("flask_secret_key", "FLASK_SECRET_KEY", "")
    if not secret:
        secret = secrets.token_hex(32)
        set_cfg("flask_secret_key", secret)
    return secret


def get_api_secret():
    return get_cfg("api_secret_key", "API_SECRET_KEY", "CHANGE_THIS_TO_A_STRONG_RANDOM_KEY")


def get_public_base_url():
    return get_cfg("public_base_url", "PUBLIC_BASE_URL", "http://127.0.0.1:5000").rstrip("/")


def get_dest_card():
    return re.sub(r"\D", "", get_cfg("dest_card_number", "DEST_CARD_NUMBER", "6219861900000000"))


def get_dest_owner():
    return get_cfg("dest_card_owner", "DEST_CARD_OWNER", "نام صاحب حساب تنظیم نشده")


def get_store_name():
    return get_cfg("store_name", "STORE_NAME", "CoreinetPay")


def hash_password(password):
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password, stored_hash):
    try:
        algo, salt, hex_dk = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return hmac.compare_digest(dk.hex(), hex_dk)
    except Exception:
        return False


def has_admin_password():
    return bool(get_cfg("admin_password_hash", None, ""))


def get_client_ip():
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return request.remote_addr or "unknown"


def is_login_locked(ip):
    info = _login_attempts.get(ip)
    if not info:
        return False, 0
    now = time.time()
    if info.get("locked_until", 0) > now:
        return True, int(info["locked_until"] - now)
    if info.get("locked_until", 0) and info["locked_until"] <= now:
        _login_attempts.pop(ip, None)
    return False, 0


def record_login_failure(ip):
    now = time.time()
    info = _login_attempts.get(ip, {"count": 0, "locked_until": 0})
    info["count"] += 1
    if info["count"] >= LOGIN_MAX_ATTEMPTS:
        info["locked_until"] = now + LOGIN_LOCK_SECONDS
        info["count"] = 0
    _login_attempts[ip] = info


def clear_login_failures(ip):
    _login_attempts.pop(ip, None)


# ==================== ساخت اپلیکیشن Flask ====================
app = Flask(__name__)
app.secret_key = ensure_flask_secret()
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=12)


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        is_api = request.path.startswith("/api/") or request.path == "/debug.png"
        if not has_admin_password():
            if is_api:
                return jsonify({"status": "error", "message": "ابتدا رمز مدیر را در /admin/setup تعیین کنید."}), 401
            return redirect("/admin/setup")
        if not session.get("admin_auth"):
            if is_api:
                return jsonify({"status": "error", "message": "احراز هویت مدیر الزامی است."}), 401
            return redirect("/admin/login")
        return fn(*args, **kwargs)
    return wrapper


# ==================== توابع کمکی متن و تاریخ شمسی ====================
def format_card_spaced(card_num):
    c = re.sub(r"\D", "", str(card_num))
    return " ".join(c[i:i + 4] for i in range(0, len(c), 4))


def normalize_text(text):
    if not text:
        return ""
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٬،", "01234567890123456789,,")
    res = str(text).translate(trans).replace("\xa0", " ").replace("\u200c", " ")
    res = re.sub(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]", "", res)
    return re.sub(r"\s+", " ", res).strip()


def jalali_to_gregorian(jy, jm, jd):
    jy += 1595
    days = -355668 + (365 * jy) + ((jy // 33) * 8) + (((jy % 33) + 3) // 4) + jd
    days += (jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or (gy % 400 == 0)
    sal_a = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > sal_a[gm]:
        gd -= sal_a[gm]
        gm += 1
    return gy, gm, gd


def parse_blu_tx_datetime(norm_text, now_tehran):
    m = re.search(
        r"(\d{1,2})\s+(فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)\s+(\d{4})[\s,]+(\d{1,2}):(\d{2})",
        norm_text
    )
    if m:
        try:
            gy, gm, gd = jalali_to_gregorian(int(m.group(3)), PERSIAN_MONTHS[m.group(2)], int(m.group(1)))
            return datetime(gy, gm, gd, int(m.group(4)), int(m.group(5)), tzinfo=TEHRAN_TZ)
        except Exception:
            pass

    m2 = re.search(
        r"(\d{1,2})\s+(فروردین|اردیبهشت|خرداد|تیر|مرداد|شهریور|مهر|آبان|آذر|دی|بهمن|اسفند)[\s,]+(\d{1,2}):(\d{2})",
        norm_text
    )
    if m2:
        approx_jy = now_tehran.year - 621 if now_tehran.month > 3 else now_tehran.year - 622
        try:
            gy, gm, gd = jalali_to_gregorian(approx_jy, PERSIAN_MONTHS[m2.group(2)], int(m2.group(1)))
            return datetime(gy, gm, gd, int(m2.group(3)), int(m2.group(4)), tzinfo=TEHRAN_TZ)
        except Exception:
            pass

    if "امروز" in norm_text:
        tm = re.search(r"(\d{1,2}):(\d{2})", norm_text)
        if tm:
            return now_tehran.replace(hour=int(tm.group(1)), minute=int(tm.group(2)), second=0, microsecond=0)

    return None


def fire_webhook_async(callback_url, payload, log_fn=None):
    """ارسال غیرهمگام نتیجه تایید پرداخت به ربات یا سایت متصل"""
    if not callback_url or not callback_url.startswith(("http://", "https://")):
        return

    def _send():
        token = payload.get("token", "")
        api_key = get_api_secret()
        body = dict(payload)
        body["api_key"] = api_key
        try:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                callback_url,
                data=data,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "X-API-Key": api_key,
                    "User-Agent": "CoreinetPay/2.1"
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    conn = get_db()
                    conn.execute(
                        "UPDATE invoices SET webhook_sent = 1, webhook_attempts = webhook_attempts + 1 WHERE token = ?",
                        (token,)
                    )
                    conn.commit()
                    conn.close()
                    if log_fn:
                        log_fn(f"وب‌هوک فاکتور {token} با موفقیت ارسال شد.")
                    return
        except Exception as e:
            if log_fn:
                log_fn(f"خطا در ارسال وب‌هوک {token}: {e}")

        try:
            conn = get_db()
            conn.execute("UPDATE invoices SET webhook_attempts = webhook_attempts + 1 WHERE token = ?", (token,))
            conn.commit()
            conn.close()
        except Exception:
            pass

    threading.Thread(target=_send, daemon=True).start()


# ==================== هسته Playwright درگاه بلوبانک ====================
class CoreinetPayEngine:
    def __init__(self):
        self.loop = asyncio.new_event_loop()
        self.lock = None
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None
        self.ready = False
        self.logs = []
        self.waiting_for_otp = False
        self.bank_status = "starting"  # starting | needs_credentials | waiting_otp | connected | error
        self.creds = self._load_creds()
        self.thread = threading.Thread(target=self._start_loop, daemon=True)
        self.thread.start()
        asyncio.run_coroutine_threadsafe(self._init_browser(), self.loop)

    def _load_creds(self):
        creds = {
            "username": os.getenv("BLU_USERNAME", "").strip(),
            "password": os.getenv("BLU_PASSWORD", "").strip()
        }
        if os.path.exists(CREDS_FILE):
            try:
                with open(CREDS_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if loaded.get("username"):
                        creds["username"] = str(loaded["username"]).strip()
                    if loaded.get("password"):
                        creds["password"] = str(loaded["password"]).strip()
            except Exception:
                pass
        return creds

    def _save_creds(self, username, password):
        self.creds["username"] = (username or "").strip()
        self.creds["password"] = (password or "").strip()
        with open(CREDS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.creds, f, ensure_ascii=False, indent=2)

    def add_log(self, msg):
        ts = datetime.now(TEHRAN_TZ).strftime("%H:%M:%S")
        entry = f"[{ts}] {msg}"
        self.logs.append(entry)
        if len(self.logs) > 70:
            self.logs = self.logs[-70:]
        print(entry, flush=True)

    def _start_loop(self):
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def run_sync(self, coro, timeout=60):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout=timeout)

    async def _wait_until_ready(self):
        for _ in range(70):
            if self.ready and self.page:
                return True
            await asyncio.sleep(0.3)
        return False

    async def _launch_browser(self):
        launch_args = [
            "--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled", "--disable-extensions",
            "--disable-background-networking"
        ]
        # اولویت با Chromium اختصاصی Playwright؛ در صورت نبود، fallback روی مرورگر سیستم
        try:
            return await self.playwright.chromium.launch(headless=True, args=launch_args)
        except Exception as e_default:
            for candidate in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
                if os.path.exists(candidate):
                    self.add_log(f"استفاده از مرورگر سیستم: {candidate}")
                    return await self.playwright.chromium.launch(
                        executable_path=candidate, headless=True, args=launch_args
                    )
            raise RuntimeError(f"مرورگر Chromium یافت نشد. لطفاً playwright install chromium را اجرا کنید. ({e_default})")

    async def _init_browser(self):
        self.lock = asyncio.Lock()
        self.add_log("راه‌اندازی موتور CoreinetPay...")
        try:
            self.playwright = await async_playwright().start()
            self.browser = await self._launch_browser()
            await self._load_context()
            self.ready = True
            asyncio.create_task(self._background_guardian())
        except Exception as e:
            self.bank_status = "error"
            self.add_log(f"خطای بحرانی در راه‌اندازی مرورگر: {e}")

    async def _load_context(self):
        if self.context:
            await self.context.close()
        opts = {
            "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
            "viewport": {"width": 390, "height": 844},
            "device_scale_factor": 1,
            "is_mobile": True,
            "has_touch": True,
            "locale": "fa-IR",
            "timezone_id": "Asia/Tehran",
            "permissions": ["notifications"]
        }
        if os.path.exists(SESSION_FILE):
            opts["storage_state"] = SESSION_FILE
        self.context = await self.browser.new_context(**opts)
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'standalone', {get: () => true});
            const origMatchMedia = window.matchMedia;
            window.matchMedia = function(query) {
                if (query && query.includes('standalone')) {
                    return {
                        matches: true, media: query, onchange: null,
                        addListener: function() {}, removeListener: function() {},
                        addEventListener: function() {}, removeEventListener: function() {},
                        dispatchEvent: function() { return false; }
                    };
                }
                return origMatchMedia.apply(this, arguments);
            };
        """)
        self.page = await self.context.new_page()
        try:
            st = await self._ensure_on_home(force_reload=True)
            await self.page.screenshot(path=DEBUG_IMG)
            if st == "logged_in":
                self.add_log("CoreinetPay با موفقیت در صفحه Home بلوبانک مستقر شد.")
            elif st == "need_otp":
                self.add_log("بلوبانک منتظر کد تایید پیامکی (OTP) است؛ کد را در پنل وارد کنید.")
            elif st == "need_credentials":
                self.add_log("نام کاربری و رمز بلوبانک تنظیم نشده؛ از بخش ورود بلوبانک در همین پنل اقدام کنید.")
        except Exception as e:
            self.bank_status = "error"
            self.add_log(f"خطا در بارگذاری اولیه بلوبانک: {e}")

    async def _background_guardian(self):
        while True:
            await asyncio.sleep(25)
            if not self.ready or self.lock.locked() or self.waiting_for_otp:
                continue
            try:
                conn = get_db()
                unsent = conn.execute("""
                    SELECT * FROM invoices
                    WHERE status='paid' AND callback_url != '' AND webhook_sent = 0 AND webhook_attempts < 5
                    LIMIT 5
                """).fetchall()
                cutoff = (datetime.now(TEHRAN_TZ) - timedelta(seconds=MAX_TX_AGE_SECONDS)).isoformat()
                has_pending = bool(conn.execute(
                    "SELECT 1 FROM invoices WHERE status='pending' AND created_at >= ? LIMIT 1",
                    (cutoff,)
                ).fetchone())
                conn.close()

                for inv in unsent:
                    fire_webhook_async(inv["callback_url"], {
                        "event": "payment.paid",
                        "token": inv["token"],
                        "order_id": inv["order_id"],
                        "user_ref": inv["user_ref"],
                        "base_amount": inv["base_amount"],
                        "paid_amount": inv["unique_amount"],
                        "bank_tx_id": inv["bank_tx_id"],
                        "paid_at": inv["paid_at"]
                    }, log_fn=self.add_log)

                if self.bank_status == "needs_credentials":
                    continue

                if has_pending:
                    await self.verify_pending_batch()
                else:
                    async with self.lock:
                        txt = await self._get_text()
                        triggers = [
                            "ورود به بلو", "رمز عبور", "حساب بلو دارم", "نوتیفیکیشن",
                            "حساب تجاری", "به کارتان می‌رسید", "مشکلی پیش آمد",
                            "تلاش دوباره", "تلاش مجدد", "خطا در ارتباط"
                        ]
                        if any(k in txt for k in triggers):
                            self.add_log("نگهبان پس‌زمینه: بازگشت خودکار به صفحه Home...")
                            await self._ensure_on_home(force_reload=False)
                            await self.page.screenshot(path=DEBUG_IMG)
            except Exception:
                pass

    async def _click_xy(self, x, y, wait_sec=0.25):
        try:
            await self.page.touchscreen.tap(int(x), int(y))
        except Exception:
            try:
                await self.page.mouse.click(int(x), int(y))
            except Exception:
                pass
        if wait_sec > 0:
            await asyncio.sleep(wait_sec)

    async def _get_text(self):
        try:
            return await self.page.evaluate("() => document.body ? document.body.innerText : ''")
        except Exception:
            return ""

    async def _is_home(self, txt=None):
        txt = txt if txt is not None else await self._get_text()
        blocked = [
            "حساب تجاری", "به کارتان می‌رسید", "قبول قوانین و شرایط",
            "نوتیفیکیشن", "مشکلی پیش آمد", "تلاش دوباره", "تلاش مجدد",
            "افزایش موجودی", "موجودی پس از تراکنش", "یادداشت یا #هشتگ"
        ]
        if any(b in txt for b in blocked):
            return False
        return ("باکس" in txt and "گزارش مالی" in txt) or ("شارژ حساب" in txt and "موجودی" in txt)

    async def _is_otp(self, txt=None):
        txt = txt if txt is not None else await self._get_text()
        keywords = [
            "کد تایید", "کد تأیید", "کد پیامک", "ارسال مجدد کد",
            "کد ۵ رقمی", "کد ۶ رقمی", "کد ارسال شده", "پیامک شده"
        ]
        return any(k in txt for k in keywords)

    async def _smart_tap(self, targets, wait_sec=0.35):
        coords = await self.page.evaluate("""
            (targets) => {
                const els = Array.from(document.querySelectorAll('button, a, div, span, li, p'));
                let best = null, bestArea = 9999999;
                for (const t of targets) {
                    for (const el of els) {
                        const txt = (el.innerText || '').trim();
                        if (txt === t || (txt.includes(t) && txt.length <= t.length + 12)) {
                            const r = el.getBoundingClientRect();
                            const area = r.width * r.height;
                            if (r.width > 15 && r.height >= 12 && r.height <= 120 && r.top >= 5 && r.top <= 840 && area < bestArea) {
                                const cx = Math.round(r.left + r.width / 2), cy = Math.round(r.top + r.height / 2);
                                const topEl = document.elementFromPoint(cx, cy);
                                if (topEl && (topEl === el || el.contains(topEl) || topEl.contains(el))) {
                                    best = {x: cx, y: cy}; bestArea = area;
                                }
                            }
                        }
                    }
                    if (best) return best;
                }
                return null;
            }
        """, targets)
        if coords:
            await self._click_xy(coords["x"], coords["y"], wait_sec)
            return True
        return False

    async def _wait_render(self, max_sec=10):
        for _ in range(int(max_sec * 5)):
            txt = (await self._get_text()).strip()
            if len(txt) > 10 and "در حال دریافت اطلاعات" not in txt and "درحال دریافت اطلاعات" not in txt and "لطفا صبر کنید" not in txt:
                return txt
            await asyncio.sleep(0.2)
        return await self._get_text()

    async def _dismiss_modals(self):
        txt = await self._get_text()
        if any(e in txt for e in ["مشکلی پیش آمد", "تلاش دوباره", "تلاش مجدد", "خطا در ارتباط"]):
            self.add_log("رفع خودکار خطای موقت بلوبانک...")
            if not await self._smart_tap(["تلاش دوباره", "تلاش مجدد", "امتحان مجدد", "بروزرسانی"], wait_sec=0.8):
                await self.page.goto(BLU_URL, wait_until="domcontentloaded", timeout=30000)
            await self._wait_render(8)
            txt = await self._get_text()

        if "نوتیفیکیشن" in txt or "الان نه" in txt:
            if not await self._smart_tap(["الان نه!", "الان نه", "بعدا"], wait_sec=0.4):
                await self._click_xy(195, 790, 0.3)
            await self.context.storage_state(path=SESSION_FILE)
            txt = await self._get_text()

        if any(p in txt for p in ["حساب تجاری", "به کارتان می‌رسید", "قبول قوانین و شرایط", "قوانین و شرایط را خواندم"]):
            self.add_log("بستن صفحه «حساب تجاری» و بازگشت به Home...")
            await self.page.goto(BLU_URL, wait_until="domcontentloaded", timeout=30000)
            await self._wait_render(8)

    async def _type_in(self, loc, val):
        try:
            await loc.click(force=True, timeout=1500)
            await loc.fill("")
        except Exception:
            await self.page.keyboard.press("Control+A")
            await self.page.keyboard.press("Backspace")
        await loc.press_sequentially(str(val).strip(), delay=18)
        await asyncio.sleep(0.1)

    async def _ensure_on_home(self, force_reload=False):
        if force_reload or "blubank.com" not in self.page.url:
            if "blubank.com" in self.page.url:
                await self.page.reload(wait_until="domcontentloaded", timeout=30000)
            else:
                await self.page.goto(BLU_URL, wait_until="domcontentloaded", timeout=30000)

        txt = await self._wait_render(10)
        await self._dismiss_modals()
        txt = await self._get_text()

        if await self._is_home(txt):
            self.waiting_for_otp = False
            self.bank_status = "connected"
            return "logged_in"

        if await self._is_otp(txt):
            self.waiting_for_otp = True
            self.bank_status = "waiting_otp"
            return "need_otp"

        if not self.creds.get("username") or not self.creds.get("password"):
            self.bank_status = "needs_credentials"
            return "need_credentials"

        if "حساب بلو دارم" in txt:
            await self._smart_tap(["حساب بلو دارم"], wait_sec=0.6)
            txt = await self._wait_render(8)

        vis_inputs = await self.page.locator("input:visible").all()
        if any(k in txt for k in ["ورود به بلو", "رمز عبور", "نام کاربری"]) and len(vis_inputs) >= 1:
            if len(vis_inputs) >= 2:
                self.add_log("در حال ورود خودکار به بلوبانک...")
                await self._type_in(vis_inputs[0], self.creds["username"])
                await self._type_in(vis_inputs[1], self.creds["password"])
            else:
                self.add_log("بازگشایی خودکار قفل سشن بلوبانک...")
                await self._type_in(vis_inputs[0], self.creds["password"])

            if not await self._smart_tap(["ورود به بلو", "ورود", "ادامه"], wait_sec=0.45):
                await self.page.keyboard.press("Enter")

            for _ in range(55):
                await asyncio.sleep(0.2)
                t_now = await self._get_text()
                if "نوتیفیکیشن" in t_now or "الان نه" in t_now:
                    await self._dismiss_modals()
                    break
                if await self._is_home(t_now):
                    break
                if await self._is_otp(t_now):
                    self.waiting_for_otp = True
                    self.bank_status = "waiting_otp"
                    await self.page.screenshot(path=DEBUG_IMG)
                    self.add_log("کد تایید پیامکی (OTP) از طرف بلوبانک ارسال شد؛ لطفاً کد را وارد کنید.")
                    return "need_otp"

            await self._wait_render(8)
            await self._dismiss_modals()
            await self.context.storage_state(path=SESSION_FILE)

        txt_end = await self._get_text()
        if await self._is_otp(txt_end):
            self.waiting_for_otp = True
            self.bank_status = "waiting_otp"
            return "need_otp"

        if not await self._is_home(txt_end) and "باز کردن حساب" not in txt_end and "حساب تجاری" not in txt_end:
            await self._click_xy(HOME_TAB_XY[0], HOME_TAB_XY[1], wait_sec=0.45)

        if await self._is_home():
            self.waiting_for_otp = False
            self.bank_status = "connected"
            await self.context.storage_state(path=SESSION_FILE)
            return "logged_in"

        self.bank_status = "needs_credentials"
        return "need_login"

    async def _wait_tx_loaded(self, max_sec=6.0):
        for _ in range(int(max_sec * 6)):
            txt = normalize_text(await self._get_text())
            if re.search(r"\d{1,2}:\d{2}", txt) and txt.count("ریال") >= 2:
                return True
            if any(e in txt for e in ["مشکلی پیش آمد", "تلاش دوباره", "تلاش مجدد"]):
                return False
            await asyncio.sleep(0.16)
        return False

    async def _extract_rows(self):
        return await self.page.evaluate(r"""
            () => {
                const res = [], seen = new Set();
                for (const el of document.querySelectorAll('div, li, a')) {
                    const r = el.getBoundingClientRect();
                    if (r.top < 75 || r.top > 790 || r.height < 40 || r.height > 120 || r.width < 250) continue;
                    const txt = (el.innerText || '').trim();
                    if (!txt.includes('ریال')) continue;
                    const rm = txt.match(/ریال/g);
                    if (!rm || rm.length !== 1) continue;
                    const tm = txt.match(/[0-9۰-۹٠-٩]{1,2}:[0-9۰-۹٠-٩]{2}/g);
                    if (!tm || tm.length !== 1) continue;
                    const key = txt.replace(/\s+/g, ' ');
                    if (!seen.has(key)) { seen.add(key); res.push(key); }
                }
                return res;
            }
        """) or []

    async def scan_incoming(self, target_rials=None):
        if await self._ensure_on_home(force_reload=True) != "logged_in":
            return []
        if not await self._wait_tx_loaded(6.0):
            await self._dismiss_modals()
            await self._wait_tx_loaded(4.0)

        now_t = datetime.now(TEHRAN_TZ)
        seen_raw, valid_txs = set(), []
        scroll_step = 0

        for scroll_step in range(3):
            rows = await self._extract_rows()
            for raw in rows:
                if raw in seen_raw:
                    continue
                seen_raw.add(raw)
                norm = normalize_text(raw)
                if any(b in norm for b in REJECTED_OUTGOING_TITLES):
                    continue
                matched_title = next((g for g in ALLOWED_INCOMING_TITLES if g in norm), None)
                if not matched_title:
                    continue
                am = re.search(r"([\d,]+)\s*ریال", norm)
                if not am:
                    continue
                amt_rials = int(re.sub(r"\D", "", am.group(1)))
                if amt_rials <= 0:
                    continue
                tx_dt = parse_blu_tx_datetime(norm, now_t)
                if not tx_dt:
                    continue
                age_sec = (now_t - tx_dt).total_seconds()
                if -300 <= age_sec <= MAX_TX_AGE_SECONDS:
                    valid_txs.append({
                        "title": matched_title,
                        "amount_rials": amt_rials,
                        "age_minutes": int(max(0, age_sec) // 60),
                        "signature": f"BLU-{amt_rials}-{tx_dt.strftime('%Y%m%d%H%M')}"
                    })

            if target_rials and any(t["amount_rials"] == target_rials for t in valid_txs):
                break
            if scroll_step < 2:
                try:
                    await self.page.mouse.move(195, 560)
                    await self.page.mouse.wheel(0, 340)
                    await asyncio.sleep(0.28)
                except Exception:
                    break

        if scroll_step > 0:
            try:
                await self.page.mouse.wheel(0, -800)
            except Exception:
                pass
        await self.page.screenshot(path=DEBUG_IMG)
        return valid_txs

    def _mark_paid_and_notify(self, conn, inv_row, tx):
        now_iso = datetime.now(TEHRAN_TZ).isoformat()
        conn.execute(
            "UPDATE invoices SET status='paid', bank_tx_id=?, paid_at=? WHERE id=?",
            (tx["signature"], now_iso, inv_row["id"])
        )
        conn.commit()
        self.add_log(f"تایید موفق فاکتور {inv_row['token']} (سفارش {inv_row['order_id']}): {inv_row['unique_amount']:,} تومان")
        if inv_row["callback_url"]:
            fire_webhook_async(inv_row["callback_url"], {
                "event": "payment.paid",
                "token": inv_row["token"],
                "order_id": inv_row["order_id"],
                "user_ref": inv_row["user_ref"],
                "base_amount": inv_row["base_amount"],
                "paid_amount": inv_row["unique_amount"],
                "bank_tx_id": tx["signature"],
                "paid_at": now_iso
            }, log_fn=self.add_log)

    async def verify_by_token(self, token):
        if not await self._wait_until_ready():
            return {"ok": False, "status": "error", "message": "موتور درگاه هنوز در حال راه‌اندازی است."}
        async with self.lock:
            now_t = datetime.now(TEHRAN_TZ)
            conn = get_db()
            inv = conn.execute("SELECT * FROM invoices WHERE token = ?", (token,)).fetchone()
            if not inv:
                conn.close()
                return {"ok": False, "status": "not_found", "message": "فاکتور یافت نشد."}

            if inv["status"] == "paid":
                conn.close()
                return {
                    "ok": True,
                    "status": "paid",
                    "token": inv["token"],
                    "order_id": inv["order_id"],
                    "user_ref": inv["user_ref"],
                    "base_amount": inv["base_amount"],
                    "paid_amount": inv["unique_amount"],
                    "bank_tx_id": inv["bank_tx_id"],
                    "paid_at": inv["paid_at"],
                    "message": "این فاکتور قبلاً پرداخت و تایید شده است."
                }

            req_dt = datetime.fromisoformat(inv["created_at"])
            if req_dt.tzinfo is None:
                req_dt = req_dt.replace(tzinfo=TEHRAN_TZ)
            if (now_t - req_dt).total_seconds() > MAX_TX_AGE_SECONDS:
                conn.execute("UPDATE invoices SET status='expired' WHERE id=?", (inv["id"],))
                conn.commit()
                conn.close()
                return {"ok": False, "status": "expired", "message": "مهلت ۲ ساعته این فاکتور به پایان رسیده است."}

            target_rials = inv["unique_amount"] * 10
            txs = await self.scan_incoming(target_rials=target_rials)

            for tx in txs:
                if tx["amount_rials"] == target_rials:
                    used = conn.execute("SELECT 1 FROM invoices WHERE bank_tx_id=?", (tx["signature"],)).fetchone()
                    if not used:
                        try:
                            self._mark_paid_and_notify(conn, inv, tx)
                            conn.close()
                            return {
                                "ok": True,
                                "status": "paid",
                                "token": inv["token"],
                                "order_id": inv["order_id"],
                                "user_ref": inv["user_ref"],
                                "base_amount": inv["base_amount"],
                                "paid_amount": inv["unique_amount"],
                                "bank_tx_id": tx["signature"],
                                "message": f"پرداخت شما ({tx['title']}) به مبلغ {inv['unique_amount']:,} تومان با موفقیت تایید شد."
                            }
                        except sqlite3.IntegrityError:
                            continue

            conn.close()
            return {
                "ok": False,
                "status": "pending",
                "message": f"هنوز واریزی دقیقی به مبلغ {inv['unique_amount']:,} تومان ({target_rials:,} ریال) در ۲ ساعت اخیر یافت نشد."
            }

    async def verify_pending_batch(self):
        async with self.lock:
            now_t = datetime.now(TEHRAN_TZ)
            cutoff = (now_t - timedelta(seconds=MAX_TX_AGE_SECONDS)).isoformat()
            conn = get_db()
            conn.execute("UPDATE invoices SET status='expired' WHERE status='pending' AND created_at < ?", (cutoff,))
            conn.commit()
            pendings = conn.execute("SELECT * FROM invoices WHERE status='pending' AND created_at >= ?", (cutoff,)).fetchall()
            if not pendings:
                conn.close()
                return
            txs = await self.scan_incoming()
            for inv in pendings:
                target_rials = inv["unique_amount"] * 10
                for tx in txs:
                    if tx["amount_rials"] == target_rials:
                        if not conn.execute("SELECT 1 FROM invoices WHERE bank_tx_id=?", (tx["signature"],)).fetchone():
                            try:
                                self._mark_paid_and_notify(conn, inv, tx)
                            except sqlite3.IntegrityError:
                                pass
                            break
            conn.close()

    # --- متدهای کنسول مدیریت ---
    def _state_payload(self, status="success", message=""):
        return {
            "status": status,
            "message": message,
            "logs": self.logs,
            "waiting_for_otp": self.waiting_for_otp,
            "bank_status": self.bank_status
        }

    async def capture_frame(self):
        if not self.ready or not self.page:
            return self._state_payload("loading", "موتور در حال راه‌اندازی است...")
        async with self.lock:
            txt = await self._get_text()
            if await self._is_otp(txt):
                self.waiting_for_otp = True
                self.bank_status = "waiting_otp"
            elif await self._is_home(txt):
                self.waiting_for_otp = False
                self.bank_status = "connected"
            await self.page.screenshot(path=DEBUG_IMG)
            return self._state_payload("success")

    async def remote_click(self, x, y):
        if not await self._wait_until_ready():
            return self._state_payload("error", "مرورگر آماده نیست.")
        async with self.lock:
            await self._click_xy(x, y, 0.45)
            await self.context.storage_state(path=SESSION_FILE)
            await self.page.screenshot(path=DEBUG_IMG)
            return self._state_payload("success", f"کلیک در ({x}, {y}) انجام شد.")

    async def remote_type(self, text, press_enter=False):
        if not await self._wait_until_ready():
            return self._state_payload("error", "مرورگر آماده نیست.")
        async with self.lock:
            if text:
                await self.page.keyboard.type(str(text), delay=20)
            if press_enter:
                await self.page.keyboard.press("Enter")
            await asyncio.sleep(0.35)
            await self.context.storage_state(path=SESSION_FILE)
            await self.page.screenshot(path=DEBUG_IMG)
            return self._state_payload("success", "متن در مرورگر تایپ شد.")

    async def remote_action(self, act):
        if not await self._wait_until_ready():
            return self._state_payload("error", "مرورگر آماده نیست.")
        async with self.lock:
            if act == "goto_blu":
                await self._ensure_on_home(force_reload=True)
            elif act == "scan_now":
                txs = await self.scan_incoming()
                for t in txs:
                    self.add_log(f"واریزی مجاز: «{t['title']}» | {t['amount_rials']:,} ریال ({t['age_minutes']} دقیقه پیش)")
                if not txs:
                    self.add_log("اسکن دستی انجام شد: واریزی جدیدی در ۲ ساعت اخیر نبود.")
            elif act == "save_session":
                await self.context.storage_state(path=SESSION_FILE)
                self.add_log("سشن فعلی در blu_session.json ذخیره شد.")
            elif act == "reset_session":
                if os.path.exists(SESSION_FILE):
                    os.remove(SESSION_FILE)
                self.waiting_for_otp = False
                self.bank_status = "needs_credentials"
                await self._load_context()
                self.add_log("سشن قبلی پاک شد؛ آماده ورود مجدد.")
            await self.page.screenshot(path=DEBUG_IMG)
            return self._state_payload("success", "عملیات با موفقیت انجام شد.")

    async def login_smart(self, username, password):
        if not await self._wait_until_ready():
            return self._state_payload("error", "مرورگر آماده نیست.")
        async with self.lock:
            self._save_creds(username, password)
            st = await self._ensure_on_home(force_reload=True)
            await self.page.screenshot(path=DEBUG_IMG)
            if st == "need_otp":
                return self._state_payload("need_otp", "کد پیامکی (OTP) از طرف بلوبانک ارسال شد؛ آن را در کادر زیر وارد کنید.")
            if st == "logged_in":
                return self._state_payload("logged_in", "ورود موفق! سشن ذخیره شد و درگاه آماده اسکن است.")
            return self._state_payload(st, "وضعیت بررسی شد؛ تصویر زنده مرورگر را مشاهده کنید.")

    async def submit_otp(self, otp_code):
        if not await self._wait_until_ready():
            return self._state_payload("error", "مرورگر آماده نیست.")
        async with self.lock:
            code_clean = normalize_text(otp_code).replace(" ", "")
            if not code_clean:
                return self._state_payload("error", "لطفاً کد پیامکی را وارد کنید.")

            vis = await self.page.locator("input:visible").all()
            if len(vis) == 1:
                await self._type_in(vis[0], code_clean)
            elif len(vis) >= 4 and len(code_clean) == len(vis):
                for idx, ch in enumerate(code_clean):
                    await self._type_in(vis[idx], ch)
            else:
                if vis:
                    try:
                        await vis[0].click(force=True, timeout=1500)
                    except Exception:
                        pass
                await self.page.keyboard.type(code_clean, delay=35)

            await asyncio.sleep(0.4)
            await self._smart_tap(["تایید", "تأیید", "ورود", "ادامه"], wait_sec=1.5)
            await self._wait_render(8)
            await self._dismiss_modals()
            await self.context.storage_state(path=SESSION_FILE)

            if await self._is_home():
                self.waiting_for_otp = False
                self.bank_status = "connected"
                self.add_log("تایید OTP موفق بود و سشن دائمی بلوبانک ذخیره شد.")
                await self.page.screenshot(path=DEBUG_IMG)
                return self._state_payload("success", "کد تایید شد و سشن بلوبانک با موفقیت ذخیره گردید!")

            await self.page.screenshot(path=DEBUG_IMG)
            return self._state_payload("pending", "کد ارسال شد؛ اگر هنوز وارد صفحه اصلی نشده، تصویر زنده را بررسی کنید.")


engine = CoreinetPayEngine()


# ==================== قالب صفحات احراز هویت ادمین (Setup & Login) ====================
AUTH_HTML = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }} | CoreinetPay</title>
    <link rel="stylesheet" href="/static/style.css?v=4">
</head>
<body>
<div class="auth-page">
    <div class="glass-card auth-card">
        <div class="auth-head">
            <div class="auth-icon">
                <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1">
                    <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
                    <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
                </svg>
            </div>
            <h1 class="auth-title">{{ title }}</h1>
            <p class="auth-sub">{{ subtitle }}</p>
        </div>

        {% if error %}
        <div class="alert-box alert-visible alert-err" style="margin-top:0; margin-bottom:16px;">{{ error }}</div>
        {% endif %}

        <form method="POST">
            <div class="field-group">
                <label class="field-label">{{ 'رمز عبور جدید مدیر (حداقل ۸ کاراکتر)' if mode == 'setup' else 'رمز عبور پنل مدیریت' }}</label>
                <input type="password" name="password" required minlength="{{ 8 if mode == 'setup' else 1 }}" autofocus placeholder="••••••••" style="direction:ltr; text-align:center;">
            </div>

            {% if mode == 'setup' %}
            <div class="field-group">
                <label class="field-label">تکرار رمز عبور مدیر</label>
                <input type="password" name="confirm_password" required minlength="8" placeholder="••••••••" style="direction:ltr; text-align:center;">
            </div>
            {% endif %}

            <button type="submit" class="btn-primary" style="margin-top:6px;">
                {{ 'ثبت رمز عبور و ورود به پنل' if mode == 'setup' else 'ورود امن به کنسول مدیریت' }}
            </button>
        </form>
    </div>
</div>
</body>
</html>
"""


# ==================== صفحه پرداخت اختصاصی ۳ گام (/pay/<token>) ====================
PAY_PAGE_HTML = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>کارت‌به‌کارت امن | {{ store_name }}</title>
    <link rel="stylesheet" href="/static/style.css?v=4">
</head>
<body>
<div class="pay-page">
    <header class="cp-header">
        <div class="cp-header-inner">
            <div class="cp-brand">
                <div class="cp-brand-icon">
                    <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
                        <rect width="20" height="14" x="2" y="5" rx="2"></rect>
                        <line x1="2" x2="22" y1="10" y2="10"></line>
                    </svg>
                </div>
                <div>
                    <div class="cp-brand-title">کارت‌به‌کارت امن</div>
                    <div class="cp-brand-sub font-mono">COREINET-PAY DIRECT GATEWAY</div>
                </div>
            </div>
            <div class="cp-header-badges">
                <div class="cp-store-pill">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"></path></svg>
                    <span>فروشگاه: {{ store_name }}</span>
                </div>
                <div class="cp-shield-pill">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"></path><path d="m9 12 2 2 4-4"></path></svg>
                    <span>تطبیق هوشمند بانکی</span>
                </div>
            </div>
        </div>
    </header>

    <main class="cp-main">
        {% if inv.status == 'paid' %}
        <div class="glass-card state-card">
            <div class="state-icon state-icon-paid">
                <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M20 6 9 17l-5-5"></path></svg>
            </div>
            <h2 style="font-size:18px; font-weight:900; color:#34d399; margin-bottom:8px;">پرداخت با موفقیت تایید شد</h2>
            <p style="font-size:13px; color:var(--text-dim); margin-bottom:18px;">
                مبلغ <strong class="font-mono" style="color:#fff;">{{ "{:,}".format(inv.unique_amount * 10) }} ریال</strong> ({{ "{:,}".format(inv.unique_amount) }} تومان) برای سفارش <strong class="font-mono" style="color:var(--accent-ice);">#{{ inv.order_id or inv.token }}</strong> ثبت و تایید گردید.
            </p>
            {% if inv.return_url %}
            <a href="{{ inv.return_url }}" class="btn-primary">بازگشت به فروشگاه / ربات</a>
            {% endif %}
        </div>

        {% elif inv.status == 'expired' %}
        <div class="glass-card state-card">
            <div class="state-icon state-icon-exp">
                <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
            </div>
            <h2 style="font-size:17px; font-weight:900; color:#ff6b6b; margin-bottom:8px;">مهلت پرداخت به پایان رسید</h2>
            <p style="font-size:13px; color:var(--text-dim); margin-bottom:18px;">
                بازه ۲ ساعته این فاکتور منقضی شده است. لطفاً مجدداً لینک پرداخت جدید دریافت کنید.
            </p>
            {% if inv.return_url %}
            <a href="{{ inv.return_url }}" class="btn-primary">بازگشت به فروشگاه / ربات</a>
            {% endif %}
        </div>

        {% else %}
        <div class="cp-grid">
            <aside class="cp-side-col">
                <div class="glass-card">
                    <div class="side-top">
                        <div>
                            <div class="side-lbl">کد رهگیری سفارش</div>
                            <div class="side-code font-mono">CP-{{ inv.order_id or inv.token[3:9]|upper }}</div>
                        </div>
                        <div style="text-align:left;">
                            <div class="side-lbl">مهلت پرداخت</div>
                            <div class="side-timer font-mono">
                                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>
                                <span id="countdown">--:--:--</span>
                            </div>
                        </div>
                    </div>

                    {% if inv.description %}
                    <div style="font-size:11.5px; color:var(--accent-ice); background:rgba(156,201,255,0.05); border:1px solid var(--border); padding:9px 12px; border-radius:10px; margin-bottom:16px;">
                        {{ inv.description }}
                    </div>
                    {% endif %}

                    <div class="guide-title">
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="#fbbf24" stroke-width="2.2"><path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z"></path></svg>
                        <span>راهنمای ۳ گام تا پرداخت موفق:</span>
                    </div>

                    <div class="guide-list">
                        <div class="guide-item">
                            <span class="guide-num">۱</span>
                            <p><strong>مبلغ دقیق ریالی</strong> را کپی کنید.</p>
                        </div>
                        <div class="guide-item">
                            <span class="guide-num">۲</span>
                            <p>به <strong>شماره کارت مقصد</strong> در همراه بانک واریز کنید.</p>
                        </div>
                        <div class="guide-item">
                            <span class="guide-num guide-num-green">۳</span>
                            <p>سفارش <strong class="text-green">به صورت آنی و خودکار</strong> تایید می‌شود.</p>
                        </div>
                    </div>

                    <div class="side-footer">
                        <span dir="ltr" class="font-mono" style="font-size:11.5px;">ID: {{ inv.user_ref or inv.token[:10] }}</span>
                        <span class="side-verified">ثبت شد ✓</span>
                    </div>
                </div>
            </aside>

            <section class="cp-steps-col">
                <div class="glass-card step-card-featured">
                    <div class="step-head">
                        <span class="step-badge">۱</span>
                        <div>
                            <div class="step-title-row">
                                <span class="step-title">گام اول: کپی مبلغ دقیق ریالی</span>
                                <span class="step-tag">تطبیق یکتا</span>
                            </div>
                            <p class="step-sub">مبلغ زیر را کپی کرده و در برنامه همراه بانک وارد کنید</p>
                        </div>
                    </div>

                    <div class="amount-box">
                        <div>
                            <div class="amount-rial font-mono">
                                <span>{{ "{:,}".format(inv.unique_amount * 10) }}</span>
                                <span class="amount-rial-unit">ریال</span>
                            </div>
                            <div class="amount-toman">
                                معادل تومانی: <strong class="font-mono">{{ "{:,}".format(inv.unique_amount) }} تومان</strong>
                            </div>
                        </div>
                        <div class="amount-actions">
                            <button type="button" class="btn-primary" onclick="copyVal('{{ inv.unique_amount * 10 }}', 'مبلغ دقیق ریالی کپی شد!')">
                                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect width="14" height="14" x="8" y="8" rx="2"></rect><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"></path></svg>
                                <span>کپی مبلغ دقیق (<span class="font-mono">{{ "{:,}".format(inv.unique_amount * 10) }}</span> ریال)</span>
                            </button>
                            <button type="button" class="btn-secondary" onclick="copyVal('{{ inv.unique_amount }}', 'مبلغ دقیق تومانی کپی شد!')">
                                کپی به تومان (<span class="font-mono">{{ "{:,}".format(inv.unique_amount) }}</span>)
                            </button>
                        </div>
                    </div>

                    <div class="warn-callout">
                        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line></svg>
                        <p><strong>توجه:</strong> رقم‌های آخر مبلغ (مبلغ یکتا) مخصوص سفارش شماست. واریز دقیق همین مبلغ باعث شناسایی و تسویه خودکار می‌شود.</p>
                    </div>
                </div>

                <div class="glass-card">
                    <div class="step-head">
                        <span class="step-badge">۲</span>
                        <div>
                            <div class="step-title">گام دوم: واریز به کارت بانکی فروشگاه</div>
                            <p class="step-sub">انتقال کارت‌به‌کارت را در همراه بانک به این حساب انجام دهید</p>
                        </div>
                    </div>

                    <div class="bank-card-wrap">
                        <div class="bank-card">
                            <div class="bc-top">
                                <div class="bc-bank-info">
                                    <div class="bc-bank-logo">blu</div>
                                    <div>
                                        <div class="bc-bank-name">بانک سامان (بلوبانک)</div>
                                        <div class="bc-bank-sub">کارت نقدی بانکی • شتاب</div>
                                    </div>
                                </div>
                                <div class="bc-nfc">
                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="transform:rotate(90deg);"><path d="M12 20h.01"></path><path d="M2 8.82a15 15 0 0 1 20 0"></path><path d="M5 12.859a10 10 0 0 1 14 0"></path><path d="M8.5 16.429a5 5 0 0 1 7 0"></path></svg>
                                </div>
                            </div>

                            <div class="bc-mid">
                                <div class="bc-chip">
                                    <span></span><span></span><span></span>
                                    <span></span><span></span><span></span>
                                </div>
                            </div>

                            <div class="bc-bottom">
                                <div class="bc-number font-mono">{{ dest_card_spaced }}</div>
                                <div class="bc-footer">
                                    <div>
                                        <div class="bc-owner-lbl">صاحب کارت</div>
                                        <div class="bc-owner-name">{{ dest_owner }}</div>
                                    </div>
                                    <div class="bc-shetab">
                                        <span class="bc-shetab-dot"></span>
                                        <span>شتاب</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <button type="button" class="btn-primary" onclick="copyVal('{{ dest_card }}', 'شماره کارت ۱۶ رقمی کپی شد!')">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect width="14" height="14" x="8" y="8" rx="2"></rect><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"></path></svg>
                        <span>کپی شماره کارت <span class="font-mono" dir="ltr">({{ dest_card_spaced }})</span></span>
                    </button>
                </div>

                <div class="glass-card step-card-radar">
                    <div class="step-head">
                        <span class="step-badge step-badge-green">۳</span>
                        <div>
                            <div class="step-title" style="color:#34d399;">گام سوم: تایید آنی و صدور فاکتور</div>
                            <p class="step-sub">نیازی به ارسال فیش یا تماس با فروشگاه نیست</p>
                        </div>
                    </div>

                    <div class="radar-box">
                        <div class="radar-dot-wrap">
                            <span class="radar-ping"></span>
                            <span class="radar-core"></span>
                        </div>
                        <div class="radar-text">
                            <strong>رادار هوشمند بانکی فعال است:</strong> به محض واریز در اپلیکیشن همراه بانک شما، این صفحه خودکار سبز شده و سفارش تایید می‌شود.
                        </div>
                    </div>

                    <button type="button" id="verifyBtn" class="btn-verify-green" onclick="verifyNow()">
                        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>
                        <span>واریز کردم (بررسی فوری همین الان)</span>
                    </button>

                    <div id="msgBox" class="alert-box"></div>
                </div>
            </section>
        </div>
        {% endif %}
    </main>

    <footer class="cp-footer">
        <div class="cp-footer-inner">
            <span>پرداخت مستقیم به کارت فروشگاه • بدون واسطه و بدون کارمزد اضافه</span>
            <span class="font-mono" dir="ltr">COREINET-PAY DIRECT GATEWAY</span>
        </div>
    </footer>
</div>

<div id="copyToast" class="copy-toast"></div>

<script>
const TOKEN = "{{ inv.token }}";
const RETURN_URL = "{{ inv.return_url or '' }}";
let remaining = {{ remaining_seconds }};
let toastTimer = null;

function showToast(msg) {
    const t = document.getElementById('copyToast');
    t.innerText = '✓ ' + msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 2400);
}

function showMsg(text, ok) {
    const b = document.getElementById('msgBox');
    if (!b) return;
    b.className = 'alert-box alert-visible ' + (ok ? 'alert-ok' : 'alert-err');
    b.innerText = text;
}

function copyVal(v, msg) {
    const str = String(v);
    if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(str).then(() => showToast(msg)).catch(() => fallbackCopy(str, msg));
    } else {
        fallbackCopy(str, msg);
    }
}

function fallbackCopy(str, msg) {
    const ta = document.createElement('textarea');
    ta.value = str;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus();
    ta.select();
    try { document.execCommand('copy'); showToast(msg); } catch (e) {}
    document.body.removeChild(ta);
}

if (document.getElementById('countdown')) {
    const tEl = document.getElementById('countdown');
    const tick = () => {
        if (remaining <= 0) { tEl.innerText = '00:00:00'; return; }
        const h = String(Math.floor(remaining / 3600)).padStart(2, '0');
        const m = String(Math.floor((remaining % 3600) / 60)).padStart(2, '0');
        const s = String(remaining % 60).padStart(2, '0');
        tEl.innerText = `${h}:${m}:${s}`;
        remaining--;
    };
    tick();
    setInterval(tick, 1000);

    setInterval(async () => {
        try {
            const r = await fetch('/api/public/status/' + TOKEN);
            const d = await r.json();
            if (d.status === 'paid') {
                if (RETURN_URL) window.location.href = RETURN_URL;
                else location.reload();
            }
        } catch (e) {}
    }, 10000);
}

async function verifyNow() {
    const btn = document.getElementById('verifyBtn');
    btn.disabled = true;
    btn.innerText = 'در حال بررسی واریزی در بلوبانک...';
    try {
        const res = await fetch('/api/public/verify/' + TOKEN, { method: 'POST' });
        const data = await res.json();
        if (data.status === 'paid') {
            showMsg(data.message, true);
            setTimeout(() => {
                if (RETURN_URL) window.location.href = RETURN_URL;
                else location.reload();
            }, 1400);
        } else {
            showMsg(data.message, false);
        }
    } catch (e) {
        showMsg('خطا در ارتباط با سرور.', false);
    } finally {
        btn.disabled = false;
        btn.innerText = 'واریز کردم (بررسی فوری همین الان)';
    }
}
</script>
</body>
</html>
"""


# ==================== کنسول مدیریت امن (/admin) ====================
ADMIN_HTML = r"""
<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>کنسول مدیریت CoreinetPay</title>
    <link rel="stylesheet" href="/static/style.css?v=4">
</head>
<body>
<header class="cp-header">
    <div class="cp-header-inner">
        <div class="cp-brand">
            <div class="cp-brand-icon">
                <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>
            </div>
            <div>
                <div class="cp-brand-title">کنسول مدیریت CoreinetPay</div>
                <div class="cp-brand-sub font-mono">SECURE GATEWAY CONSOLE</div>
            </div>
        </div>
        <div class="cp-header-badges">
            <span id="bankStatusPill" class="status-pill status-pill-warn">در حال بررسی...</span>
            <a href="/admin/logout" class="btn-danger">خروج</a>
        </div>
    </div>
</header>

<main class="admin-shell">
    <div class="admin-grid">
        <!-- ستون نمایشگر زنده مرورگر -->
        <div class="glass-card" style="display:flex; flex-direction:column; align-items:center;">
            <div class="section-title" style="width:100%;">
                <span>نمایشگر زنده بلوبانک</span>
                <span style="font-size:11px; color:var(--text-dim); font-weight:500;">کلیک مستقیم فعال</span>
            </div>
            <div class="screen-wrap" onclick="handleClick(event)">
                <img id="liveImg" src="/debug.png?t=1" alt="Live Blubank Browser">
                <div id="clickDot" class="click-dot"></div>
            </div>
            <div class="btn-grid" style="width:100%;">
                <button class="btn-secondary" onclick="refreshFrame()">بروزرسانی تصویر</button>
                <button class="btn-secondary" id="autoBtn" onclick="toggleAuto()">پخش زنده خودکار</button>
                <button class="btn-primary" style="grid-column: span 2;" onclick="sendAction('scan_now')">اسکن فوری تراکنش‌های ۲ ساعت اخیر</button>
                <button class="btn-secondary" onclick="sendAction('goto_blu')">بازگشت به Home</button>
                <button class="btn-secondary" onclick="sendAction('save_session')">ذخیره دستی سشن</button>
            </div>
        </div>

        <!-- ستون تب‌های مدیریت -->
        <div class="glass-card">
            <div class="adm-tabs">
                <button class="adm-tab-btn active" onclick="switchTab('bank', this)">ورود بلوبانک و OTP</button>
                <button class="adm-tab-btn" onclick="switchTab('settings', this)">تنظیمات درگاه</button>
                <button class="adm-tab-btn" onclick="switchTab('security', this)">امنیت پنل</button>
            </div>

            <!-- تب ۱: بلوبانک و OTP -->
            <div id="pane-bank" class="adm-pane active">
                <div class="section-title">
                    <span>اتصال و ورود اول به بلوبانک</span>
                    <button type="button" onclick="toggleOtpManual()" style="background:none; border:none; color:var(--accent-cyber); font-size:11px; cursor:pointer; font-weight:700;">نمایش کادر OTP</button>
                </div>
                <div class="field-group">
                    <label class="field-label">نام کاربری بلوبانک</label>
                    <input type="text" id="username" value="{{ saved_user }}" placeholder="نام کاربری حساب بلو" style="direction:ltr;">
                </div>
                <div class="field-group">
                    <label class="field-label">رمز عبور بلوبانک</label>
                    <input type="password" id="password" value="{{ saved_pass }}" placeholder="رمز عبور حساب بلو" style="direction:ltr;">
                </div>
                <div class="btn-grid" style="margin-top:4px;">
                    <button class="btn-primary" onclick="sendLogin()">ذخیره و ورود به بلوبانک</button>
                    <button class="btn-secondary" onclick="sendAction('reset_session')">پاک‌سازی سشن</button>
                </div>

                <!-- کادر کد پیامکی OTP -->
                <div id="otpBox" class="otp-box">
                    <div style="font-size:12.5px; font-weight:800; color:var(--accent-cyber); margin-bottom:8px;">
                        کد تایید پیامکی بلوبانک (OTP) را وارد کنید:
                    </div>
                    <input type="text" id="otpCode" placeholder="مثلاً 12345" style="direction:ltr; text-align:center; font-size:16px; letter-spacing:4px; margin-bottom:10px;">
                    <button class="btn-primary" onclick="sendOtp()">ثبت کد پیامکی و ذخیره سشن</button>
                </div>

                <hr class="divider">

                <div class="section-title">تایپ دستی در مرورگر (در صورت نیاز)</div>
                <input type="text" id="manualText" placeholder="متن یا عدد برای تایپ در کادر فعال مرورگر..." style="direction:ltr; margin-bottom:8px;">
                <div class="btn-grid" style="margin-top:0;">
                    <button class="btn-secondary" onclick="sendType(false)">تایپ</button>
                    <button class="btn-secondary" onclick="sendType(true)">تایپ + Enter</button>
                </div>

                <hr class="divider">

                <div class="section-title">گزارش لحظه‌ای هسته</div>
                <div id="logBox" class="log-box">در حال دریافت گزارش...</div>
            </div>

            <!-- تب ۲: تنظیمات درگاه -->
            <div id="pane-settings" class="adm-pane">
                <div class="section-title">اطلاعات کارت مقصد و اتصال API</div>
                <div class="field-group">
                    <label class="field-label">نام فروشگاه (نمایش در هدر صفحه پرداخت)</label>
                    <input type="text" id="cfgStoreName" value="{{ store_name }}">
                </div>
                <div class="field-group">
                    <label class="field-label">شماره کارت ۱۶ رقمی مقصد (بلوبانک)</label>
                    <input type="text" id="cfgCard" value="{{ dest_card }}" class="font-mono" style="direction:ltr;">
                </div>
                <div class="field-group">
                    <label class="field-label">نام و نام خانوادگی صاحب کارت</label>
                    <input type="text" id="cfgOwner" value="{{ dest_owner }}">
                </div>
                <div class="field-group">
                    <label class="field-label">آدرس عمومی درگاه (PUBLIC_BASE_URL)</label>
                    <input type="text" id="cfgPublicUrl" value="{{ public_base_url }}" class="font-mono" style="direction:ltr;">
                </div>
                <div class="field-group">
                    <label class="field-label">کلید امنیتی API_SECRET_KEY (برای ربات یا سایت)</label>
                    <input type="text" id="cfgApiKey" value="{{ api_secret_key }}" class="font-mono" style="direction:ltr;">
                </div>
                <button class="btn-primary" onclick="saveSettings()">ذخیره تنظیمات درگاه</button>
            </div>

            <!-- تب ۳: امنیت و تغییر رمز -->
            <div id="pane-security" class="adm-pane">
                <div class="section-title">تغییر رمز عبور پنل مدیریت</div>
                <div class="field-group">
                    <label class="field-label">رمز عبور فعلی</label>
                    <input type="password" id="curPass" style="direction:ltr;">
                </div>
                <div class="field-group">
                    <label class="field-label">رمز عبور جدید (حداقل ۸ کاراکتر)</label>
                    <input type="password" id="newPass" style="direction:ltr;">
                </div>
                <div class="field-group">
                    <label class="field-label">تکرار رمز عبور جدید</label>
                    <input type="password" id="newPass2" style="direction:ltr;">
                </div>
                <button class="btn-primary" onclick="changeAdminPassword()">تغییر رمز عبور</button>
            </div>

            <div id="msg" class="alert-box"></div>
        </div>
    </div>

    {% if recent_invoices %}
    <div class="glass-card" style="margin-top:20px;">
        <div class="section-title">آخرین فاکتورهای صادر شده</div>
        <div class="table-wrap">
            <table class="tx-table">
                <thead>
                    <tr>
                        <th>سفارش</th>
                        <th>کاربر</th>
                        <th>مبلغ یکتا (تومان)</th>
                        <th>وضعیت</th>
                        <th>وب‌هوک</th>
                        <th>لینک پرداخت</th>
                    </tr>
                </thead>
                <tbody>
                    {% for r in recent_invoices %}
                    <tr>
                        <td class="font-mono" dir="ltr">{{ r.order_id or '-' }}</td>
                        <td class="font-mono" dir="ltr">{{ r.user_ref or '-' }}</td>
                        <td class="font-mono">{{ "{:,}".format(r.unique_amount) }}</td>
                        <td>
                            {% if r.status == 'paid' %}<span class="st-paid">پرداخت شده</span>
                            {% elif r.status == 'expired' %}<span class="st-exp">منقضی</span>
                            {% else %}<span class="st-pend">در انتظار</span>{% endif %}
                        </td>
                        <td>{% if r.webhook_sent %}ارسال شد{% elif r.callback_url %}در صف{% else %}-{% endif %}</td>
                        <td><a href="/pay/{{ r.token }}" target="_blank" style="color:var(--accent-ice); text-decoration:none; font-weight:700;">مشاهده</a></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
    {% endif %}
</main>

<script>
let autoTimer = null;

function switchTab(name, btn) {
    document.querySelectorAll('.adm-pane').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.adm-tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('pane-' + name).classList.add('active');
    btn.classList.add('active');
}

function setMsg(txt, type='info') {
    const m = document.getElementById('msg');
    m.className = 'alert-box alert-visible alert-' + type;
    m.innerText = txt;
}

function toggleOtpManual() {
    const box = document.getElementById('otpBox');
    box.classList.toggle('show');
    if (box.classList.contains('show')) document.getElementById('otpCode').focus();
}

function updateState(data) {
    if (data.logs) {
        const b = document.getElementById('logBox');
        b.innerHTML = data.logs.map(l => `<div>${l.replace(/</g, '&lt;')}</div>`).join('');
        b.scrollTop = b.scrollHeight;
    }
    if (data.waiting_for_otp !== undefined) {
        const box = document.getElementById('otpBox');
        if (data.waiting_for_otp) {
            box.classList.add('show');
        }
    }
    const pill = document.getElementById('bankStatusPill');
    if (data.bank_status === 'connected') {
        pill.className = 'status-pill status-pill-ok';
        pill.innerText = 'متصل به بلوبانک';
    } else if (data.bank_status === 'waiting_otp' || data.waiting_for_otp) {
        pill.className = 'status-pill status-pill-otp';
        pill.innerText = 'منتظر کد پیامکی (OTP)';
    } else if (data.bank_status === 'needs_credentials') {
        pill.className = 'status-pill status-pill-warn';
        pill.innerText = 'نیاز به ورود به بلوبانک';
    } else {
        pill.className = 'status-pill status-pill-warn';
        pill.innerText = 'در حال بررسی...';
    }
}

async function apiPost(url, payload={}) {
    const r = await fetch(url, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(payload)
    });
    if (r.status === 401) { window.location.href = '/admin/login'; return null; }
    return await r.json();
}

async function refreshFrame() {
    try {
        const d = await apiPost('/api/admin/frame');
        if (!d) return;
        updateState(d);
        document.getElementById('liveImg').src = '/debug.png?t=' + Date.now();
    } catch (e) {}
}

function toggleAuto() {
    const b = document.getElementById('autoBtn');
    if (autoTimer) {
        clearInterval(autoTimer);
        autoTimer = null;
        b.innerText = 'پخش زنده خودکار';
        b.style.borderColor = '';
    } else {
        refreshFrame();
        autoTimer = setInterval(refreshFrame, 2500);
        b.innerText = 'توقف پخش زنده';
        b.style.borderColor = '#ff6b6b';
    }
}

async function handleClick(e) {
    const img = document.getElementById('liveImg');
    const dot = document.getElementById('clickDot');
    const rect = img.getBoundingClientRect();
    const relX = e.clientX - rect.left;
    const relY = e.clientY - rect.top;

    dot.style.left = relX + 'px';
    dot.style.top = relY + 'px';
    dot.style.display = 'block';

    const x = Math.round((relX / rect.width) * 390);
    const y = Math.round((relY / rect.height) * 844);
    const d = await apiPost('/api/admin/click', {x, y});
    if (d) {
        setMsg(d.message, 'info');
        updateState(d);
        img.src = '/debug.png?t=' + Date.now();
    }
    setTimeout(() => { dot.style.display = 'none'; }, 600);
}

async function sendType(pe) {
    const text = document.getElementById('manualText').value;
    const d = await apiPost('/api/admin/type', {text, press_enter: pe});
    if (d) {
        setMsg(d.message, 'info');
        updateState(d);
        document.getElementById('liveImg').src = '/debug.png?t=' + Date.now();
    }
}

async function sendAction(a) {
    setMsg('در حال اجرا...', 'info');
    const d = await apiPost('/api/admin/action', {action: a});
    if (d) {
        setMsg(d.message, 'ok');
        updateState(d);
        document.getElementById('liveImg').src = '/debug.png?t=' + Date.now();
    }
}

async function sendLogin() {
    setMsg('در حال اتصال به بلوبانک...', 'info');
    const d = await apiPost('/api/admin/login', {
        username: document.getElementById('username').value,
        password: document.getElementById('password').value
    });
    if (d) {
        setMsg(d.message, d.status === 'logged_in' ? 'ok' : 'info');
        updateState(d);
        document.getElementById('liveImg').src = '/debug.png?t=' + Date.now();
        if (d.waiting_for_otp) document.getElementById('otpCode').focus();
    }
}

async function sendOtp() {
    setMsg('در حال ثبت کد تایید پیامکی...', 'info');
    const d = await apiPost('/api/admin/otp', { otp: document.getElementById('otpCode').value });
    if (d) {
        setMsg(d.message, d.status === 'success' ? 'ok' : 'info');
        updateState(d);
        document.getElementById('liveImg').src = '/debug.png?t=' + Date.now();
        if (d.status === 'success') {
            document.getElementById('otpCode').value = '';
            document.getElementById('otpBox').classList.remove('show');
        }
    }
}

async function saveSettings() {
    const d = await apiPost('/api/admin/settings', {
        store_name: document.getElementById('cfgStoreName').value,
        dest_card_number: document.getElementById('cfgCard').value,
        dest_card_owner: document.getElementById('cfgOwner').value,
        public_base_url: document.getElementById('cfgPublicUrl').value,
        api_secret_key: document.getElementById('cfgApiKey').value
    });
    if (d) setMsg(d.message, d.status === 'success' ? 'ok' : 'err');
}

async function changeAdminPassword() {
    const d = await apiPost('/api/admin/change-password', {
        current_password: document.getElementById('curPass').value,
        new_password: document.getElementById('newPass').value,
        confirm_password: document.getElementById('newPass2').value
    });
    if (d) {
        setMsg(d.message, d.status === 'success' ? 'ok' : 'err');
        if (d.status === 'success') {
            document.getElementById('curPass').value = '';
            document.getElementById('newPass').value = '';
            document.getElementById('newPass2').value = '';
        }
    }
}

refreshFrame();
</script>
</body>
</html>
"""


# ==================== احراز هویت API ====================
def check_api_key():
    expected = get_api_secret()
    if not expected:
        return False
    data = request.get_json(silent=True) or {}
    key = request.headers.get("X-API-Key") or data.get("api_key") or request.args.get("api_key") or ""
    return hmac.compare_digest(str(key), str(expected))


# ==================== مسیرهای REST API (v1) ====================
@app.route("/api/v1/create", methods=["POST"])
def api_v1_create():
    if not check_api_key():
        return jsonify({"ok": False, "message": "Invalid API Key"}), 401

    data = request.get_json(silent=True) or {}
    try:
        base_amount = int(data.get("amount", 0))
    except (TypeError, ValueError):
        base_amount = 0

    if base_amount < 1000:
        return jsonify({"ok": False, "message": "حداقل مبلغ ۱,۰۰۰ تومان است."}), 400

    clean_base = (base_amount // 1000) * 1000
    now_t = datetime.now(TEHRAN_TZ)
    cutoff = (now_t - timedelta(seconds=MAX_TX_AGE_SECONDS)).isoformat()

    conn = get_db()
    active_amts = {
        r["unique_amount"]
        for r in conn.execute("SELECT unique_amount FROM invoices WHERE status='pending' AND created_at >= ?", (cutoff,)).fetchall()
    }
    unique_amount = clean_base + random.randint(101, 999)
    for _ in range(80):
        cand = clean_base + random.randint(101, 999)
        if cand not in active_amts:
            unique_amount = cand
            break

    token = "cp_" + uuid.uuid4().hex[:14]
    order_id = str(data.get("order_id", "")).strip()
    user_ref = str(data.get("user_ref", "")).strip()
    description = str(data.get("description", "")).strip()
    callback_url = str(data.get("callback_url", "")).strip()
    return_url = str(data.get("return_url", "")).strip()

    conn.execute("""
        INSERT INTO invoices (token, order_id, user_ref, description, base_amount, unique_amount, callback_url, return_url, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
    """, (token, order_id, user_ref, description, clean_base, unique_amount, callback_url, return_url, now_t.isoformat()))
    conn.commit()
    conn.close()

    pay_url = f"{get_public_base_url()}/pay/{token}"
    engine.add_log(f"فاکتور جدید: {token} | سفارش: {order_id} | {unique_amount:,} تومان")
    return jsonify({
        "ok": True,
        "status": "pending",
        "token": token,
        "pay_url": pay_url,
        "order_id": order_id,
        "user_ref": user_ref,
        "base_amount": clean_base,
        "unique_amount": unique_amount,
        "unique_amount_rials": unique_amount * 10,
        "dest_card": get_dest_card(),
        "dest_owner": get_dest_owner(),
        "expires_in_seconds": MAX_TX_AGE_SECONDS
    })


@app.route("/api/v1/status/<token>", methods=["GET", "POST"])
def api_v1_status(token):
    if not check_api_key():
        return jsonify({"ok": False, "message": "Invalid API Key"}), 401
    conn = get_db()
    inv = conn.execute("SELECT * FROM invoices WHERE token=?", (token,)).fetchone()
    conn.close()
    if not inv:
        return jsonify({"ok": False, "status": "not_found"}), 404
    return jsonify({
        "ok": True,
        "status": inv["status"],
        "token": inv["token"],
        "order_id": inv["order_id"],
        "user_ref": inv["user_ref"],
        "base_amount": inv["base_amount"],
        "paid_amount": inv["unique_amount"],
        "bank_tx_id": inv["bank_tx_id"],
        "paid_at": inv["paid_at"]
    })


@app.route("/api/v1/verify/<token>", methods=["POST"])
def api_v1_verify(token):
    if not check_api_key():
        return jsonify({"ok": False, "message": "Invalid API Key"}), 401
    try:
        return jsonify(engine.run_sync(engine.verify_by_token(token)))
    except Exception as e:
        return jsonify({"ok": False, "status": "error", "message": f"خطا در بررسی تراکنش: {e}"}), 500


# ==================== مسیرهای عمومی صفحه پرداخت ====================
@app.route("/")
def root_status():
    return jsonify({"service": "CoreinetPay Gateway", "status": "online"})


@app.route("/pay/<token>")
def pay_page(token):
    conn = get_db()
    inv = conn.execute("SELECT * FROM invoices WHERE token=?", (token,)).fetchone()
    if not inv:
        conn.close()
        return "فاکتور پرداخت یافت نشد.", 404

    now_t = datetime.now(TEHRAN_TZ)
    req_dt = datetime.fromisoformat(inv["created_at"])
    if req_dt.tzinfo is None:
        req_dt = req_dt.replace(tzinfo=TEHRAN_TZ)
    rem = max(0, int(MAX_TX_AGE_SECONDS - (now_t - req_dt).total_seconds()))

    if inv["status"] == "pending" and rem <= 0:
        conn.execute("UPDATE invoices SET status='expired' WHERE id=?", (inv["id"],))
        conn.commit()
        inv = conn.execute("SELECT * FROM invoices WHERE token=?", (token,)).fetchone()
    conn.close()

    card = get_dest_card()
    return render_template_string(
        PAY_PAGE_HTML,
        inv=inv,
        remaining_seconds=rem,
        dest_card=card,
        dest_card_spaced=format_card_spaced(card),
        dest_owner=get_dest_owner(),
        store_name=get_store_name()
    )


@app.route("/api/public/status/<token>")
def api_public_status(token):
    conn = get_db()
    inv = conn.execute("SELECT status FROM invoices WHERE token=?", (token,)).fetchone()
    conn.close()
    return jsonify({"status": inv["status"] if inv else "not_found"})


@app.route("/api/public/verify/<token>", methods=["POST"])
def api_public_verify(token):
    try:
        return jsonify(engine.run_sync(engine.verify_by_token(token)))
    except Exception:
        return jsonify({"ok": False, "status": "error", "message": "خطا در استعلام موقت؛ چند لحظه بعد دوباره تلاش کنید."}), 500


# ==================== مسیرهای احراز هویت و کنسول مدیریت ====================
@app.route("/admin/setup", methods=["GET", "POST"])
def admin_setup():
    if has_admin_password():
        return redirect("/admin/login")

    error = ""
    if request.method == "POST":
        pwd = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(pwd) < 8:
            error = "رمز عبور باید حداقل ۸ کاراکتر باشد."
        elif pwd != confirm:
            error = "رمز عبور و تکرار آن یکسان نیستند."
        else:
            set_cfg("admin_password_hash", hash_password(pwd))
            session.permanent = True
            session["admin_auth"] = True
            return redirect("/admin")

    return render_template_string(
        AUTH_HTML,
        mode="setup",
        title="راه‌اندازی اولیه پنل مدیریت",
        subtitle="برای اولین ورود، یک رمز عبور قوی برای محافظت از پنل بانکی CoreinetPay تعیین کنید.",
        error=error
    )


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if not has_admin_password():
        return redirect("/admin/setup")
    if session.get("admin_auth"):
        return redirect("/admin")

    ip = get_client_ip()
    error = ""

    if request.method == "POST":
        locked, wait_sec = is_login_locked(ip)
        if locked:
            error = f"تعداد تلاش‌های ناموفق زیاد بود. لطفاً {wait_sec} ثانیه دیگر تلاش کنید."
        else:
            pwd = request.form.get("password", "")
            stored = get_cfg("admin_password_hash", None, "")
            if verify_password(pwd, stored):
                clear_login_failures(ip)
                session.permanent = True
                session["admin_auth"] = True
                return redirect("/admin")
            record_login_failure(ip)
            error = "رمز عبور اشتباه است."

    return render_template_string(
        AUTH_HTML,
        mode="login",
        title="ورود به کنسول مدیریت",
        subtitle="دسترسی به نمایشگر بلوبانک و تنظیمات درگاه نیازمند احراز هویت است.",
        error=error
    )


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect("/admin/login")


@app.route("/admin")
@admin_required
def admin_page():
    conn = get_db()
    recent = conn.execute("SELECT * FROM invoices ORDER BY id DESC LIMIT 20").fetchall()
    conn.close()
    return render_template_string(
        ADMIN_HTML,
        saved_user=engine.creds.get("username", ""),
        saved_pass=engine.creds.get("password", ""),
        store_name=get_store_name(),
        dest_card=get_dest_card(),
        dest_owner=get_dest_owner(),
        public_base_url=get_public_base_url(),
        api_secret_key=get_api_secret(),
        recent_invoices=recent
    )


@app.route("/debug.png")
@admin_required
def debug_img():
    if os.path.exists(DEBUG_IMG):
        resp = make_response(send_file(DEBUG_IMG, mimetype="image/png"))
        resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return resp
    return "No image yet", 404


@app.route("/api/admin/frame", methods=["POST"])
@admin_required
def api_adm_frame():
    try:
        return jsonify(engine.run_sync(engine.capture_frame()))
    except Exception as e:
        return jsonify({"status": "error", "message": str(e), "logs": engine.logs}), 500


@app.route("/api/admin/click", methods=["POST"])
@admin_required
def api_adm_click():
    d = request.get_json(silent=True) or {}
    return jsonify(engine.run_sync(engine.remote_click(int(d.get("x", 0)), int(d.get("y", 0)))))


@app.route("/api/admin/type", methods=["POST"])
@admin_required
def api_adm_type():
    d = request.get_json(silent=True) or {}
    return jsonify(engine.run_sync(engine.remote_type(d.get("text", ""), bool(d.get("press_enter", False)))))


@app.route("/api/admin/action", methods=["POST"])
@admin_required
def api_adm_action():
    d = request.get_json(silent=True) or {}
    return jsonify(engine.run_sync(engine.remote_action(d.get("action", ""))))


@app.route("/api/admin/login", methods=["POST"])
@admin_required
def api_adm_login():
    d = request.get_json(silent=True) or {}
    return jsonify(engine.run_sync(engine.login_smart(d.get("username"), d.get("password"))))


@app.route("/api/admin/otp", methods=["POST"])
@admin_required
def api_adm_otp():
    d = request.get_json(silent=True) or {}
    return jsonify(engine.run_sync(engine.submit_otp(d.get("otp", ""))))


@app.route("/api/admin/settings", methods=["POST"])
@admin_required
def api_adm_settings():
    d = request.get_json(silent=True) or {}
    card = re.sub(r"\D", "", str(d.get("dest_card_number", "")))
    owner = str(d.get("dest_card_owner", "")).strip()
    store = str(d.get("store_name", "")).strip()
    pub_url = str(d.get("public_base_url", "")).strip().rstrip("/")
    api_key = str(d.get("api_secret_key", "")).strip()

    if len(card) != 16:
        return jsonify({"status": "error", "message": "شماره کارت مقصد باید دقیقاً ۱۶ رقم باشد."})
    if not owner or not store:
        return jsonify({"status": "error", "message": "نام فروشگاه و نام صاحب کارت نمی‌تواند خالی باشد."})
    if not pub_url.startswith(("http://", "https://")):
        return jsonify({"status": "error", "message": "آدرس عمومی باید با http:// یا https:// شروع شود."})
    if len(api_key) < 12:
        return jsonify({"status": "error", "message": "کلید امنیتی API باید حداقل ۱۲ کاراکتر باشد."})

    set_cfg("dest_card_number", card)
    set_cfg("dest_card_owner", owner)
    set_cfg("store_name", store)
    set_cfg("public_base_url", pub_url)
    set_cfg("api_secret_key", api_key)
    engine.add_log("تنظیمات درگاه از طریق پنل مدیریت بروزرسانی شد.")
    return jsonify({"status": "success", "message": "تنظیمات درگاه با موفقیت ذخیره و اعمال شد."})


@app.route("/api/admin/change-password", methods=["POST"])
@admin_required
def api_adm_change_password():
    d = request.get_json(silent=True) or {}
    cur_p = str(d.get("current_password", ""))
    new_p = str(d.get("new_password", ""))
    new_p2 = str(d.get("confirm_password", ""))

    stored = get_cfg("admin_password_hash", None, "")
    if not verify_password(cur_p, stored):
        return jsonify({"status": "error", "message": "رمز عبور فعلی اشتباه است."})
    if len(new_p) < 8:
        return jsonify({"status": "error", "message": "رمز عبور جدید باید حداقل ۸ کاراکتر باشد."})
    if new_p != new_p2:
        return jsonify({"status": "error", "message": "رمز عبور جدید و تکرار آن مطابقت ندارند."})

    set_cfg("admin_password_hash", hash_password(new_p))
    return jsonify({"status": "success", "message": "رمز عبور پنل مدیریت با موفقیت تغییر یافت."})


if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    app.run(host=host, port=port, threaded=True)
