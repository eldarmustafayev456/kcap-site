<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
if (PHP_SAPI!=='cli') {http_response_code(404);exit;}
umask(0077);require __DIR__.'/core.php';
require __DIR__.'/acknowledgements.php';
$config=json_decode((string)file_get_contents(__DIR__.'/config.json'),true,32,JSON_THROW_ON_ERROR);
if (empty($config['enabled'])) exit;
$db=database(__DIR__.'/requests.sqlite');
$result=dispatch($db,__DIR__);
$result['acknowledgements']=dispatchAcknowledgements($db,__DIR__,$config);
file_put_contents(__DIR__.'/worker-status.json',json_encode($result));
echo json_encode($result).PHP_EOL;
