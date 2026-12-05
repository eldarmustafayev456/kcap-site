<?php
declare(strict_types=1);
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
require dirname(__DIR__).'/website-mail-v1/branded-mail.php';
$data = json_decode((string)file_get_contents('php://stdin'), true, 16, JSON_THROW_ON_ERROR);
$plain = (string)($data['plain'] ?? '');
$reference = (string)($data['request_id'] ?? '');
if ($reference !== '' && !preg_match('/^KCAP-[A-Za-z0-9-]{1,90}$/D', $reference)) throw new RuntimeException('invalid_reference');
$row = ['request_id'=>$reference, 'payload'=>json_encode(['language'=>$data['language'] ?? 'en', 'request_type'=>'contact'])];
$html = \KcapWebsiteMail\brandedHtml($plain, $row, true);
if ($reference === '') {
    $html = preg_replace('~<tr><td style="padding:0 28px 22px"><table role="presentation".*?</table></td></tr>~s', '', $html, 1, $count);
    if ($count !== 1) throw new RuntimeException('reference_layout_changed');
}
$logo = file_get_contents(dirname(__DIR__).'/website-mail-v1/kcap-email-logo.png');
if ($logo === false || !str_starts_with($logo, "\x89PNG")) throw new RuntimeException('mail_logo_missing');
echo json_encode(['html'=>$html, 'logo_base64'=>base64_encode($logo)], JSON_UNESCAPED_UNICODE|JSON_THROW_ON_ERROR);
