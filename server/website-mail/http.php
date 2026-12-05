<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
require __DIR__.'/core.php';
umask(0077);ini_set('display_errors','0');
function output(int $http,array $body): never {http_response_code($http);header('Content-Type: application/json; charset=utf-8');header('Cache-Control: no-store');echo json_encode($body,JSON_UNESCAPED_SLASHES);exit;}
try {
    header('X-Content-Type-Options: nosniff');
    if (($_SERVER['HTTPS']??'')!=='on') reject(426,'https_required');
    $origin=$_SERVER['HTTP_ORIGIN']??'';
    if (!in_array($origin,['https://www.koreacentralasia.com','https://koreacentralasia.com'],true)) reject(403,'origin');
    header('Access-Control-Allow-Origin: '.$origin);header('Vary: Origin');header('Access-Control-Allow-Methods: POST, OPTIONS');header('Access-Control-Allow-Headers: Content-Type');
    $method=$_SERVER['REQUEST_METHOD']??'';
    if ($method==='OPTIONS') {http_response_code(204);exit;}
    if ($method!=='POST') reject(405,'method');
    if (strtolower(trim(explode(';',$_SERVER['CONTENT_TYPE']??'')[0]))!=='application/json') reject(415,'content_type');
    if (PHP_VERSION_ID<80400 || !extension_loaded('pdo_sqlite') || !function_exists('mail')) reject(503,'runtime');
    $config=json_decode((string)file_get_contents(__DIR__.'/config.json'),true,32,JSON_THROW_ON_ERROR);
    if (empty($config['enabled']) || strlen($config['rate_key']??'')<32) reject(503,'not_configured');
    if (!empty($config['test_only']) && !in_array($_SERVER['REMOTE_ADDR']??'',$config['test_ips']??[],true)) reject(403,'test_only');
    if ((int)($_SERVER['CONTENT_LENGTH']??0)>32768) reject(413,'size');
    $raw=file_get_contents('php://input',false,null,0,32769);
    if ($raw===false||strlen($raw)>32768) reject(413,'size');
    try {$data=json_decode($raw,true,32,JSON_THROW_ON_ERROR);}catch(\JsonException $e){reject(400,'json');}
    if (!is_array($data)||array_is_list($data)) reject(400,'json');
    $data=validate($data,$config);
    $db=database(__DIR__.'/requests.sqlite');
    [$http,$id]=accept($db,$data,hash_hmac('sha256',$_SERVER['REMOTE_ADDR']??'',$config['rate_key']),time());
    // Acceptance means durable storage; cron is responsible for email submission.
    output($http,['ok'=>true,'schema_version'=>'0.1','status'=>'accepted','request_id'=>$id,'idempotency_key'=>$data['idempotency_key']]);
} catch (Rejection $e) {
    if ($e->http===429) header('Retry-After: 600');
    output($e->http,['ok'=>false,'code'=>$e->getMessage()]);
} catch (\Throwable $e) {output(503,['ok'=>false,'code'=>'temporarily_unavailable']);}
