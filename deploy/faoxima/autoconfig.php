<?php
/**
 * نصب خودکار فاکسیما برای پلتفرم ربات‌ساز.
 *
 * این فایل در ریشهٔ فاکسیما قرار می‌گیرد و بعد از بالا آمدن کانتینرها
 * یک بار با `php autoconfig.php` اجرا می‌شود:
 *   - توکن و آیدی عددی را دقیقاً از متغیرهای محیطی می‌خواند
 *   - دیتابیس را می‌سازد (table.php)
 *   - رکورد مدیر اصلی را ثبت می‌کند
 *   - وب‌هوک ربات را با secret_token تنظیم می‌کند
 */

declare(strict_types=1);

const REQUIRED_ENV = ['TELEGRAM_BOT_TOKEN', 'TELEGRAM_ADMIN_ID', 'DOMAIN'];

function ac_out(array $payload, int $code = 0): void
{
    echo json_encode($payload, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . PHP_EOL;
    exit($code);
}

function ac_env(string $name): string
{
    $value = getenv($name);
    return is_string($value) ? trim($value) : '';
}

function ac_api(string $token, string $method, array $params = []): array
{
    $url = 'https://api.telegram.org/bot' . $token . '/' . $method;
    $ch = curl_init($url);
    curl_setopt_array($ch, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => http_build_query($params),
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_TIMEOUT => 20,
        CURLOPT_CONNECTTIMEOUT => 10,
    ]);
    $raw = curl_exec($ch);
    $err = curl_error($ch);
    curl_close($ch);
    if ($raw === false) {
        return ['ok' => false, 'description' => 'network: ' . $err];
    }
    $decoded = json_decode((string) $raw, true);
    return is_array($decoded) ? $decoded : ['ok' => false, 'description' => 'invalid response'];
}

foreach (REQUIRED_ENV as $name) {
    if (ac_env($name) === '') {
        ac_out(['ok' => false, 'stage' => 'env', 'error' => "missing env: {$name}"], 2);
    }
}

$token = ac_env('TELEGRAM_BOT_TOKEN');
$adminId = ac_env('TELEGRAM_ADMIN_ID');
$domain = ac_env('DOMAIN');

if (!preg_match('/^\d{6,12}$/', $adminId)) {
    ac_out(['ok' => false, 'stage' => 'validate', 'error' => 'admin id must be numeric'], 3);
}

$me = ac_api($token, 'getMe');
if (empty($me['ok'])) {
    ac_out([
        'ok' => false,
        'stage' => 'getMe',
        'error' => (string) ($me['description'] ?? 'invalid token'),
    ], 4);
}

$username = (string) ($me['result']['username'] ?? '');

// --- دیتابیس: table.php خودش config.php و اتصال را آماده می‌کند ---
$dbError = null;
for ($attempt = 1; $attempt <= 30; $attempt++) {
    try {
        require __DIR__ . '/table.php';
        if (isset($pdo) && $pdo instanceof PDO) {
            $dbError = null;
            break;
        }
        $dbError = 'PDO not available';
    } catch (Throwable $e) {
        $dbError = $e->getMessage();
    }
    sleep(2);
}

if ($dbError !== null || !isset($pdo) || !($pdo instanceof PDO)) {
    ac_out(['ok' => false, 'stage' => 'database', 'error' => (string) $dbError], 5);
}

// --- مدیر اصلی ---
try {
    $pdo->exec("CREATE TABLE IF NOT EXISTS `admin` (
        `id_admin` varchar(500) NOT NULL,
        `username` varchar(1000) NOT NULL,
        `password` varchar(1000) NOT NULL,
        `password_hash` varchar(255) NULL,
        `iplogin` varchar(1000) NULL,
        `rule` varchar(500) NOT NULL,
        `status` varchar(20) NOT NULL DEFAULT 'active',
        PRIMARY KEY (`id_admin`)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4");

    $exists = $pdo->prepare("SELECT 1 FROM `admin` WHERE `id_admin` = ? LIMIT 1");
    $exists->execute([$adminId]);
    if (!$exists->fetchColumn()) {
        $insert = $pdo->prepare(
            "INSERT INTO `admin` (`id_admin`, `username`, `password`, `password_hash`, `rule`)
             VALUES (?, '', '', ?, 'administrator')"
        );
        $insert->execute([$adminId, password_hash(bin2hex(random_bytes(16)), PASSWORD_DEFAULT)]);
    }
} catch (Throwable $e) {
    ac_out(['ok' => false, 'stage' => 'admin', 'error' => $e->getMessage()], 6);
}

// --- وب‌هوک ---
// دامنه دارد → https؛ فقط IP داریم → http روی همان IP:PORT
$scheme = ac_env('PUBLIC_SCHEME');
if ($scheme !== 'https' && $scheme !== 'http') {
    $scheme = preg_match('/^\d{1,3}(\.\d{1,3}){3}(:\d+)?$/', $domain) ? 'http' : 'https';
}
$webhookUrl = $scheme . '://' . $domain . '/index.php';
$secret = ac_env('WEBHOOK_SECRET');
if ($secret === '') {
    $secret = bin2hex(random_bytes(24));
}

$hook = ac_api($token, 'setWebhook', [
    'url' => $webhookUrl,
    'secret_token' => $secret,
    'drop_pending_updates' => 'true',
    'allowed_updates' => json_encode(['message', 'callback_query', 'pre_checkout_query', 'inline_query']),
]);
if (empty($hook['ok'])) {
    ac_out([
        'ok' => false,
        'stage' => 'setWebhook',
        'error' => (string) ($hook['description'] ?? 'unknown error'),
        'url' => $webhookUrl,
    ], 7);
}

$stateDir = __DIR__ . '/storage';
if (!is_dir($stateDir)) {
    @mkdir($stateDir, 0775, true);
}
@file_put_contents($stateDir . '/deploy_state.json', json_encode([
    'installed_at' => gmdate('c'),
    'domain' => $domain,
    'bot_username' => $username,
    'admin_id' => $adminId,
    'webhook' => $webhookUrl,
], JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT));

ac_out([
    'ok' => true,
    'stage' => 'done',
    'bot_username' => $username,
    'webhook' => $webhookUrl,
    'admin_id' => $adminId,
]);
