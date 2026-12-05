<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
function testPlain(array $args): string {preg_match('/Content-Type: text\/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n(.*?)(?=--kcap_)/s',$args[2],$m);return base64_decode($m[1]??'');}

require __DIR__.'/core.php';require __DIR__.'/acknowledgements.php';umask(0077);
$checks=[];
function ackCheck(bool $ok,string $label):void {global $checks;if(!$ok)throw new \RuntimeException($label);$checks[]=$label;}
$dir=sys_get_temp_dir().'/kcap-ack-unit-'.bin2hex(random_bytes(6));mkdir($dir,0700);$db=database($dir.'/test.sqlite');
$cfg=['acknowledgements'=>['enabled'=>true,'after_request_seq'=>1]];
$d=['request_type'=>'contact','contact_email'=>'safe-recipient@unit.example.edu','language'=>'ru','message'=>'PRIVATE TEXT MUST NOT APPEAR'];
function ackRequest(\PDO $db,array $d,int $number):array {
    $db->prepare('INSERT INTO requests(request_id,idem,fingerprint,payload,created_at) VALUES(?,?,?,?,?)')->execute(['KCAP-R-2026-'.(1000000+$number),'unit-'.$number,'unused',json_encode($d),gmdate('c')]);
    return $db->query('SELECT * FROM requests ORDER BY seq DESC LIMIT 1')->fetch();
}
ackRequest($db,$d,1);$calls=[];$transport=function(...$args)use(&$calls){$calls[]=$args;return true;};
ackCheck(dispatchAcknowledgements($db,$dir,[], $transport)['state']==='disabled','disabled by default');
try {dispatchAcknowledgements($db,$dir,['acknowledgements'=>['enabled'=>true]],$transport);throw new \RuntimeException('missing cutoff accepted');}catch(\RuntimeException $e){ackCheck($e->getMessage()==='acknowledgement_cutoff_required','explicit historical cutoff required');}
$row=ackRequest($db,$d,2);dispatchAcknowledgements($db,$dir,$cfg,$transport);
ackCheck(count($calls)===1 && (int)$db->query('SELECT COUNT(*) FROM acknowledgements')->fetchColumn()===1,'historical requests excluded');
ackCheck($calls[0][0]===$d['contact_email'] && $calls[0][3]['Reply-To']==='project@koreacentralasia.com','validated recipient and work reply address');
ackCheck($calls[0][3]['Auto-Submitted']==='auto-replied' && $calls[0][4]==='-f<>','auto-reply marker and empty envelope');
$body=testPlain($calls[0]);ackCheck(str_contains($body,$row['request_id']) && !str_contains($body,$d['message']),'reference included without echoing submitted content');
dispatchAcknowledgements($db,$dir,$cfg,$transport);ackCheck(count($calls)===1,'repeat worker does not resend');
foreach(['ru'=>'Здравствуйте','en'=>'Thank you','ko'=>'문의해 주셔서'] as $lang=>$text){$v=$row;$t=$d;$t['language']=$lang;$v['payload']=json_encode($t);ackCheck(str_contains(testPlain(acknowledgementMessage($v)),$text),'localized '.$lang);}
foreach(['project@koreacentralasia.com','info@koreacentralasia.com','website-test@example.com','x@fake.test','no-reply@unit.example.edu',"x@unit.example.edu\r\nBcc:other@unit.example.edu"] as $email) ackCheck(!acknowledgementRecipient($email),'unsafe or internal recipient blocked '.$email);
$bad=$d;$bad['contact_email']='project@koreacentralasia.com';ackRequest($db,$bad,3);dispatchAcknowledgements($db,$dir,$cfg,$transport);ackCheck(count($calls)===1 && (int)$db->query("SELECT COUNT(*) FROM acknowledgements WHERE mail_state='suppressed'")->fetchColumn()===1,'internal address is recorded without sending');
$fresh=$d;$fresh['contact_email']='retry@unit.example.edu';ackRequest($db,$fresh,4);dispatchAcknowledgements($db,$dir,$cfg,fn(...$a)=>false);ackCheck($db->query('SELECT mail_state FROM acknowledgements WHERE request_seq=4')->fetchColumn()==='pending','transport refusal retained');
$db->exec('UPDATE acknowledgements SET retry_at=0');dispatchAcknowledgements($db,$dir,$cfg,$transport);ackCheck(count($calls)===2,'refused delivery retries');
$fresh['contact_email']='uncertain@unit.example.edu';ackRequest($db,$fresh,5);dispatchAcknowledgements($db,$dir,$cfg,function(...$a){throw new \RuntimeException('uncertain transport');});ackCheck($db->query('SELECT mail_state FROM acknowledgements WHERE request_seq=5')->fetchColumn()==='review','uncertain transport requires review');
$fresh['contact_email']='interrupted@unit.example.edu';ackRequest($db,$fresh,6);dispatchAcknowledgements($db,$dir,$cfg,fn(...$a)=>false);$db->exec("UPDATE acknowledgements SET mail_state='dispatching' WHERE request_seq=6");dispatchAcknowledgements($db,$dir,$cfg,$transport);ackCheck(count($calls)===2 && $db->query('SELECT mail_state FROM acknowledgements WHERE request_seq=6')->fetchColumn()==='review','interrupted send is not repeated');
for($i=7;$i<=9;$i++)ackRequest($db,$d,$i);dispatchAcknowledgements($db,$dir,$cfg,$transport);ackCheck(count($calls)===4 && $db->query('SELECT mail_state FROM acknowledgements WHERE request_seq=9')->fetchColumn()==='suppressed','per-recipient abuse limit');
$team=message($row);ackCheck($team[3]['Auto-Submitted']==='auto-generated' && $team[3]['X-Auto-Response-Suppress']==='All','internal notifications suppress automatic replies');
ackCheck($db->query('PRAGMA integrity_check')->fetchColumn()==='ok','database integrity');
$result=['passed'=>count($checks),'checks'=>$checks,'mail_sent'=>false];file_put_contents(__DIR__.'/ack-unit-results.json',json_encode($result,JSON_PRETTY_PRINT|JSON_UNESCAPED_UNICODE));echo json_encode($result,JSON_UNESCAPED_UNICODE).PHP_EOL;
