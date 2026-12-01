"""مثال ساده ساخت فاکتور و بررسی پرداخت با Python (بدون نیاز به کتابخانه خارجی)"""
import json
import urllib.request

GATEWAY_URL = "https://pay.yourdomain.ir"
API_KEY = "CHANGE_THIS_TO_A_STRONG_RANDOM_KEY"


def post_json(endpoint: str, payload: dict) -> dict:
    body = {**payload, "api_key": API_KEY}
    req = urllib.request.Request(
        f"{GATEWAY_URL}{endpoint}",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-API-Key": API_KEY,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


if __name__ == "__main__":
    # ۱. ساخت فاکتور
    invoice = post_json("/api/v1/create", {
        "amount": 100000,
        "order_id": "ORD-9001",
        "user_ref": "user_55",
        "description": "خرید اشتراک ماهانه",
        "callback_url": "https://yourdomain.com/webhook",
        "return_url": "https://yourdomain.com/dashboard",
    })
    print("Created:", invoice)

    # ۲. استعلام وضعیت
    if invoice.get("ok"):
        status = post_json(f"/api/v1/status/{invoice['token']}", {})
        print("Status:", status)
