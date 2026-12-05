<?php
declare(strict_types=1);
namespace KcapWebsiteMail;

function brandedHtml(string $plain, array $row, bool $customer): string {
    $data=json_decode($row['payload'],true,32,JSON_THROW_ON_ERROR);
    $language=in_array($data['language']??'',['en','ru','ko'],true)?$data['language']:'en';
    $kind=$data['request_type']??'contact';
    [$module,$accent,$tint]=match($kind){
        'project_interest'=>['Projects','#9a5a46','#f5ebe7'],
        'showroom_offer'=>['Showroom','#006f75','#e8f3f1'],
        'business_landing'=>['Business Landing','#53658d','#edf0f8'],
        default=>['KCAP','#006f75','#e8f3f1']
    };
    $copy=[
        'en'=>['Enquiry received','New website enquiry','Your reference','Korea–Central Asia Business Platform','Automated enquiry confirmation','Website enquiry notification'],
        'ru'=>['Ваш запрос принят','Новая заявка с сайта','Номер обращения','Бизнес-платформа Корея — Центральная Азия','Автоматическое подтверждение получения обращения','Уведомление о заявке с сайта'],
        'ko'=>['문의가 접수되었습니다','새 웹사이트 문의','접수 번호','한국–중앙아시아 비즈니스 플랫폼','문의 접수 자동 확인 메일','웹사이트 문의 알림']
    ][$language];
    $e=fn(string $s):string=>htmlspecialchars($s,ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8');
    $title=$copy[$customer?0:1];$reference=$e($row['request_id']);
    $content=nl2br($e($plain),false);
    // All visitor-controlled content is escaped. No scripts, remote fonts or tracking images.
    return '<!doctype html><html lang="'.$language.'"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'.$e($title).'</title></head><body style="margin:0;padding:0;background:#edf3f2;color:#0b3154;font-family:Arial,Helvetica,sans-serif"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#edf3f2"><tr><td align="center" style="padding:24px 12px"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:640px;background:#ffffff;border:1px solid #d6e0e2"><tr><td style="padding:28px 28px 22px;border-bottom:4px solid '.$accent.';background:#ffffff"><img src="cid:kcap-logo" width="180" height="41" alt="KCAP — Business Gateway Platform" style="display:block;width:180px;height:41px;border:0"><p style="margin:16px 0 0;font-size:13px;line-height:1.6;color:#4e6676">'.$e($copy[3]).'</p></td></tr><tr><td style="padding:26px 28px 18px"><p style="margin:0 0 10px;color:'.$accent.';font-size:13px;letter-spacing:1px">'.$e($module).'</p><h1 style="margin:0;font-size:26px;line-height:1.3;font-weight:600;color:#0b3154">'.$e($title).'</h1></td></tr><tr><td style="padding:0 28px 22px"><table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:'.$tint.';border-left:3px solid '.$accent.'"><tr><td style="padding:16px 18px"><p style="margin:0 0 5px;font-size:13px;color:#4e6676">'.$e($copy[2]).'</p><p style="margin:0;font-size:20px;line-height:1.5;font-weight:bold;color:#0b3154;word-break:break-word">'.$reference.'</p></td></tr></table></td></tr><tr><td style="padding:0 28px 28px;font-size:16px;line-height:1.75;color:#334e60;overflow-wrap:anywhere;word-break:break-word">'.$content.'</td></tr><tr><td style="padding:20px 28px;border-top:1px solid #d6e0e2;background:#f7f9f9;font-size:13px;line-height:1.8;color:#4e6676"><strong style="color:#0b3154">KCAP</strong><br><a href="mailto:project@koreacentralasia.com" style="color:#006f75">project@koreacentralasia.com</a><br><a href="https://www.koreacentralasia.com/" style="color:#006f75">koreacentralasia.com</a><p style="margin:12px 0 0;font-size:12px">'.$e($copy[$customer?4:5]).'</p></td></tr></table></td></tr></table></body></html>';
}

function brandMessage(array $args,array $row,bool $customer): array {
    $plain=base64_decode($args[2],true);
    if($plain===false)throw new \RuntimeException('invalid_plain_mail');
    $logo=file_get_contents(__DIR__.'/kcap-email-logo.png');
    if($logo===false)throw new \RuntimeException('missing_mail_logo');
    $related='kcap_related_'.bin2hex(random_bytes(16));$alternative='kcap_alt_'.bin2hex(random_bytes(16));
    $encode=fn(string $s):string=>chunk_split(base64_encode($s),76,"\r\n");
    $args[3]['Content-Type']='multipart/related; boundary="'.$related.'"';
    unset($args[3]['Content-Transfer-Encoding']);
    $args[2]='--'.$related."\r\nContent-Type: multipart/alternative; boundary=\"".$alternative."\"\r\n\r\n";
    foreach(['text/plain'=>$plain,'text/html'=>brandedHtml($plain,$row,$customer)] as $type=>$body){
        $args[2].='--'.$alternative."\r\nContent-Type: ".$type."; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n".$encode($body);
    }
    $args[2].='--'.$alternative."--\r\n\r\n--".$related."\r\nContent-Type: image/png; name=\"kcap-logo.png\"\r\nContent-Transfer-Encoding: base64\r\nContent-ID: <kcap-logo>\r\nContent-Disposition: inline; filename=\"kcap-logo.png\"\r\n\r\n".$encode($logo).'--'.$related."--\r\n";
    return $args;
}
