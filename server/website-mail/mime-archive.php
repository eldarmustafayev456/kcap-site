<?php
declare(strict_types=1);
namespace KcapWebsiteMail;

/** Preserve exactly the prepared MIME across refused-send retries. No network calls. */
function archiveAcknowledgement(string $directory,string $requestId,array $args): array {
    if (!preg_match('/^KCAP-R-[0-9]{4}-[0-9]{4,12}$/D',$requestId)) throw new \RuntimeException('archive_identity');
    $folder=$directory.'/mail-archive';
    if (!is_dir($folder) && !mkdir($folder,0700,true) && !is_dir($folder)) throw new \RuntimeException('archive_directory');
    $stem=$folder.'/ack-'.$requestId;
    if (is_file($stem.'.json')) {
        $saved=json_decode((string)file_get_contents($stem.'.json'),true,32,JSON_THROW_ON_ERROR);
        if ($saved[0]!==$args[0] || $saved[1]!==$args[1] || $saved[3]['Message-ID']!==$args[3]['Message-ID']) throw new \RuntimeException('archive_conflict');
        $args=$saved;
    } else {
        $args[3]['Date']=gmdate('D, d M Y H:i:s').' +0000';
        $temporary=$stem.'.json.new';
        if (file_put_contents($temporary,json_encode($args,JSON_THROW_ON_ERROR))===false || !rename($temporary,$stem.'.json')) throw new \RuntimeException('archive_write');
        chmod($stem.'.json',0600);
    }
    if (!is_file($stem.'.eml')) {
        $raw='To: '.$args[0]."\r\n".'Subject: '.$args[1]."\r\n";
        foreach($args[3] as $name=>$value) $raw.=$name.': '.$value."\r\n";
        $raw.="\r\n".$args[2];
        if(file_put_contents($stem.'.eml.new',$raw)===false || !rename($stem.'.eml.new',$stem.'.eml')) throw new \RuntimeException('archive_write');
        chmod($stem.'.eml',0600);
    }
    return $args;
}
