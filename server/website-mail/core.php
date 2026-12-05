<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
require_once __DIR__.'/branded-mail.php';

final class Rejection extends \RuntimeException {
    public function __construct(public int $http, string $reason) { parent::__construct($reason); }
}
function reject(int $http, string $reason): never { throw new Rejection($http, $reason); }
function canonical(array $data): array {
    foreach ($data as &$value) if (is_array($value)) $value = canonical($value);
    ksort($data); return $data;
}
function validate(array $d, array $config): array {
    $common = ['schema_version','request_type','language','company_name','company_country','contact_name','contact_email','company_website','website','consent','idempotency_key'];
    $perKind = ['project_interest'=>['project_id','project_title','message'], 'showroom_offer'=>['offer_type','category','offer_name','offer_description','offer_url','buyer_email','buyer_contact_publication_consent'], 'business_landing'=>['service_mode','message'], 'contact'=>['topic','message']];
    $kind = $d['request_type'] ?? null;
    if (!is_string($kind) || !isset($perKind[$kind])) reject(422,'request_type');
    if (array_diff(array_keys($d), array_merge($common,$perKind[$kind]))) reject(422,'unknown_field');
    if (($d['schema_version']??null)!=='0.1' || !in_array($d['language']??null,['en','ko','ru'],true)) reject(422,'version_or_language');
    if (!is_string($d['idempotency_key']??null) || !preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/Di',$d['idempotency_key'])) reject(422,'idempotency_key');
    $consent=$d['consent']??null;
    if (!is_array($consent) || array_diff(array_keys($consent),['accepted','version']) || ($consent['accepted']??null)!==true || ($consent['version']??null)!==$config['consent_version']) reject(422,'consent');
    $limits=['company_name'=>200,'company_country'=>80,'contact_name'=>200,'contact_email'=>254,'company_website'=>500,'website'=>200,'project_id'=>32,'project_title'=>300,'message'=>$kind==='contact'?5000:2000,'offer_type'=>20,'category'=>40,'offer_name'=>200,'offer_description'=>2000,'offer_url'=>500,'buyer_email'=>254,'service_mode'=>20,'topic'=>20];
    foreach (array_merge(['company_name','company_country','contact_name','contact_email','company_website','website'],$perKind[$kind]) as $field) {
        if ($field==='buyer_contact_publication_consent') continue;
        $v=$d[$field]??'';
        if (!is_string($v) || !preg_match('//u',$v) || preg_match('/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/',$v)) reject(422,'fields');
        $v=trim($v);
        // Count UTF-16 code units, matching maxlength and String.length in the browser.
        preg_match_all('/./us',$v,$chars); $length=0;
        foreach ($chars[0] as $char) $length+=strlen($char)===4?2:1;
        if ($length>$limits[$field]) reject(422,'length');
        $d[$field]=$v;
    }
    if ($d['website']!=='') reject(422,'spam');
    $required=['company_name','contact_name','contact_email'];
    if ($kind!=='contact') $required[]='company_country';
    $required=array_merge($required,$kind==='showroom_offer'?['offer_type','category','offer_name','offer_description','offer_url']:['message']);
    foreach ($required as $field) if ($d[$field]==='') reject(422,'required');
    foreach (['contact_email','buyer_email'] as $field) if (($d[$field]??'')!=='' && (!filter_var($d[$field],FILTER_VALIDATE_EMAIL)||preg_match('/[\r\n]/',$d[$field]))) reject(422,'email');
    foreach (['company_website','offer_url'] as $field) if (($d[$field]??'')!=='') {
        $u=parse_url($d[$field]);
        if (!$u || !in_array(strtolower($u['scheme']??''),['http','https'],true)||empty($u['host'])||isset($u['user'])||isset($u['pass'])||preg_match('/\s/',$d[$field])) reject(422,'url');
    }
    if ($kind==='project_interest') {
        $titles=$config['projects'][$d['project_id']]??null;
        if (!$titles || $d['project_title']!==($titles[$d['language']]??null)) reject(422,'project');
    }
    if ($kind==='showroom_offer') {
        if (!in_array($d['offer_type'],['product','technology','service'],true)||!in_array($d['category'],['health','institutional','agri_food','industry','hospitality','energy','environment','transport_logistics','digital','other'],true)) reject(422,'offer');
        if (!is_bool($d['buyer_contact_publication_consent']??null)) reject(422,'publication_consent');
        if (($d['buyer_email']!=='')!==$d['buyer_contact_publication_consent']) reject(422,'publication_consent');
    }
    if ($kind==='business_landing' && !in_array($d['service_mode'],['membership','one_off'],true)) reject(422,'service');
    if ($kind==='contact' && !in_array($d['topic'],['general','project'],true)) reject(422,'topic');
    $d['idempotency_key']=strtolower($d['idempotency_key']);
    return canonical($d);
}
function database(string $file): \PDO {
    $db=new \PDO('sqlite:'.$file,null,null,[\PDO::ATTR_ERRMODE=>\PDO::ERRMODE_EXCEPTION,\PDO::ATTR_DEFAULT_FETCH_MODE=>\PDO::FETCH_ASSOC]);
    $db->exec('PRAGMA busy_timeout=5000; PRAGMA synchronous=FULL;');
    $db->exec("CREATE TABLE IF NOT EXISTS requests(seq INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT UNIQUE, idem TEXT UNIQUE NOT NULL, fingerprint TEXT NOT NULL, payload TEXT NOT NULL, created_at TEXT NOT NULL, mail_state TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0, retry_at INTEGER NOT NULL DEFAULT 0, last_error TEXT, submitted_at TEXT); CREATE TABLE IF NOT EXISTS rates(ip TEXT NOT NULL, at INTEGER NOT NULL); CREATE INDEX IF NOT EXISTS rate_time ON rates(ip,at);");
    return $db;
}
function accept(\PDO $db,array $d,string $ipHash,int $now): array {
    $json=json_encode($d,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR); $fingerprint=hash('sha256',$json);
    $db->exec('BEGIN IMMEDIATE');
    try {
        $q=$db->prepare('SELECT request_id,fingerprint FROM requests WHERE idem=?');$q->execute([$d['idempotency_key']]);$old=$q->fetch();
        if ($old) {
            if (!hash_equals($old['fingerprint'],$fingerprint)) reject(409,'conflict');
            $db->exec('COMMIT');return [200,$old['request_id']];
        }
        $db->prepare('DELETE FROM rates WHERE at<?')->execute([$now-86400]);
        $q=$db->prepare('SELECT COUNT(*) FROM rates WHERE ip=? AND at>?');$q->execute([$ipHash,$now-600]);
        if ((int)$q->fetchColumn()>=5) reject(429,'rate');
        $q=$db->prepare('SELECT COUNT(*) FROM rates WHERE ip=?');$q->execute([$ipHash]);
        if ((int)$q->fetchColumn()>=30 || (int)$db->query('SELECT COUNT(*) FROM rates')->fetchColumn()>=500) reject(429,'rate');
        $db->prepare('INSERT INTO rates(ip,at) VALUES(?,?)')->execute([$ipHash,$now]);
        $db->prepare('INSERT INTO requests(idem,fingerprint,payload,created_at) VALUES(?,?,?,?)')->execute([$d['idempotency_key'],$fingerprint,$json,gmdate('c',$now)]);
        $seq=(int)$db->lastInsertId();
        // Separate the public range from the previously issued synthetic pilot references.
        $id='KCAP-R-'.gmdate('Y',$now).'-'.(1000000+$seq);
        $db->prepare('UPDATE requests SET request_id=? WHERE seq=?')->execute([$id,$seq]);
        $db->exec('COMMIT');return [202,$id];
    } catch (\Throwable $e) { $db->exec('ROLLBACK');throw $e; }
}
function message(array $row): array {
    $d=json_decode($row['payload'],true,32,JSON_THROW_ON_ERROR);$kind=$d['request_type'];
    $page=$kind==='project_interest'?'projects/'.strtolower($d['project_id']).'/':(['showroom_offer'=>'showroom/','business_landing'=>'business-landing/','contact'=>'contact/'][$kind]);
    $lines=['New KCAP website enquiry','Reference: '.$row['request_id'],'Type: '.$kind,'Language: '.$d['language'],'Received UTC: '.$row['created_at'],'Page: https://www.koreacentralasia.com/'.$d['language'].'/'.$page,''];
    foreach ($d as $key=>$value) if (!in_array($key,['website','idempotency_key','schema_version','request_type','language'],true)) $lines[]=$key.': '.(is_array($value)?json_encode($value,JSON_UNESCAPED_UNICODE): (is_bool($value)?($value?'Yes':'No'):$value));
    $headers=['From'=>'KCAP Website <project@koreacentralasia.com>','Reply-To'=>$d['contact_email'],'MIME-Version'=>'1.0','Content-Type'=>'text/plain; charset=UTF-8','Content-Transfer-Encoding'=>'base64','Auto-Submitted'=>'auto-generated','X-Auto-Response-Suppress'=>'All','Precedence'=>'bulk','Message-ID'=>'<'.$row['request_id'].'@forms.koreacentralasia.com>','X-KCAP-Request-ID'=>$row['request_id']];
    return brandMessage(['project@koreacentralasia.com','['.$row['request_id'].'] KCAP '.$kind,chunk_split(base64_encode(implode("\r\n",$lines)),76,"\r\n"),$headers], $row, false);
}
function dispatch(\PDO $db,string $directory,?callable $transport=null): array {
    $lock=fopen($directory.'/dispatch.lock','c'); if (!$lock||!flock($lock,LOCK_EX|LOCK_NB)) return ['state'=>'busy'];
    try {
        // An interrupted send is reviewed instead of blindly sending the same message twice.
        $db->exec("UPDATE requests SET mail_state='review',last_error='interrupted_dispatch' WHERE mail_state='dispatching'");
        $q=$db->prepare("SELECT * FROM requests WHERE mail_state='pending' AND retry_at<=? ORDER BY seq LIMIT 5");$q->execute([time()]);$rows=$q->fetchAll();$sent=0;
        foreach ($rows as $row) {
            $db->prepare("UPDATE requests SET mail_state='dispatching',attempts=attempts+1 WHERE seq=?")->execute([$row['seq']]);
            $args=message($row);
            try { $ok=$transport?$transport(...$args):mail(...[...$args,'-fproject@koreacentralasia.com']); }
            catch (\Throwable $e) { $db->prepare("UPDATE requests SET mail_state='review',last_error='transport_exception' WHERE seq=?")->execute([$row['seq']]);continue; }
            if ($ok===true) { $db->prepare("UPDATE requests SET mail_state='submitted',submitted_at=?,last_error=NULL WHERE seq=?")->execute([gmdate('c'),$row['seq']]);$sent++; }
            else $db->prepare("UPDATE requests SET mail_state=?,retry_at=?,last_error='transport_refused' WHERE seq=?")->execute([$row['attempts']>=4?'review':'pending',time()+300,$row['seq']]);
        }
        return ['state'=>'completed','submitted'=>$sent,'pending'=>(int)$db->query("SELECT COUNT(*) FROM requests WHERE mail_state='pending'")->fetchColumn(),'review'=>(int)$db->query("SELECT COUNT(*) FROM requests WHERE mail_state='review'")->fetchColumn(),'checked_at'=>gmdate('c')];
    } finally {flock($lock,LOCK_UN);fclose($lock);}
}
