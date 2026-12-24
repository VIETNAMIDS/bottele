<?php
declare(strict_types=1);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function beJson(int $status, array $body): never {
    http_response_code($status);
    echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') beJson(405, ['ok' => false, 'error' => 'method_not_allowed']);
if ((int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 12000) beJson(413, ['ok' => false, 'error' => 'request_too_large']);
$config = require dirname(__DIR__) . '/config.php';
$expected = trim((string) ($config['tiktok_profile_api_token'] ?? ''));
$auth = (string) ($_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '');
if ($expected === '' || !preg_match('/^Bearer\s+(.+)$/i', $auth, $m) || !hash_equals($expected, trim($m[1]))) beJson(401, ['ok' => false, 'error' => 'unauthorized']);

$ratePath = dirname(__DIR__) . '/storage/bottelevip-rate.json';
$rateFp = @fopen($ratePath, 'c+');
if (!$rateFp || !flock($rateFp, LOCK_EX)) beJson(503, ['ok' => false, 'error' => 'rate_limit_unavailable']);
$now = time();
$rateKey = hash('sha256', $expected . '|' . (string) ($_SERVER['REMOTE_ADDR'] ?? 'unknown'));
$rawRate = stream_get_contents($rateFp);
$rates = is_string($rawRate) ? json_decode($rawRate, true) : [];
if (!is_array($rates)) $rates = [];
$entry = is_array($rates[$rateKey] ?? null) ? $rates[$rateKey] : ['start' => $now, 'count' => 0];
if ($now - (int) $entry['start'] >= 60) $entry = ['start' => $now, 'count' => 0];
if ((int) $entry['count'] >= 30) {
    flock($rateFp, LOCK_UN);
    fclose($rateFp);
    beJson(429, ['ok' => false, 'error' => 'rate_limited', 'retry_after' => max(1, 60 - ($now - (int) $entry['start']))]);
}
$entry['count']++;
$rates[$rateKey] = $entry;
foreach ($rates as $key => $value) if (!is_array($value) || $now - (int) ($value['start'] ?? 0) > 3600) unset($rates[$key]);
rewind($rateFp);
ftruncate($rateFp, 0);
fwrite($rateFp, json_encode($rates));
flock($rateFp, LOCK_UN);
fclose($rateFp);

$rawInput = (string) file_get_contents('php://input');
if (strlen($rawInput) > 12000) beJson(413, ['ok' => false, 'error' => 'request_too_large']);
$input = json_decode($rawInput, true);
if (!is_array($input)) beJson(400, ['ok' => false, 'error' => 'invalid_json']);
$action = (string) ($input['action'] ?? '');
$GLOBALS['config'] = $config;
require_once dirname(__DIR__) . '/tg-tiktok-buff.php';
if ($action === 'profile') {
    $username = tikBuffCleanUsername((string) ($input['username'] ?? ''));
    if (!tikBuffValidUsername($username)) beJson(400, ['ok' => false, 'error' => 'invalid_username']);
    $call = tikBuffWrapperCall('profile', ['username' => $username], 5, 45);
    $profile = $call['body']['profile'] ?? null;
    if ($call['http'] !== 200 || empty($call['body']['ok']) || !is_array($profile)) beJson(502, ['ok' => false, 'error' => 'profile_unavailable']);
    $keys = ['handle', 'name', 'bio', 'verified', 'privateAccount', 'is_live', 'followers', 'following', 'likes', 'videos', 'user_id', 'avatarUrl'];
    beJson(200, ['ok' => true, 'profile' => array_intersect_key($profile, array_flip($keys))]);
}
if ($action === 'video') {
    $url = trim((string) ($input['url'] ?? ''));
    $host = strtolower((string) parse_url($url, PHP_URL_HOST));
    $allowed = ['tiktok.com', 'www.tiktok.com', 'm.tiktok.com', 'vm.tiktok.com', 'vt.tiktok.com'];
    if (!filter_var($url, FILTER_VALIDATE_URL) || !in_array($host, $allowed, true) || strlen($url) > 2000) beJson(400, ['ok' => false, 'error' => 'invalid_video_url']);
    $call = tikBuffWrapperCall('videoDetails', ['url' => $url, 'service' => 'likes'], 6, 45);
    $video = $call['body']['body'] ?? $call['body'];
    if ($call['http'] !== 200 || !is_array($video) || empty($video['aweme_id'])) beJson(502, ['ok' => false, 'error' => 'video_unavailable']);
    $keys = ['aweme_id', 'desc', 'title', 'cover', 'animated_cover', 'duration', 'create_time', 'stats', 'author', 'music'];
    beJson(200, ['ok' => true, 'video' => array_intersect_key($video, array_flip($keys))]);
}
beJson(400, ['ok' => false, 'error' => 'unsupported_action']);
