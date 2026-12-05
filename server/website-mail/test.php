<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
function testPlain(array $args): string {preg_match('/Content-Type: text\/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n(.*?)(?=--kcap_)/s',$args[2],$m);return base64_decode($m[1]??'');}

require __DIR__.'/core.php';umask(0077);
$config=json_decode(file_get_contents(__DIR__.'/config.example.json'),true,32,JSON_THROW_ON_ERROR);
$passed=[];
function check(bool $ok,string $name): void {global $passed;if(!$ok)throw new \RuntimeException($name);$passed[]=$name;}
function rejects(callable $f,int $status,string $name): void {try{$f();}catch(Rejection $e){check($e->http===$status,$name);return;}throw new \RuntimeException($name);}
$base=['schema_version'=>'0.1','request_type'=>'contact','language'=>'ru','company_name'=>'TEST KCAP Website Delivery','company_country'=>'','contact_name'=>'TEST Contact','contact_email'=>'website-test@example.com','company_website'=>'','website'=>'','consent'=>['accepted'=>true,'version'=>$config['consent_version']],'idempotency_key'=>'a1a1a1a1-1111-4111-8111-111111111111','topic'=>'general','message'=>'Synthetic test; no client data.'];
$data=validate($base,$config);check($data['company_name']===$base['company_name'],'contact validation');
$project=$base;unset($project['topic']);$project['request_type']='project_interest';$project['company_country']='TEST Korea';$project['project_id']='KCAP-UZ-001';$project['project_title']=$config['projects']['KCAP-UZ-001']['ru'];check(validate($project,$config)['project_id']==='KCAP-UZ-001','published project validation');
$business=$base;unset($business['topic']);$business['request_type']='business_landing';$business['company_country']='TEST Korea';$business['service_mode']='one_off';check(validate($business,$config)['service_mode']==='one_off','business validation');
$offer=$base;unset($offer['topic'],$offer['message']);$offer=array_merge($offer,['request_type'=>'showroom_offer','company_country'=>'TEST Korea','offer_type'=>'technology','category'=>'industry','offer_name'=>'TEST Offer','offer_description'=>'Synthetic test','offer_url'=>'https://example.com/test','buyer_email'=>'','buyer_contact_publication_consent'=>false]);check(validate($offer,$config)['offer_name']==='TEST Offer','showroom validation');
rejects(fn()=>validate(array_merge($base,['contact_email'=>"a@example.com\r\nBcc:x@example.com"]),$config),422,'header injection rejected');
rejects(fn()=>validate(array_merge($base,['consent'=>['accepted'=>false,'version'=>$config['consent_version']]]),$config),422,'missing consent rejected');
rejects(fn()=>validate(array_merge($base,['to'=>'other@example.com']),$config),422,'recipient override rejected');
rejects(fn()=>validate(array_merge($project,['project_id'=>'FAKE']),$config),422,'unknown project rejected');
rejects(fn()=>validate(array_merge($offer,['buyer_email'=>'buyer@example.com']),$config),422,'buyer permission enforced');
rejects(fn()=>validate(array_merge($base,['website'=>'spam']),$config),422,'honeypot enforced');
rejects(fn()=>validate(array_merge($base,['message'=>str_repeat('😀',2501)]),$config),422,'UTF16 limits enforced');
$dir=sys_get_temp_dir().'/kcap-website-unit-'.bin2hex(random_bytes(5));mkdir($dir,0700);$db=database($dir.'/test.sqlite');
[$http,$id]=accept($db,$data,'test-ip',time());check($http===202 && preg_match('/^KCAP-R-\d{4}-\d{4,12}$/',$id)===1,'durable initial acceptance');
[$replay,$same]=accept($db,$data,'test-ip',time());check($replay===200 && $same===$id,'identical replay');
$changed=$data;$changed['message']='different';rejects(fn()=>accept($db,$changed,'test-ip',time()),409,'changed retry conflicts');
check((int)$db->query('SELECT count(*) FROM requests')->fetchColumn()===1,'one durable record');
$mail=message($db->query('SELECT * FROM requests')->fetch());check($mail[0]==='project@koreacentralasia.com' && $mail[3]['Reply-To']==='website-test@example.com','fixed recipient and reply-to');
check(str_contains(testPlain($mail),$id),'reference in body');
$calls=0;$transport=function(...$args)use(&$calls){$calls++;return true;};dispatch($db,$dir,$transport);dispatch($db,$dir,$transport);check($calls===1,'worker replay does not resend');
$next=$data;$next['idempotency_key']='b2b2b2b2-2222-4222-8222-222222222222';accept($db,$next,'test-ip',time());dispatch($db,$dir,fn(...$args)=>false);check($db->query('SELECT mail_state FROM requests ORDER BY seq DESC LIMIT 1')->fetchColumn()==='pending','refused send remains pending');
$db->exec('UPDATE requests SET retry_at=0');dispatch($db,$dir,$transport);check($calls===2,'refused send can recover');
$next['idempotency_key']='c3c3c3c3-3333-4333-8333-333333333333';accept($db,$next,'test-ip',time());$db->exec("UPDATE requests SET mail_state='dispatching' WHERE mail_state='pending'");dispatch($db,$dir,$transport);check($calls===2 && (int)$db->query("SELECT COUNT(*) FROM requests WHERE mail_state='review'")->fetchColumn()===1,'uncertain dispatch requires review');
for($i=0;$i<2;$i++){$next['idempotency_key']=sprintf('d4d4d4d4-4444-4444-8444-%012d',$i);accept($db,$next,'test-ip',time());}
$next['idempotency_key']='e5e5e5e5-5555-4555-8555-555555555555';rejects(fn()=>accept($db,$next,'test-ip',time()),429,'rate limit enforced');
check($db->query('PRAGMA integrity_check')->fetchColumn()==='ok','sqlite integrity');
file_put_contents(__DIR__.'/unit-results.json',json_encode(['passed'=>count($passed),'checks'=>$passed,'mail_sent'=>false],JSON_PRETTY_PRINT));echo json_encode(['passed'=>count($passed),'checks'=>$passed,'mail_sent'=>false]).PHP_EOL;
