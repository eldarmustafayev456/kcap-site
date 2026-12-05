<?php
declare(strict_types=1);
namespace KcapWebsiteMail;
require_once __DIR__.'/branded-mail.php';
require_once __DIR__.'/mime-archive.php';

function acknowledgementRecipient(string $email): bool {
    if (!filter_var($email,FILTER_VALIDATE_EMAIL) || preg_match('/[\r\n]/',$email)) return false;
    [$local,$domain]=explode('@',strtolower($email),2);
    if ($domain==='koreacentralasia.com' || in_array($domain,['example.com','example.net','example.org'],true)) return false;
    if (preg_match('/(?:^|\.)(?:invalid|test|localhost|example)$/',$domain)) return false;
    return !preg_match('/^(?:mailer-daemon|postmaster|no-?reply)(?:[+._-]|$)/',$local);
}

function acknowledgementMessage(array $request): array {
    $d=json_decode($request['payload'],true,32,JSON_THROW_ON_ERROR);
    $id=$request['request_id'];
    if (!preg_match('/^KCAP-R-[0-9]{4}-[0-9]{4,12}$/D',$id) || !acknowledgementRecipient($d['contact_email']??'')) throw new \RuntimeException('unsafe_acknowledgement');
    $bodies=[
        'ru'=>"Здравствуйте!\n\nСпасибо за обращение в KCAP. Ваш запрос получен и зарегистрирован под номером {$id}.\n\nНаши специалисты рассмотрят обращение и свяжутся с вами в ближайшее время. Если вы хотите что-то добавить, ответьте на это письмо, сохранив номер обращения в теме.\n\nС уважением,\nКоманда KCAP\nproject@koreacentralasia.com\n\nАвтоматическое подтверждение получения обращения.",
        'en'=>"Hello,\n\nThank you for contacting KCAP. We have received your enquiry and registered it under reference {$id}.\n\nOur team will review your enquiry and get in touch with you shortly. If you would like to add anything, please reply to this email and keep the reference number in the subject.\n\nBest regards,\nThe KCAP Team\nproject@koreacentralasia.com\n\nThis is an automated confirmation that we have received your enquiry.",
        'ko'=>"안녕하세요.\n\nKCAP에 문의해 주셔서 감사합니다. 문의가 정상적으로 접수되었으며 접수 번호는 {$id}입니다.\n\n담당자가 내용을 검토한 후 빠른 시일 내에 연락드리겠습니다. 추가로 전달하실 내용이 있으면 제목의 접수 번호를 유지한 채 이 메일에 회신해 주세요.\n\n감사합니다.\nKCAP 팀\nproject@koreacentralasia.com\n\n이 메일은 문의 접수를 확인하는 자동 안내입니다."
    ];
    $body=$bodies[$d['language']??'']??$bodies['en'];
    $headers=['From'=>'KCAP <project@koreacentralasia.com>','Reply-To'=>'project@koreacentralasia.com','MIME-Version'=>'1.0','Content-Type'=>'text/plain; charset=UTF-8','Content-Transfer-Encoding'=>'base64','Auto-Submitted'=>'auto-replied','X-Auto-Response-Suppress'=>'All','Precedence'=>'bulk','Message-ID'=>'<ack-'.$id.'@forms.koreacentralasia.com>','X-KCAP-Request-ID'=>$id];
    // All shell parameters are fixed. The empty envelope sender prevents bounce loops.
    return brandMessage([$d['contact_email'],'['.$id.'] KCAP - Enquiry received',chunk_split(base64_encode(str_replace("\n","\r\n",$body)),76,"\r\n"),$headers,'-f<>'], $request, true);
}

function dispatchAcknowledgements(\PDO $db,string $directory,array $config,?callable $transport=null): array {
    $settings=$config['acknowledgements']??[];
    if (empty($settings['enabled'])) return ['state'=>'disabled'];
    if (!isset($settings['after_request_seq']) || !is_int($settings['after_request_seq']) || $settings['after_request_seq']<0) throw new \RuntimeException('acknowledgement_cutoff_required');
    $lock=fopen($directory.'/ack-dispatch.lock','c');
    if (!$lock || !flock($lock,LOCK_EX|LOCK_NB)) {if($lock)fclose($lock);return ['state'=>'busy'];}
    try {
        $db->exec("CREATE TABLE IF NOT EXISTS acknowledgements(request_seq INTEGER PRIMARY KEY,recipient TEXT NOT NULL,queued_at INTEGER NOT NULL,mail_state TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,retry_at INTEGER NOT NULL DEFAULT 0,last_error TEXT,submitted_at TEXT); CREATE INDEX IF NOT EXISTS ack_recipient_time ON acknowledgements(recipient,queued_at);");
        $db->exec("UPDATE acknowledgements SET mail_state='review',last_error='interrupted_dispatch' WHERE mail_state='dispatching'");
        $q=$db->prepare('SELECT r.* FROM requests r LEFT JOIN acknowledgements a ON a.request_seq=r.seq WHERE r.seq>? AND a.request_seq IS NULL ORDER BY r.seq LIMIT 100');$q->execute([$settings['after_request_seq']]);
        foreach ($q->fetchAll() as $row) {
            $d=json_decode($row['payload'],true,32,JSON_THROW_ON_ERROR);$email=$d['contact_email']??'';$safe=is_string($email)&&acknowledgementRecipient($email);
            $db->prepare('INSERT OR IGNORE INTO acknowledgements(request_seq,recipient,queued_at,mail_state,last_error) VALUES(?,?,?,?,?)')->execute([$row['seq'],is_string($email)?strtolower($email):'',time(),$safe?'pending':'suppressed',$safe?null:'unsafe_or_internal_recipient']);
        }
        $q=$db->prepare("SELECT r.*,a.attempts AS ack_attempts FROM acknowledgements a JOIN requests r ON r.seq=a.request_seq WHERE a.mail_state='pending' AND a.retry_at<=? ORDER BY r.seq LIMIT 10");$q->execute([time()]);$submitted=0;
        foreach ($q->fetchAll() as $row) {
            $args=acknowledgementMessage($row);$email=strtolower($args[0]);
            $count=$db->prepare("SELECT COUNT(*) FROM acknowledgements WHERE recipient=? AND request_seq<>? AND queued_at>? AND mail_state IN ('dispatching','submitted','review')");
            $count->execute([$email,$row['seq'],time()-600]);$recent=(int)$count->fetchColumn();$count->execute([$email,$row['seq'],time()-86400]);$daily=(int)$count->fetchColumn();
            if ($recent>=3 || $daily>=10) {$db->prepare("UPDATE acknowledgements SET mail_state='suppressed',last_error='recipient_rate_limit' WHERE request_seq=?")->execute([$row['seq']]);continue;}
            $db->prepare("UPDATE acknowledgements SET mail_state='dispatching',attempts=attempts+1 WHERE request_seq=?")->execute([$row['seq']]);
            try {$args=archiveAcknowledgement($directory,$row['request_id'],$args);$ok=$transport?$transport(...$args):mail(...$args);}
            catch(\Throwable $e) {$db->prepare("UPDATE acknowledgements SET mail_state='review',last_error='transport_exception' WHERE request_seq=?")->execute([$row['seq']]);continue;}
            if ($ok===true) {$db->prepare("UPDATE acknowledgements SET mail_state='submitted',submitted_at=?,last_error=NULL WHERE request_seq=?")->execute([gmdate('c'),$row['seq']]);$submitted++;}
            else $db->prepare("UPDATE acknowledgements SET mail_state=?,retry_at=?,last_error='transport_refused' WHERE request_seq=?")->execute([$row['ack_attempts']>=4?'review':'pending',time()+60,$row['seq']]);
        }
        $result=['state'=>'completed','submitted'=>$submitted,'checked_at'=>gmdate('c')];
        foreach(['pending','review','suppressed'] as $state) $result[$state]=(int)$db->query("SELECT COUNT(*) FROM acknowledgements WHERE mail_state='{$state}'")->fetchColumn();
        return $result;
    } finally {flock($lock,LOCK_UN);fclose($lock);}
}

