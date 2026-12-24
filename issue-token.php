<?php
declare(strict_types=1);
if (PHP_SAPI !== 'cli') {
    http_response_code(404);
    exit;
}
$path = dirname(__DIR__, 2) . '/storage/aiprovip-secrets.php';
$secrets = is_file($path) ? require $path : [];
if (!is_array($secrets)) exit(2);
$token = bin2hex(random_bytes(32));
$secrets['tiktok_profile_api_token'] = $token;
$written = file_put_contents($path, "<?php\nreturn " . var_export($secrets, true) . ";\n", LOCK_EX);
if ($written === false) exit(3);
@chmod($path, 0600);
echo $token . PHP_EOL;
