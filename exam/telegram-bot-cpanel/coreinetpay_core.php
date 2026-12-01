<?php
date_default_timezone_set('Asia/Tehran');

$config_file = __DIR__ . '/config.php';
if (!file_exists($config_file)) {
    http_response_code(500);
    exit('Configuration error: Please copy config.example.php to config.php and fill in your credentials.');
}
require_once $config_file;

$apiUrl = "https://api.telegram.org/bot" . $token;

// ==========================================
// ۱. اتصال به دیتابیس و اطمینان از وجود جداول
// ==========================================
try {
    $pdo = new PDO("mysql:host=$db_host;dbname=$db_name;charset=utf8mb4", $db_user, $db_pass);
    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);

    $pdo->exec("CREATE TABLE IF NOT EXISTS coreinet_users (
        chat_id BIGINT PRIMARY KEY,
        step VARCHAR(50) DEFAULT 'none',
        temp_type VARCHAR(50) NULL,
        temp_vol INT NULL,
        temp_price INT NULL,
        temp_name VARCHAR(100) NULL,
        join_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;");

    $pdo->exec("CREATE TABLE IF NOT EXISTS coreinet_services (
        id INT AUTO_INCREMENT PRIMARY KEY,
        chat_id BIGINT NOT NULL,
        username VARCHAR(100) NULL,
        server_type VARCHAR(50) NOT NULL,
        volume INT NOT NULL,
        price INT NOT NULL,
        server_name VARCHAR(100) NOT NULL,
        status VARCHAR(25) DEFAULT 'awaiting_payment',
        config_text TEXT NULL,
        pay_token VARCHAR(64) NULL,
        pay_url TEXT NULL,
        paid_amount INT NULL,
        bank_tx_id VARCHAR(100) NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        approved_at TIMESTAMP NULL,
        expires_at TIMESTAMP NULL,
        INDEX idx_pay_token (pay_token)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;");

    $pdo->exec("CREATE TABLE IF NOT EXISTS coreinet_settings (
        setting_key VARCHAR(64) PRIMARY KEY,
        setting_value TEXT NOT NULL
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;");

    $default_settings = [
        'price_Normal'   => '8000',
        'price_Tunnel'   => '9000',
        'price_CoreiNet' => '15000',
    ];
    $ins_set = $pdo->prepare("INSERT IGNORE INTO coreinet_settings (setting_key, setting_value) VALUES (?, ?)");
    foreach ($default_settings as $k => $v) {
        $ins_set->execute([$k, $v]);
    }
} catch (PDOException $e) {
    http_response_code(500);
    exit("Database Connection Error");
}

// ==========================================
// ۲. مدیریت تنظیمات داینامیک، تعرفه‌ها و توابع کمکی
// ==========================================
function getSetting($key, $default = null) {
    global $pdo;
    $stmt = $pdo->prepare("SELECT setting_value FROM coreinet_settings WHERE setting_key = ? LIMIT 1");
    $stmt->execute([$key]);
    $val = $stmt->fetchColumn();
    return ($val !== false) ? $val : $default;
}

function setSetting($key, $value) {
    global $pdo;
    $stmt = $pdo->prepare("INSERT INTO coreinet_settings (setting_key, setting_value)
        VALUES (?, ?) ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)");
    $stmt->execute([$key, (string)$value]);
}

function getAllServerPrices($force_refresh = false) {
    global $pdo;
    static $cache = null;
    if ($cache !== null && !$force_refresh) {
        return $cache;
    }
    $prices = [
        'Normal'   => 8000,
        'Tunnel'   => 9000,
        'CoreiNet' => 15000,
    ];
    $stmt = $pdo->query("SELECT setting_key, setting_value FROM coreinet_settings WHERE setting_key LIKE 'price_%'");
    foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $row) {
        $type = substr($row['setting_key'], 6);
        if (isset($prices[$type]) && (int)$row['setting_value'] > 0) {
            $prices[$type] = (int)$row['setting_value'];
        }
    }
    $cache = $prices;
    return $cache;
}

function updateServerPrice($type, $new_price) {
    setSetting('price_' . $type, (int)$new_price);
    getAllServerPrices(true);
}

function getServerConfig($type) {
    $prices = getAllServerPrices();
    $labels = [
        'Normal'   => 'سرور معمولی',
        'Tunnel'   => 'سرور تانل',
        'CoreiNet' => 'سرور CoreiNet',
    ];
    if (!isset($labels[$type])) {
        return null;
    }
    return [
        'label'        => $labels[$type],
        'price_per_gb' => $prices[$type],
    ];
}

function parseNumericInput($str) {
    $persian = ['۰','۱','۲','۳','۴','۵','۶','۷','۸','۹'];
    $arabic  = ['٠','١','٢','٣','٤','٥','٦','٧','٨','٩'];
    $english = ['0','1','2','3','4','5','6','7','8','9'];
    $clean   = str_replace($persian, $english, (string)$str);
    $clean   = str_replace($arabic, $english, $clean);
    $clean   = preg_replace('/[^0-9]/', '', $clean);
    return ($clean === '') ? 0 : (int)$clean;
}

function h($str) {
    return htmlspecialchars((string)$str, ENT_QUOTES, 'UTF-8');
}

function sendTelegramRequest($method, $parameters) {
    global $apiUrl;
    $ch = curl_init();
    curl_setopt_array($ch, [
        CURLOPT_URL            => $apiUrl . '/' . $method,
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST           => true,
        CURLOPT_TIMEOUT        => 15,
        CURLOPT_POSTFIELDS     => json_encode($parameters),
        CURLOPT_HTTPHEADER     => ['Content-Type: application/json']
    ]);
    $response = curl_exec($ch);
    curl_close($ch);
    return json_decode($response, true);
}

function getReplyKeyboard($target_chat_id = null) {
    global $site_url, $admin_id;
    $first_row = [['text' => '🛒 خرید سرویس جدید', 'style' => 'success']];
    if (!empty($site_url)) {
        $first_row[] = ['text' => '📱 مینی‌اپ فروشگاه', 'web_app' => ['url' => $site_url], 'style' => 'primary'];
    }

    $rows = [
        $first_row,
        [
            ['text' => '👤 حساب کاربری'],
            ['text' => 'آموزش ها 📓'],
            ['text' => '📞 ارتباط با ما']
        ]
    ];

    if ($target_chat_id !== null && (string)$target_chat_id === (string)$admin_id) {
        $rows[] = [
            ['text' => '🛠 پنل مدیریت', 'style' => 'primary']
        ];
    }

    return [
        'keyboard'        => $rows,
        'resize_keyboard' => true
    ];
}

// ==========================================
// ۳. توابع ارتباط با سرور ایران (CoreinetPay API)
// ==========================================
function cpApiRequest($endpoint, $payload = [], $timeout = 30) {
    global $cp_base_url, $cp_api_key;
    $url = rtrim($cp_base_url, '/') . $endpoint;
    $payload['api_key'] = $cp_api_key;

    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST           => true,
        CURLOPT_TIMEOUT        => $timeout,
        CURLOPT_CONNECTTIMEOUT => 10,
        CURLOPT_SSL_VERIFYPEER => false,
        CURLOPT_HTTPHEADER     => [
            'Content-Type: application/json',
            'X-API-Key: ' . $cp_api_key
        ],
        CURLOPT_POSTFIELDS     => json_encode($payload, JSON_UNESCAPED_UNICODE)
    ]);

    $resp  = curl_exec($ch);
    $errno = curl_errno($ch);
    $err   = curl_error($ch);
    curl_close($ch);

    if ($errno !== 0) {
        return [
            'ok'      => false,
            'status'  => 'network_error',
            'message' => "خطا در اتصال به سرور درگاه ($errno): $err"
        ];
    }

    $decoded = json_decode($resp, true);
    if (!is_array($decoded)) {
        return [
            'ok'      => false,
            'status'  => 'invalid_response',
            'message' => 'پاسخ نامعتبر از سرور درگاه دریافت شد.'
        ];
    }
    return $decoded;
}

function cpCreatePayment($amount_toman, $order_id, $chat_id, $description) {
    global $cp_webhook_url, $bot_username;
    $clean_bot  = ltrim(trim((string)$bot_username), '@');
    $return_url = $clean_bot !== '' ? ('https://t.me/' . $clean_bot) : '';

    return cpApiRequest('/api/v1/create', [
        'amount'       => (int)$amount_toman,
        'order_id'     => (string)$order_id,
        'user_ref'     => (string)$chat_id,
        'description'  => $description,
        'callback_url' => $cp_webhook_url,
        'return_url'   => $return_url
    ], 15);
}

function cpVerifyPayment($pay_token) {
    return cpApiRequest('/api/v1/verify/' . urlencode($pay_token), [], 45);
}

// ==========================================
// ۴. تایید اتمی سفارش (ضد تکرار)
// ==========================================
function finalizePaidOrder($pdo, $pay_token, $paid_amount, $bank_tx_id) {
    global $admin_id;

    $stmt = $pdo->prepare("SELECT * FROM coreinet_services WHERE pay_token = ? LIMIT 1");
    $stmt->execute([$pay_token]);
    $order = $stmt->fetch(PDO::FETCH_ASSOC);

    if (!$order) {
        return ['processed' => false, 'reason' => 'not_found'];
    }

    if ($order['status'] === 'paid' || $order['status'] === 'active') {
        return ['processed' => false, 'reason' => 'already_paid', 'order' => $order];
    }

    $upd = $pdo->prepare("UPDATE coreinet_services
        SET status = 'paid', paid_amount = ?, bank_tx_id = ?
        WHERE id = ? AND status = 'awaiting_payment'");
    $upd->execute([(int)$paid_amount, (string)$bank_tx_id, $order['id']]);

    if ($upd->rowCount() === 0) {
        return ['processed' => false, 'reason' => 'already_paid', 'order' => $order];
    }

    $order_id    = $order['id'];
    $buyer_id    = $order['chat_id'];
    $username    = $order['username'] ?: 'ندارد';
    $srv_cfg     = getServerConfig($order['server_type']);
    $server_type = h($srv_cfg ? $srv_cfg['label'] : $order['server_type']);
    $volume      = (int)$order['volume'];
    $server_name = h($order['server_name']);
    $paid_fmt    = number_format((int)$paid_amount);
    $tx_safe     = h($bank_tx_id);

    $buyer_msg = "✅ <b>پرداخت شما به صورت خودکار تایید شد!</b>\n\n"
               . "🏷 کد پیگیری سفارش: <code>#$order_id</code>\n"
               . "⚙️ سرویس: <b>$server_type</b> ($volume گیگ)\n"
               . "📝 نام سرور: <code>$server_name</code>\n"
               . "💳 مبلغ واریزی: <b>$paid_fmt تومان</b>\n\n"
               . "سفارش شما برای پشتیبانی ارسال شد؛ به محض آماده‌سازی، اطلاعات اتصال همین‌جا ارسال می‌شود ⏳";

    sendTelegramRequest('sendMessage', [
        'chat_id'      => $buyer_id,
        'text'         => $buyer_msg,
        'parse_mode'   => 'HTML',
        'reply_markup' => getReplyKeyboard($buyer_id)
    ]);

    $admin_msg = "✅ <b>سفارش جدید (پرداخت بانکی تایید خودکار شد)</b>\n\n"
               . "🏷 کد سفارش: #$order_id\n"
               . "👤 خریدار: " . h($username) . "\n"
               . "🆔 آیدی خریدار: $buyer_id\n"
               . "⚙️ نوع سرویس: $server_type\n"
               . "📦 حجم: $volume گیگ\n"
               . "📝 نام انتخابی: <code>$server_name</code>\n"
               . "💵 مبلغ واریزی: <b>$paid_fmt تومان</b>\n"
               . "🧾 شناسه بانکی: <code>$tx_safe</code>\n\n"
               . "⚠️ جهت تحویل سرویس، روی همین پیام <b>Reply</b> کنید و کانفیگ را بفرستید.";

    $admin_kb = ['inline_keyboard' => [
        [['text' => '❌ لغو / رد کردن سفارش', 'callback_data' => 'reject_srv_' . $order_id, 'style' => 'danger']]
    ]];

    sendTelegramRequest('sendMessage', [
        'chat_id'      => $admin_id,
        'text'         => $admin_msg,
        'parse_mode'   => 'HTML',
        'reply_markup' => $admin_kb
    ]);

    return ['processed' => true, 'order' => $order];
}
