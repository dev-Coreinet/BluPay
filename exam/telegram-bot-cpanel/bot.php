<?php
require_once __DIR__ . '/coreinetpay_core.php';

function isAdmin($chat_id) {
    global $admin_id;
    return (string)$chat_id === (string)$admin_id;
}

function isMember($chat_id) {
    global $channel_id;
    if (empty(trim((string)$channel_id))) {
        return true;
    }
    $res = sendTelegramRequest('getChatMember', ['chat_id' => $channel_id, 'user_id' => $chat_id]);
    return (isset($res['result']['status']) && in_array($res['result']['status'], ['member', 'administrator', 'creator']));
}

function sendForceJoin($chat_id) {
    global $channel_id;
    $clean_channel = ltrim((string)$channel_id, '@');
    $keyboard = ['inline_keyboard' => [
        [['text' => '📢 عضویت در کانال', 'url' => 'https://t.me/' . $clean_channel, 'style' => 'primary']],
        [['text' => '✅ بررسی عضویت', 'callback_data' => 'check_join', 'style' => 'success']]
    ]];
    sendTelegramRequest('sendMessage', [
        'chat_id'      => $chat_id,
        'text'         => "⚠️ کاربر گرامی،\nبرای استفاده از امکانات ربات، لطفا ابتدا در کانال رسمی ما عضو شوید و سپس روی دکمه بررسی کلیک کنید.",
        'reply_markup' => $keyboard
    ]);
}

// ==========================================
// منوهای شیشه‌ای کاربری
// ==========================================
function getMainInlineMenu($chat_id = null) {
    global $site_url;
    $row1 = [['text' => '🛒 خرید سرور', 'callback_data' => 'buy_new', 'style' => 'success']];
    if (!empty($site_url)) {
        $row1[] = ['text' => '📱 مینی‌اپ', 'web_app' => ['url' => $site_url], 'style' => 'primary'];
    }

    $kb = [
        $row1,
        [
            ['text' => '👤 حساب کاربری', 'callback_data' => 'account_info', 'style' => 'primary'],
            ['text' => 'آموزش ها 📓', 'callback_data' => 'tutorials_menu']
        ],
        [
            ['text' => '📞 ارتباط با ما', 'callback_data' => 'contact_menu']
        ]
    ];

    if ($chat_id !== null && isAdmin($chat_id)) {
        $kb[] = [['text' => '🛠 پنل مدیریت', 'callback_data' => 'adm_panel', 'style' => 'primary']];
    }

    return [
        'text'         => "سلام، خوش آمدید!\nلطفاً بخش مورد نظر خود را انتخاب کنید:",
        'reply_markup' => ['inline_keyboard' => $kb]
    ];
}

function getServerTypesMenu() {
    $p_core   = number_format(getServerConfig('CoreiNet')['price_per_gb']);
    $p_tunnel = number_format(getServerConfig('Tunnel')['price_per_gb']);
    $p_normal = number_format(getServerConfig('Normal')['price_per_gb']);

    $text = "🛒 <b>انتخاب نوع سرویس</b>\n\n"
          . "⚡️ سرور CoreiNet: هر گیگ <b>$p_core</b> تومان\n"
          . "🚇 سرور تانل: هر گیگ <b>$p_tunnel</b> تومان\n"
          . "🌍 سرور معمولی: هر گیگ <b>$p_normal</b> تومان\n\n"
          . "لطفاً نوع سرور مورد نیاز خود را انتخاب کنید:";

    return [
        'text'         => $text,
        'reply_markup' => ['inline_keyboard' => [
            [['text' => "⚡️ سرور CoreiNet (هر گیگ {$p_core}T)", 'callback_data' => 'type_CoreiNet', 'style' => 'primary']],
            [['text' => "🚇 سرور تانل (هر گیگ {$p_tunnel}T)", 'callback_data' => 'type_Tunnel']],
            [['text' => "🌍 سرور معمولی (هر گیگ {$p_normal}T)", 'callback_data' => 'type_Normal']],
            [['text' => '🔙 بازگشت', 'callback_data' => 'main_menu', 'style' => 'danger']]
        ]]
    ];
}

function getVolumeMenu($type) {
    $cfg = getServerConfig($type);
    if (!$cfg) {
        return getServerTypesMenu();
    }

    $rows = [];
    for ($i = 10; $i <= 100; $i += 10) {
        $price     = $i * $cfg['price_per_gb'];
        $price_fmt = number_format($price);
        $rows[] = [[
            'text'          => "$i گیگابایت - {$price_fmt}T",
            'callback_data' => "vol_{$type}_{$i}",
            'style'         => 'primary'
        ]];
    }
    $rows[] = [['text' => '🔙 بازگشت', 'callback_data' => 'buy_new', 'style' => 'danger']];

    return [
        'text'         => "⚙️ نوع سرویس: <b>" . h($cfg['label']) . "</b>\n"
                        . "💵 تعرفه: هر گیگابایت <b>" . number_format($cfg['price_per_gb']) . "</b> تومان\n\n"
                        . "لطفاً حجم مورد نیاز خود را انتخاب کنید:",
        'reply_markup' => ['inline_keyboard' => $rows]
    ];
}

function getTutorialsMenu() {
    return [
        'text'         => "📚 <b>بخش آموزش‌ها</b>\n\nلطفا پلتفرم یا پروتکل مورد نظر خود را برای مشاهده آموزش استفاده، انتخاب کنید:",
        'reply_markup' => ['inline_keyboard' => [
            [
                ['text' => 'ساب 👾', 'callback_data' => 'tut_sub', 'style' => 'primary'],
                ['text' => 'وایر گارد 💣', 'callback_data' => 'tut_wg', 'style' => 'primary']
            ],
            [
                ['text' => 'V2ray 🧩', 'callback_data' => 'tut_v2ray', 'style' => 'primary']
            ],
            [
                ['text' => '🔙 بازگشت', 'callback_data' => 'main_menu', 'style' => 'danger']
            ]
        ]]
    ];
}

function getContactMenu() {
    global $channel_id, $support_id;
    $rows = [];
    if (!empty($channel_id)) {
        $rows[] = [['text' => '📢 کانال اطلاع‌رسانی', 'url' => "https://t.me/" . ltrim($channel_id, '@'), 'style' => 'primary']];
    }
    if (!empty($support_id)) {
        $rows[] = [['text' => '👨‍💻 ارتباط با پشتیبانی', 'url' => "https://t.me/" . ltrim($support_id, '@'), 'style' => 'success']];
    }
    $rows[] = [['text' => '🔙 بازگشت', 'callback_data' => 'main_menu', 'style' => 'danger']];

    return [
        'text'         => "📞 <b>راه‌های ارتباطی</b>\n\nدر صورت بروز هرگونه مشکل یا داشتن سوال، از طریق راه‌های زیر با پشتیبانی در ارتباط باشید.",
        'reply_markup' => ['inline_keyboard' => $rows]
    ];
}

function getAccountMenu($pdo, $chat_id) {
    $stmt = $pdo->prepare("SELECT COUNT(id) as total_buys, SUM(COALESCE(paid_amount, price)) as total_spent
        FROM coreinet_services WHERE chat_id = ? AND status IN ('paid', 'active', 'expired')");
    $stmt->execute([$chat_id]);
    $stats = $stmt->fetch(PDO::FETCH_ASSOC);

    $total_buys  = (int)($stats['total_buys'] ?? 0);
    $total_spent = number_format((int)($stats['total_spent'] ?? 0));

    $msg = "👤 <b>اطلاعات حساب کاربری شما</b>\n\n"
         . "🔹 شناسه کاربری: <code>$chat_id</code>\n"
         . "🛍 تعداد خریدهای موفق: <b>$total_buys</b> سرویس\n"
         . "💳 مجموع پرداختی: <b>$total_spent</b> تومان\n";

    return [
        'text'         => $msg,
        'reply_markup' => ['inline_keyboard' => [
            [['text' => '⚙️ مدیریت سرویس‌ها', 'callback_data' => 'manage_services', 'style' => 'primary']],
            [['text' => '🔙 بازگشت', 'callback_data' => 'main_menu', 'style' => 'danger']]
        ]]
    ];
}

// ==========================================
// منوهای پنل مدیریت اختصاصی
// ==========================================
function getAdminPanelMenu() {
    $p_core   = number_format(getServerConfig('CoreiNet')['price_per_gb']);
    $p_tunnel = number_format(getServerConfig('Tunnel')['price_per_gb']);
    $p_normal = number_format(getServerConfig('Normal')['price_per_gb']);

    $text = "🛠 <b>پنل مدیریت اختصاصی</b>\n\n"
          . "💵 <b>تعرفه فعلی هر گیگابایت:</b>\n"
          . "• CoreiNet: <b>{$p_core}</b> تومان\n"
          . "• تانل: <b>{$p_tunnel}</b> تومان\n"
          . "• معمولی: <b>{$p_normal}</b> تومان\n\n"
          . "بخش مورد نظر خود را انتخاب کنید:";

    return [
        'text'         => $text,
        'reply_markup' => ['inline_keyboard' => [
            [['text' => '📊 آمار کامل ربات', 'callback_data' => 'adm_stats', 'style' => 'primary']],
            [['text' => '💵 تغییر قیمت سرورها', 'callback_data' => 'adm_prices', 'style' => 'success']],
            [['text' => '📣 ارسال پیام همگانی', 'callback_data' => 'adm_broadcast', 'style' => 'primary']],
            [['text' => '🔙 بازگشت به منوی اصلی', 'callback_data' => 'main_menu', 'style' => 'danger']]
        ]]
    ];
}

function getAdminPricesMenu() {
    $p_core   = number_format(getServerConfig('CoreiNet')['price_per_gb']);
    $p_tunnel = number_format(getServerConfig('Tunnel')['price_per_gb']);
    $p_normal = number_format(getServerConfig('Normal')['price_per_gb']);

    $text = "💵 <b>مدیریت قیمت سرورها (به ازای هر گیگابایت)</b>\n\n"
          . "⚡️ سرور CoreiNet: <b>$p_core</b> تومان\n"
          . "🚇 سرور تانل: <b>$p_tunnel</b> تومان\n"
          . "🌍 سرور معمولی: <b>$p_normal</b> تومان\n\n"
          . "برای تغییر قیمت، روی سرور مورد نظر کلیک کنید:";

    return [
        'text'         => $text,
        'reply_markup' => ['inline_keyboard' => [
            [['text' => "⚡️ تغییر قیمت CoreiNet ({$p_core}T)", 'callback_data' => 'adm_edit_price_CoreiNet', 'style' => 'primary']],
            [['text' => "🚇 تغییر قیمت تانل ({$p_tunnel}T)", 'callback_data' => 'adm_edit_price_Tunnel', 'style' => 'primary']],
            [['text' => "🌍 تغییر قیمت معمولی ({$p_normal}T)", 'callback_data' => 'adm_edit_price_Normal', 'style' => 'primary']],
            [['text' => '🔙 بازگشت به پنل مدیریت', 'callback_data' => 'adm_panel', 'style' => 'danger']]
        ]]
    ];
}

function getAdminStatsView($pdo) {
    $users_total = (int)$pdo->query("SELECT COUNT(*) FROM coreinet_users")->fetchColumn();
    $users_today = (int)$pdo->query("SELECT COUNT(*) FROM coreinet_users WHERE DATE(join_date) = CURDATE()")->fetchColumn();
    $users_week  = (int)$pdo->query("SELECT COUNT(*) FROM coreinet_users WHERE join_date >= DATE_SUB(NOW(), INTERVAL 7 DAY)")->fetchColumn();

    $status_rows  = $pdo->query("SELECT status, COUNT(*) as cnt FROM coreinet_services GROUP BY status")->fetchAll(PDO::FETCH_KEY_PAIR);
    $srv_active   = (int)($status_rows['active'] ?? 0);
    $srv_paid     = (int)($status_rows['paid'] ?? 0) + (int)($status_rows['pending'] ?? 0);
    $srv_awaiting = (int)($status_rows['awaiting_payment'] ?? 0);
    $srv_closed   = (int)($status_rows['expired'] ?? 0) + (int)($status_rows['rejected'] ?? 0);

    $rev_total = (int)$pdo->query("SELECT COALESCE(SUM(COALESCE(paid_amount, price)), 0) FROM coreinet_services WHERE status IN ('paid', 'active', 'expired')")->fetchColumn();
    $rev_month = (int)$pdo->query("SELECT COALESCE(SUM(COALESCE(paid_amount, price)), 0) FROM coreinet_services WHERE status IN ('paid', 'active', 'expired') AND created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY)")->fetchColumn();
    $rev_today = (int)$pdo->query("SELECT COALESCE(SUM(COALESCE(paid_amount, price)), 0) FROM coreinet_services WHERE status IN ('paid', 'active', 'expired') AND DATE(created_at) = CURDATE()")->fetchColumn();
    $buy_total = (int)$pdo->query("SELECT COUNT(*) FROM coreinet_services WHERE status IN ('paid', 'active', 'expired')")->fetchColumn();

    $type_rows  = $pdo->query("SELECT server_type, COUNT(*) as cnt FROM coreinet_services WHERE status IN ('paid', 'active', 'expired') GROUP BY server_type")->fetchAll(PDO::FETCH_KEY_PAIR);
    $cnt_core   = (int)($type_rows['CoreiNet'] ?? 0);
    $cnt_tunnel = (int)($type_rows['Tunnel'] ?? 0);
    $cnt_normal = (int)($type_rows['Normal'] ?? 0);
    $now_time   = date('H:i:s');

    $text = "📊 <b>آمار کامل ربات</b>\n\n"
          . "👥 <b>کاربران:</b>\n"
          . "• کل کاربران: <b>" . number_format($users_total) . "</b> نفر\n"
          . "• عضویت امروز: <b>" . number_format($users_today) . "</b> نفر\n"
          . "• عضویت ۷ روز اخیر: <b>" . number_format($users_week) . "</b> نفر\n\n"
          . "📦 <b>وضعیت سفارش‌ها:</b>\n"
          . "• 🟢 سرویس‌های فعال: <b>$srv_active</b>\n"
          . "• ⏳ پرداخت‌شده (در انتظار تحویل): <b>$srv_paid</b>\n"
          . "• 💳 در انتظار پرداخت: <b>$srv_awaiting</b>\n"
          . "• 🔴 منقضی / لغوشده: <b>$srv_closed</b>\n\n"
          . "💰 <b>فروش و درآمد ($buy_total سفارش موفق):</b>\n"
          . "• درآمد امروز: <b>" . number_format($rev_today) . "</b> تومان\n"
          . "• درآمد ۳۰ روز اخیر: <b>" . number_format($rev_month) . "</b> تومان\n"
          . "• درآمد کل: <b>" . number_format($rev_total) . "</b> تومان\n\n"
          . "📈 <b>فروش به تفکیک سرور:</b>\n"
          . "• CoreiNet: <b>$cnt_core</b> | تانل: <b>$cnt_tunnel</b> | معمولی: <b>$cnt_normal</b>\n\n"
          . "🕒 آخرین بروزرسانی: <code>$now_time</code>";

    return [
        'text'         => $text,
        'reply_markup' => ['inline_keyboard' => [
            [['text' => '🔄 بروزرسانی آمار', 'callback_data' => 'adm_stats', 'style' => 'primary']],
            [['text' => '🔙 بازگشت به پنل مدیریت', 'callback_data' => 'adm_panel', 'style' => 'danger']]
        ]]
    ];
}

$update = json_decode(file_get_contents('php://input'), true);

// ==========================================
// پردازش پیام‌های ورودی
// ==========================================
if (isset($update['message'])) {
    $msg_obj = $update['message'];
    $chat_id = $msg_obj['chat']['id'];
    $text    = trim($msg_obj['text'] ?? '');

    $pdo->prepare("INSERT IGNORE INTO coreinet_users (chat_id) VALUES (?)")->execute([$chat_id]);
    $stmt = $pdo->prepare("SELECT * FROM coreinet_users WHERE chat_id = ?");
    $stmt->execute([$chat_id]);
    $user = $stmt->fetch(PDO::FETCH_ASSOC);

    // تحویل کانفیگ توسط ادمین از طریق Reply روی پیام سفارش
    if (isAdmin($chat_id) && isset($msg_obj['reply_to_message'])) {
        $replied      = $msg_obj['reply_to_message'];
        $replied_body = $replied['caption'] ?? ($replied['text'] ?? '');

        if (preg_match('/آیدی خریدار:\s*(\d+)/u', $replied_body, $matches) &&
            preg_match('/کد سفارش:\s*#(\d+)/u', $replied_body, $order_matches)) {

            $buyer_id = $matches[1];
            $order_id = (int)$order_matches[1];

            $stmt = $pdo->prepare("UPDATE coreinet_services
                SET status = 'active', config_text = ?, approved_at = NOW(), expires_at = DATE_ADD(NOW(), INTERVAL 30 DAY)
                WHERE id = ?");
            $stmt->execute([$text, $order_id]);

            $buyer_msg = "🎉 <b>سفارش #$order_id شما با موفقیت فعال شد!</b>\n\n"
                       . "🔑 <b>اطلاعات اتصال:</b>\n<code>" . h($text) . "</code>\n\n"
                       . "💡 جهت مشاهده و مدیریت سرویس خود می‌توانید به بخش <b>حساب کاربری</b> مراجعه کنید.";

            sendTelegramRequest('sendMessage', ['chat_id' => $buyer_id, 'text' => $buyer_msg, 'parse_mode' => 'HTML']);
            sendTelegramRequest('sendMessage', ['chat_id' => $admin_id, 'text' => "✅ سرویس #$order_id تایید و با موفقیت برای کاربر ارسال شد."]);
            exit;
        }
    }

    if (!isAdmin($chat_id) && !isMember($chat_id)) {
        sendForceJoin($chat_id);
        exit;
    }

    if ($text === 'انصراف' || $text === 'بازگشت') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        sendTelegramRequest('sendMessage', [
            'chat_id'      => $chat_id,
            'text'         => "عملیات لغو شد، به صفحه اصلی برگشتید.",
            'reply_markup' => getReplyKeyboard($chat_id)
        ]);
        exit;
    }

    if ($text === '/start') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getMainInlineMenu($chat_id);
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => "منوی اصلی برای شما فعال شد 👇", 'reply_markup' => getReplyKeyboard($chat_id)]);
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup']]);
        exit;
    }

    if (isAdmin($chat_id) && ($text === '🛠 پنل مدیریت' || $text === '/panel' || $text === '/admin')) {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $panel = getAdminPanelMenu();
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $panel['text'], 'reply_markup' => $panel['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($text === 'آموزش ها 📓') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getTutorialsMenu();
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($text === '📞 ارتباط با ما') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getContactMenu();
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($text === '👤 حساب کاربری') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getAccountMenu($pdo, $chat_id);
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($text === '🛒 خرید سرویس جدید') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getServerTypesMenu();
        sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    // دریافت قیمت جدید سرور از ادمین
    if (isAdmin($chat_id) && strpos($user['step'], 'adm_price_') === 0) {
        $target_type = substr($user['step'], strlen('adm_price_'));
        $cfg = getServerConfig($target_type);
        if (!$cfg) {
            $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
            exit;
        }

        $new_price = parseNumericInput($text);
        if ($new_price < 1000 || $new_price > 50000000) {
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $chat_id,
                'text'         => "⚠️ لطفاً یک عدد معتبر به تومان (حداقل 1,000 تومان) ارسال کنید. مثال: <code>9500</code>",
                'parse_mode'   => 'HTML',
                'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به تغییر قیمت', 'callback_data' => 'adm_prices', 'style' => 'danger']]]]
            ]);
            exit;
        }

        updateServerPrice($target_type, $new_price);
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $prices_menu = getAdminPricesMenu();
        sendTelegramRequest('sendMessage', [
            'chat_id'      => $chat_id,
            'text'         => "✅ قیمت هر گیگابایت <b>" . h($cfg['label']) . "</b> با موفقیت به <b>" . number_format($new_price) . " تومان</b> تغییر یافت.\n\n" . $prices_menu['text'],
            'parse_mode'   => 'HTML',
            'reply_markup' => $prices_menu['reply_markup']
        ]);
        exit;
    }

    // دریافت پیام همگانی از ادمین و ارسال پیش‌نمایش تایید
    if (isAdmin($chat_id) && $user['step'] === 'adm_awaiting_broadcast') {
        $bcast_msg_id = (int)$msg_obj['message_id'];
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);

        $stmt_cnt = $pdo->prepare("SELECT COUNT(*) FROM coreinet_users WHERE chat_id != ?");
        $stmt_cnt->execute([$admin_id]);
        $target_count = (int)$stmt_cnt->fetchColumn();

        if ($target_count === 0) {
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $chat_id,
                'text'         => "⚠️ هنوز کاربری (به جز ادمین) در ربات عضو نشده است.",
                'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به پنل مدیریت', 'callback_data' => 'adm_panel', 'style' => 'danger']]]]
            ]);
            exit;
        }

        $confirm_kb = ['inline_keyboard' => [
            [['text' => "✅ تایید و ارسال برای $target_count کاربر", 'callback_data' => 'adm_bcast_go_' . $bcast_msg_id, 'style' => 'success']],
            [['text' => '❌ لغو و بازگشت', 'callback_data' => 'adm_panel', 'style' => 'danger']]
        ]];

        sendTelegramRequest('sendMessage', [
            'chat_id'             => $chat_id,
            'reply_to_message_id' => $bcast_msg_id,
            'text'                => "📣 <b>تایید ارسال پیام همگانی</b>\n\nپیام بالا دقیقاً به همین شکل (بدون نام فرستنده) برای <b>" . number_format($target_count) . " کاربر</b> ارسال خواهد شد.\n\nآیا مطمئن هستید؟",
            'parse_mode'          => 'HTML',
            'reply_markup'        => $confirm_kb
        ]);
        exit;
    }

    // دریافت نام سرور و صدور فاکتور اختصاصی CoreinetPay
    if ($user['step'] === 'awaiting_name' && $text !== '') {
        if (!preg_match('/^[a-zA-Z0-9_\-\s]{2,32}$/', $text)) {
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $chat_id,
                'text'         => "⚠️ لطفاً نام سرور را فقط با حروف انگلیسی یا عدد (بین ۲ تا ۳۲ کاراکتر) وارد کنید:",
                'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به انتخاب حجم', 'callback_data' => 'type_' . $user['temp_type'], 'style' => 'danger']]]]
            ]);
            exit;
        }

        $srv_cfg  = getServerConfig($user['temp_type']);
        $price    = $srv_cfg ? ((int)$user['temp_vol'] * $srv_cfg['price_per_gb']) : (int)$user['temp_price'];
        $srv_lbl  = $srv_cfg ? $srv_cfg['label'] : $user['temp_type'];
        $username = isset($msg_obj['from']['username']) ? '@' . $msg_obj['from']['username'] : 'ندارد';

        $stmt = $pdo->prepare("INSERT INTO coreinet_services (chat_id, username, server_type, volume, price, server_name, status)
            VALUES (?, ?, ?, ?, ?, ?, 'awaiting_payment')");
        $stmt->execute([$chat_id, $username, $user['temp_type'], $user['temp_vol'], $price, $text]);
        $order_id = $pdo->lastInsertId();

        $pdo->prepare("UPDATE coreinet_users SET step = 'none', temp_name = ? WHERE chat_id = ?")->execute([$text, $chat_id]);

        $desc   = "{$srv_lbl} - {$user['temp_vol']} گیگ ({$text})";
        $cp_res = cpCreatePayment($price, $order_id, $chat_id, $desc);

        if (!empty($cp_res['ok']) && !empty($cp_res['pay_url'])) {
            $pay_token     = $cp_res['token'];
            $pay_url       = $cp_res['pay_url'];
            $unique_amount = (int)$cp_res['unique_amount'];

            $pdo->prepare("UPDATE coreinet_services SET pay_token = ?, pay_url = ?, paid_amount = ? WHERE id = ?")
                ->execute([$pay_token, $pay_url, $unique_amount, $order_id]);

            $exact_toman = number_format($unique_amount);
            $exact_rial  = number_format($unique_amount * 10);

            $msg = "🧾 <b>فاکتور اختصاصی شما صادر شد</b>\n\n"
                 . "🏷 کد سفارش: <code>#$order_id</code>\n"
                 . "⚙️ نوع سرویس: <b>" . h($srv_lbl) . "</b> (" . (int)$user['temp_vol'] . " گیگابایت)\n"
                 . "📝 نام سرور: <code>" . h($text) . "</code>\n"
                 . "💵 مبلغ دقیق قابل پرداخت: <b>$exact_toman تومان</b> ($exact_rial ریال)\n"
                 . "⏳ مهلت پرداخت: ۲ ساعت\n\n"
                 . "روی دکمه زیر کلیک کنید تا اطلاعات کارت و مبلغ دقیق نمایش داده شود. پس از واریز، پرداخت شما به صورت خودکار تایید می‌شود:";

            $pay_kb = ['inline_keyboard' => [
                [['text' => '💳 ورود به صفحه پرداخت اختصاصی', 'url' => $pay_url, 'style' => 'primary']],
                [['text' => '✅ واریز کردم (بررسی فوری)', 'callback_data' => 'cp_verify_' . $pay_token, 'style' => 'success']],
                [['text' => '🔙 بازگشت به منوی اصلی', 'callback_data' => 'main_menu', 'style' => 'danger']]
            ]];

            sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => "فاکتور سفارش #$order_id آماده پرداخت است 👇", 'reply_markup' => getReplyKeyboard($chat_id)]);
            sendTelegramRequest('sendMessage', ['chat_id' => $chat_id, 'text' => $msg, 'parse_mode' => 'HTML', 'reply_markup' => $pay_kb]);
        } else {
            $pdo->prepare("UPDATE coreinet_services SET status = 'failed' WHERE id = ?")->execute([$order_id]);
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $chat_id,
                'text'         => "❌ متاسفانه در اتصال به درگاه پرداخت مشکلی پیش آمد. لطفاً چند دقیقه دیگر دوباره تلاش کنید یا با پشتیبانی در ارتباط باشید.",
                'reply_markup' => getReplyKeyboard($chat_id)
            ]);
            sendTelegramRequest('sendMessage', [
                'chat_id' => $admin_id,
                'text'    => "⚠️ خطا در ساخت لینک CoreinetPay برای سفارش #$order_id:\n" . ($cp_res['message'] ?? 'Unknown Error')
            ]);
        }
        exit;
    }
}

// ==========================================
// پردازش دکمه‌های شیشه‌ای (Callback Query)
// ==========================================
elseif (isset($update['callback_query'])) {
    $callback_id = $update['callback_query']['id'];
    $chat_id     = $update['callback_query']['from']['id'];
    $data        = $update['callback_query']['data'];
    $message_id  = $update['callback_query']['message']['message_id'];

    if ($data !== 'check_join' && !isAdmin($chat_id) && !isMember($chat_id)) {
        sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id]);
        sendForceJoin($chat_id);
        exit;
    }

    if ($data === 'check_join') {
        if (isMember($chat_id)) {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "✅ عضویت تایید شد"]);
            sendTelegramRequest('deleteMessage', ['chat_id' => $chat_id, 'message_id' => $message_id]);
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $chat_id,
                'text'         => "✅ عضویت شما تایید شد. هم‌اکنون می‌توانید از امکانات ربات استفاده کنید.",
                'reply_markup' => getReplyKeyboard($chat_id)
            ]);
        } else {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "❌ شما هنوز در کانال عضو نشده‌اید.", 'show_alert' => true]);
        }
        exit;
    }

    if (strpos($data, 'cp_verify_') === 0) {
        $pay_token = substr($data, strlen('cp_verify_'));
        $stmt = $pdo->prepare("SELECT * FROM coreinet_services WHERE pay_token = ? AND chat_id = ? LIMIT 1");
        $stmt->execute([$pay_token, $chat_id]);
        $srv = $stmt->fetch(PDO::FETCH_ASSOC);

        if (!$srv) {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "❌ فاکتور پیدا نشد.", 'show_alert' => true]);
            exit;
        }
        if ($srv['status'] === 'paid' || $srv['status'] === 'active') {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "✅ پرداخت این سفارش قبلاً تایید شده است!", 'show_alert' => true]);
            exit;
        }

        $check = cpVerifyPayment($pay_token);
        $st    = $check['status'] ?? 'error';

        if ($st === 'paid') {
            finalizePaidOrder($pdo, $pay_token, (int)($check['paid_amount'] ?? $srv['paid_amount']), (string)($check['bank_tx_id'] ?? ''));
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "✅ پرداخت تایید شد!", 'show_alert' => true]);
            sendTelegramRequest('editMessageReplyMarkup', [
                'chat_id'      => $chat_id,
                'message_id'   => $message_id,
                'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به منوی اصلی', 'callback_data' => 'main_menu', 'style' => 'danger']]]]
            ]);
        } elseif ($st === 'expired') {
            $pdo->prepare("UPDATE coreinet_services SET status = 'expired' WHERE id = ?")->execute([$srv['id']]);
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "⏰ مهلت ۲ ساعته این فاکتور تمام شده است.", 'show_alert' => true]);
        } else {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => $check['message'] ?? "⏳ هنوز واریزی ثبت نشده است.", 'show_alert' => true]);
        }
        exit;
    }

    // اجرای ارسال همگانی با قفل ضدتکرار
    if (strpos($data, 'adm_bcast_go_') === 0 && isAdmin($chat_id)) {
        $bcast_msg_id = (int)substr($data, strlen('adm_bcast_go_'));
        if ((int)getSetting('last_bcast_msg_id', 0) === $bcast_msg_id) {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "این پیام همگانی قبلاً ارسال شده است.", 'show_alert' => true]);
            exit;
        }
        setSetting('last_bcast_msg_id', (string)$bcast_msg_id);
        sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "ارسال همگانی شروع شد..."]);

        $stmt_users = $pdo->prepare("SELECT chat_id FROM coreinet_users WHERE chat_id != ?");
        $stmt_users->execute([$admin_id]);
        $recipients = $stmt_users->fetchAll(PDO::FETCH_COLUMN);
        $total      = count($recipients);

        sendTelegramRequest('editMessageText', [
            'chat_id'      => $chat_id,
            'message_id'   => $message_id,
            'text'         => "⏳ <b>در حال ارسال پیام همگانی برای " . number_format($total) . " کاربر...</b>",
            'parse_mode'   => 'HTML',
            'reply_markup' => ['inline_keyboard' => []]
        ]);

        ignore_user_abort(true);
        @set_time_limit(0);
        if (function_exists('fastcgi_finish_request')) {
            fastcgi_finish_request();
        }

        $sent = 0; $failed = 0;
        foreach ($recipients as $uid) {
            $res = sendTelegramRequest('copyMessage', ['chat_id' => $uid, 'from_chat_id' => $admin_id, 'message_id' => $bcast_msg_id]);
            if (!empty($res['ok'])) $sent++; else $failed++;
            usleep(40000);
        }

        sendTelegramRequest('editMessageText', [
            'chat_id'      => $chat_id,
            'message_id'   => $message_id,
            'text'         => "✅ <b>ارسال پیام همگانی به پایان رسید!</b>\n\n👥 کل کاربران هدف: <b>" . number_format($total) . "</b>\n✔️ موفق: <b>" . number_format($sent) . "</b>\n❌ ناموفق: <b>" . number_format($failed) . "</b>",
            'parse_mode'   => 'HTML',
            'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به پنل مدیریت', 'callback_data' => 'adm_panel', 'style' => 'danger']]]]
        ]);
        exit;
    }

    if ($data === 'manage_services') {
        $stmt = $pdo->prepare("SELECT id, server_name, status FROM coreinet_services WHERE chat_id = ? AND status != 'failed' ORDER BY id DESC LIMIT 10");
        $stmt->execute([$chat_id]);
        $services = $stmt->fetchAll(PDO::FETCH_ASSOC);

        if (!$services) {
            sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id, 'text' => "شما هنوز سرویسی ثبت نکرده‌اید ❌", 'show_alert' => true]);
            exit;
        }

        sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id]);
        $inline_keyboard = [];
        foreach ($services as $srv) {
            if ($srv['status'] === 'active')               { $icon = '🟢'; $st_btn = 'success'; }
            elseif ($srv['status'] === 'paid')             { $icon = '⏳'; $st_btn = 'primary'; }
            elseif ($srv['status'] === 'awaiting_payment') { $icon = '💳'; $st_btn = 'primary'; }
            else                                           { $icon = '🔴'; $st_btn = null; }
            $btn = ['text' => "$icon " . $srv['server_name'], 'callback_data' => 'view_srv_' . $srv['id']];
            if ($st_btn) $btn['style'] = $st_btn;
            $inline_keyboard[] = [$btn];
        }
        $inline_keyboard[] = [['text' => '🔙 بازگشت', 'callback_data' => 'account_info', 'style' => 'danger']];

        sendTelegramRequest('editMessageText', [
            'chat_id'      => $chat_id,
            'message_id'   => $message_id,
            'text'         => "📂 <b>لیست سرویس‌های شما:</b>\nبرای مشاهده اطلاعات دقیق هر سرویس، روی آن کلیک کنید.",
            'reply_markup' => ['inline_keyboard' => $inline_keyboard],
            'parse_mode'   => 'HTML'
        ]);
        exit;
    }

    sendTelegramRequest('answerCallbackQuery', ['callback_query_id' => $callback_id]);

    // کال‌بک‌های پنل مدیریت
    if (strpos($data, 'adm_') === 0) {
        if (!isAdmin($chat_id)) exit;

        if ($data === 'adm_panel') {
            $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
            $panel = getAdminPanelMenu();
            sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $panel['text'], 'reply_markup' => $panel['reply_markup'], 'parse_mode' => 'HTML']);
        } elseif ($data === 'adm_stats') {
            $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
            $stats = getAdminStatsView($pdo);
            sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $stats['text'], 'reply_markup' => $stats['reply_markup'], 'parse_mode' => 'HTML']);
        } elseif ($data === 'adm_prices') {
            $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
            $prices = getAdminPricesMenu();
            sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $prices['text'], 'reply_markup' => $prices['reply_markup'], 'parse_mode' => 'HTML']);
        } elseif (strpos($data, 'adm_edit_price_') === 0) {
            $type = substr($data, strlen('adm_edit_price_'));
            $cfg  = getServerConfig($type);
            if ($cfg) {
                $pdo->prepare("UPDATE coreinet_users SET step = ? WHERE chat_id = ?")->execute(['adm_price_' . $type, $chat_id]);
                sendTelegramRequest('editMessageText', [
                    'chat_id'      => $chat_id,
                    'message_id'   => $message_id,
                    'text'         => "💵 <b>ویرایش قیمت " . h($cfg['label']) . "</b>\n\nقیمت فعلی هر گیگابایت: <b>" . number_format($cfg['price_per_gb']) . " تومان</b>\n\nلطفاً قیمت جدید را به <b>تومان</b> تایپ و ارسال کنید:",
                    'parse_mode'   => 'HTML',
                    'reply_markup' => ['inline_keyboard' => [[['text' => '🔙 بازگشت به لیست قیمت‌ها', 'callback_data' => 'adm_prices', 'style' => 'danger']]]]
                ]);
            }
        } elseif ($data === 'adm_broadcast') {
            $pdo->prepare("UPDATE coreinet_users SET step = 'adm_awaiting_broadcast' WHERE chat_id = ?")->execute([$chat_id]);
            sendTelegramRequest('editMessageText', [
                'chat_id'      => $chat_id,
                'message_id'   => $message_id,
                'text'         => "📣 <b>ارسال پیام همگانی</b>\n\nلطفاً پیام مورد نظر خود را (متن، عکس، ویدیو، فایل و...) در همین صفحه ارسال کنید تا پیش‌نمایش و دکمه تایید نمایش داده شود:",
                'parse_mode'   => 'HTML',
                'reply_markup' => ['inline_keyboard' => [[['text' => '❌ لغو و بازگشت', 'callback_data' => 'adm_panel', 'style' => 'danger']]]]
            ]);
        }
        exit;
    }

    // کال‌بک‌های کاربری
    if ($data === 'main_menu' || $data === 'cancel_order') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getMainInlineMenu($chat_id);
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup']]);
        exit;
    }

    if ($data === 'account_info') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getAccountMenu($pdo, $chat_id);
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($data === 'tutorials_menu') {
        $menu = getTutorialsMenu();
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if ($data === 'contact_menu') {
        $menu = getContactMenu();
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if (strpos($data, 'reject_srv_') === 0 && isAdmin($chat_id)) {
        $order_id = (int)str_replace('reject_srv_', '', $data);
        $stmt = $pdo->prepare("SELECT chat_id, server_name FROM coreinet_services WHERE id = ?");
        $stmt->execute([$order_id]);
        $order = $stmt->fetch(PDO::FETCH_ASSOC);
        if ($order) {
            $pdo->prepare("UPDATE coreinet_services SET status = 'rejected' WHERE id = ?")->execute([$order_id]);
            sendTelegramRequest('sendMessage', [
                'chat_id'      => $order['chat_id'],
                'text'         => "❌ <b>سفارش شما لغو شد</b>\n\nسفارش #$order_id (سرور " . h($order['server_name']) . ") توسط مدیریت لغو گردید.",
                'parse_mode'   => 'HTML',
                'reply_markup' => getReplyKeyboard($order['chat_id'])
            ]);
            sendTelegramRequest('editMessageText', ['chat_id' => $admin_id, 'message_id' => $message_id, 'text' => "❌ سفارش کد #$order_id توسط شما لغو شد.", 'reply_markup' => ['inline_keyboard' => []]]);
        }
        exit;
    }

    if ($data === 'tut_wg') {
        $msg = "آموزش استفاده از <b>وایرگارد (WireGuard)</b> 💣:\n\n1️⃣ نرم‌افزار وایرگارد را نصب کنید.\n2️⃣ فایل کانفیگ (<code>.conf</code>) دریافتی را ذخیره کنید.\n3️⃣ در برنامه روی <b>+</b> بزنید و <code>Import from file</code> را انتخاب کنید.\n4️⃣ دکمه اتصال (Connect) را بزنید 🚀.";
        $kb = ['inline_keyboard' => [
            [['text' => '📥 دانلود WireGuard', 'url' => 'https://www.wireguard.com/install/', 'style' => 'primary']],
            [['text' => '🔙 بازگشت', 'callback_data' => 'tutorials_menu', 'style' => 'danger']]
        ]];
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $msg, 'reply_markup' => $kb, 'parse_mode' => 'HTML']);
        exit;
    }

    if ($data === 'tut_v2ray') {
        $msg = "آموزش استفاده از <b>V2ray</b> 🧩:\n\n1️⃣ برنامه <b>V2rayNG</b> (اندروید) یا <b>V2Box</b> (آیفون) را نصب کنید.\n2️⃣ کد کانفیگ دریافتی را کامل کپی کنید.\n3️⃣ روی آیکون <b>+</b> بزنید و <code>Import from Clipboard</code> را انتخاب کنید.\n4️⃣ دکمه اتصال را بزنید 🌐.";
        $kb = ['inline_keyboard' => [
            [['text' => '📥 دانلود V2rayNG', 'url' => 'https://github.com/2dust/v2rayNG/releases', 'style' => 'primary']],
            [['text' => '🔙 بازگشت', 'callback_data' => 'tutorials_menu', 'style' => 'danger']]
        ]];
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $msg, 'reply_markup' => $kb, 'parse_mode' => 'HTML']);
        exit;
    }

    if ($data === 'tut_sub') {
        $msg = "آموزش استفاده از <b>لینک ساب (Subscription)</b> 👾:\n\n🔹 <b>در V2rayNG:</b> از منوی کناری <code>Subscription Group</code> را باز کرده و لینک ساب را اضافه و <code>Update Subscription</code> بزنید.\n🔹 <b>در V2Box:</b> در تب <code>Configs</code> گزینه <code>Add Subscription</code> را انتخاب و صفحه را به پایین بکشید ✨.";
        $kb = ['inline_keyboard' => [
            [
                ['text' => '📥 دانلود V2rayNG', 'url' => 'https://github.com/2dust/v2rayNG/releases', 'style' => 'primary'],
                ['text' => '📥 دانلود V2Box', 'url' => 'https://apps.apple.com/app/v2box-v2ray-client/id6446814690', 'style' => 'primary']
            ],
            [['text' => '🔙 بازگشت', 'callback_data' => 'tutorials_menu', 'style' => 'danger']]
        ]];
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $msg, 'reply_markup' => $kb, 'parse_mode' => 'HTML']);
        exit;
    }

    if ($data === 'buy_new') {
        $pdo->prepare("UPDATE coreinet_users SET step = 'none' WHERE chat_id = ?")->execute([$chat_id]);
        $menu = getServerTypesMenu();
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if (strpos($data, 'view_srv_') === 0) {
        $srv_id = (int)str_replace('view_srv_', '', $data);
        $stmt = $pdo->prepare("SELECT * FROM coreinet_services WHERE id = ? AND chat_id = ?");
        $stmt->execute([$srv_id, $chat_id]);
        $srv = $stmt->fetch(PDO::FETCH_ASSOC);

        if ($srv) {
            $srv_cfg = getServerConfig($srv['server_type']);
            $srv_lbl = $srv_cfg ? $srv_cfg['label'] : $srv['server_type'];

            $msg = "🔍 <b>جزئیات سرویس شما:</b>\n\n"
                 . "🏷 کد سفارش: <code>#" . $srv['id'] . "</code>\n"
                 . "📝 نام سرور: <code>" . h($srv['server_name']) . "</code>\n"
                 . "⚙️ نوع سرویس: " . h($srv_lbl) . "\n"
                 . "📦 حجم: " . (int)$srv['volume'] . " گیگابایت\n";

            $kb_rows = [];
            if ($srv['status'] === 'awaiting_payment') {
                $amt_fmt = number_format((int)($srv['paid_amount'] ?: $srv['price']));
                $msg .= "💳 وضعیت: <b>در انتظار پرداخت ($amt_fmt تومان)</b>";
                if (!empty($srv['pay_url']))   $kb_rows[] = [['text' => '💳 ورود به صفحه پرداخت', 'url' => $srv['pay_url'], 'style' => 'primary']];
                if (!empty($srv['pay_token'])) $kb_rows[] = [['text' => '✅ واریز کردم (بررسی فوری)', 'callback_data' => 'cp_verify_' . $srv['pay_token'], 'style' => 'success']];
            } elseif ($srv['status'] === 'paid' || $srv['status'] === 'pending') {
                $msg .= "⏳ وضعیت: <b>پرداخت تایید شده (در انتظار ارسال کانفیگ توسط پشتیبانی)</b>";
            } elseif ($srv['status'] === 'active') {
                $days_left = max(0, round((strtotime($srv['expires_at']) - time()) / 86400));
                $msg .= "🟢 وضعیت: فعال\n⏳ اعتبار باقی‌مانده: $days_left روز\n\n🔑 <b>اطلاعات اتصال:</b>\n<code>" . h($srv['config_text']) . "</code>\n";
            } else {
                $msg .= "🔴 وضعیت: منقضی شده یا لغو شده";
            }

            $kb_rows[] = [['text' => '🔙 بازگشت به لیست', 'callback_data' => 'manage_services', 'style' => 'danger']];
            sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $msg, 'reply_markup' => ['inline_keyboard' => $kb_rows], 'parse_mode' => 'HTML']);
        }
        exit;
    }

    if (strpos($data, 'type_') === 0) {
        $selected_type = str_replace('type_', '', $data);
        if (!getServerConfig($selected_type)) exit;
        $pdo->prepare("UPDATE coreinet_users SET step = 'selecting_volume', temp_type = ? WHERE chat_id = ?")->execute([$selected_type, $chat_id]);
        $menu = getVolumeMenu($selected_type);
        sendTelegramRequest('editMessageText', ['chat_id' => $chat_id, 'message_id' => $message_id, 'text' => $menu['text'], 'reply_markup' => $menu['reply_markup'], 'parse_mode' => 'HTML']);
        exit;
    }

    if (strpos($data, 'vol_') === 0) {
        $parts = explode('_', $data);
        $selected_type = (count($parts) === 3) ? $parts[1] : '';
        $volume        = (count($parts) === 3) ? (int)$parts[2] : 0;
        $cfg           = getServerConfig($selected_type);
        if (!$cfg || $volume < 10 || $volume > 100) exit;

        $price = $volume * $cfg['price_per_gb'];
        $pdo->prepare("UPDATE coreinet_users SET step = 'awaiting_name', temp_type = ?, temp_vol = ?, temp_price = ? WHERE chat_id = ?")
            ->execute([$selected_type, $volume, $price, $chat_id]);

        $back_kb = ['inline_keyboard' => [
            [['text' => '🔙 بازگشت به انتخاب حجم', 'callback_data' => 'type_' . $selected_type, 'style' => 'danger']],
            [['text' => '❌ انصراف', 'callback_data' => 'cancel_order', 'style' => 'danger']]
        ]];

        sendTelegramRequest('editMessageText', [
            'chat_id'      => $chat_id,
            'message_id'   => $message_id,
            'text'         => "⚙️ نوع سرویس: <b>" . h($cfg['label']) . "</b>\n📦 حجم انتخاب شده: <b>$volume گیگابایت</b>\n💵 مبلغ قابل پرداخت: <b>" . number_format($price) . " تومان</b>\n\nلطفاً یک نام دلخواه (به زبان انگلیسی) برای سرور خود تایپ کرده و ارسال کنید:",
            'reply_markup' => $back_kb,
            'parse_mode'   => 'HTML'
        ]);
        exit;
    }
}
