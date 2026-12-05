<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
require __DIR__.'/core.php';require __DIR__.'/acknowledgements.php';
function parts(array $args):array {preg_match_all('/Content-Transfer-Encoding: base64\r\n(?:[^\r\n]+\r\n)*\r\n([A-Za-z0-9+\/=\r\n]+?)(?=--kcap_)/',$args[2],$m);return array_map(fn($s)=>base64_decode(preg_replace('/\s/','',$s),true),$m[1]);}
function check(bool $b,string $m):void{if(!$b)throw new \RuntimeException($m);}
$count=0;
foreach(['en','ko','ru'] as $lang)foreach(['project_interest','showroom_offer','business_landing','contact'] as $kind){
 $d=['language'=>$lang,'request_type'=>$kind,'contact_email'=>'synthetic@unit.example.edu','company_name'=>'QA & Company','contact_name'=>'Synthetic','project_id'=>'KCAP-KG-001','message'=>'PRIVATE <script>alert(1)</script> & text'];
 $row=['request_id'=>'KCAP-R-2026-1999999','created_at'=>'2026-12-05T00:00:00Z','payload'=>json_encode($d)];
 foreach([false,true] as $customer){
  $a=$customer?acknowledgementMessage($row):message($row);$p=parts($a);
  check(count($p)===3,'MIME has plain, HTML and logo');check(str_starts_with($p[2],"\x89PNG"),'embedded PNG');
  check(str_contains($p[0],$row['request_id'])&&str_contains($p[1],$row['request_id']),'same reference in both parts');
  check(str_contains($p[1],'cid:kcap-logo')&&str_contains($p[1],'lang="'.$lang.'"'),'logo and locale');
  check(!str_contains($p[1],'<script>'),'HTML escaped');check(!isset($a[3]['Content-Transfer-Encoding']),'multipart not globally base64');
  check($a[0]===($customer?$d['contact_email']:'project@koreacentralasia.com'),'recipient preserved');
  check($a[3]['Reply-To']===($customer?'project@koreacentralasia.com':$d['contact_email']),'reply preserved');
  if($customer)check(!str_contains($p[0],'PRIVATE')&&!str_contains($p[1],'PRIVATE'),'customer copy contains no submitted private content');
  file_put_contents(__DIR__.'/preview-'.($customer?'customer':'team').'-'.$lang.'.html',$p[1]);
  $count++;
 }
}
echo json_encode(['combinations_passed'=>$count,'mail_sent'=>false,'mime'=>'plain + HTML + embedded PNG','recipients_and_reply_headers'=>'preserved']).PHP_EOL;
