"""KCAP Operations Digest v0.1; one fresh snapshot and the shared generator."""
import argparse
import datetime as dt
import fcntl
import hashlib
import html
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import uuid
from email.message import EmailMessage
from email.policy import SMTP
from reporting import SnapshotSource, ReportError, migrate, iso, TZ
from generator import Generator
from store import Ledger, MAILBOX, utc, dumps
from notion_sync import Notion

DASHBOARD='https://app.notion.com/p/42d33ca5542e81c9bdefefd5f8867480'
ACTIVITY=['New Requests','Automatic Confirmations Sent','Outgoing Client Communications','Incoming Client Communications',
          'Requests Accepted for Processing','Requests Closed']
PORTFOLIO=['New','In Progress','Awaiting Response','Closed']


def metrics(snapshot,start,end):
    begin,finish=iso(start),iso(end)
    if finish<=begin:raise ReportError('invalid_reporting_period')
    activity={name:set() for name in ACTIVITY}
    mapping={'New Request':ACTIVITY[0],'Automatic Confirmation Sent':ACTIVITY[1],
             'Outgoing Client Communication':ACTIVITY[2],'Incoming Client Communication':ACTIVITY[3]}
    for e in snapshot['events']:
        if not begin<=iso(e['occurred_at'])<finish:continue
        if e['event_type'] in mapping:
            activity[mapping[e['event_type']]].add(e['request_id'] if e['event_type']=='New Request' else e['event_id'])
        elif e['event_type']=='Status Changed' and not e['source_key'].startswith('status-standardization-'):
            status=json.loads(e['payload']).get('to')
            if status=='In Progress':activity[ACTIVITY[4]].add(e['request_id'])
            if status=='Closed':activity[ACTIVITY[5]].add(e['request_id'])
    portfolio={name:0 for name in PORTFOLIO}
    attention={'Unprocessed requests':0,'Active requests without an assigned owner':0,
               'Active requests without a next action or deadline':0,'Overdue actions':0,'Data synchronization issues':0}
    now=iso(snapshot['snapshot_at'])
    for r in snapshot['requests']:
        state=r['operational'];portfolio[state['status']]+=1
        if state['status']=='New':attention['Unprocessed requests']+=1
        if state['sync'] not in {'Synced'}:attention['Data synchronization issues']+=1
        if state['status']=='Closed':continue
        if not state['owner']:attention['Active requests without an assigned owner']+=1
        due=(state['due'] or {}).get('end') or (state['due'] or {}).get('start')
        if not state['next_action'] or not due:attention['Active requests without a next action or deadline']+=1
        if due:
            deadline=dt.datetime.combine(dt.date.fromisoformat(due),dt.time.max,tzinfo=TZ).astimezone(dt.timezone.utc) if len(due)==10 else iso(due)
            if deadline<now:attention['Overdue actions']+=1
    if snapshot['open_reviews']:attention['Unmatched communications awaiting manual review']=len(snapshot['open_reviews'])
    from reporting import CHANNELS
    by_direction = dict.fromkeys(CHANNELS.values(), 0)
    for request in snapshot['requests']:
        if request['request_id'] in activity['New Requests']:
            direction = CHANNELS.get(request['data'].get('request_type'))
            if direction is None:
                raise ReportError('unknown_request_direction')
            by_direction[direction] += 1
    if sum(by_direction.values()) != len(activity['New Requests']):
        raise ReportError('new_request_inventory_incomplete')
    return {'new_by_direction':by_direction,'activity':{key:len(value) for key,value in activity.items()},'portfolio':portfolio,'attention':attention}


def recipients(config,mode):
    values=config.get('digest',{}).get('test_recipients' if mode=='test' else 'production_recipients',[])
    if not values:raise ReportError('digest_recipients_not_approved')
    result=[]
    for item in values:
        email=item.get('email','')
        if not item.get('can_receive_client_register') or not item.get('approved_at'):
            raise ReportError('digest_recipient_rights_missing')
        if mode=='production' and item.get('test_only'):
            raise ReportError('digest_recipient_test_only')
        if not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}",email):
            raise ReportError('digest_recipient_invalid')
        if email.casefold() in {e.casefold() for e in result}:raise ReportError('digest_recipient_duplicate')
        result.append(email)
    if len(result)>20:raise ReportError('digest_recipient_limit')
    return result


def compose(config,snapshot,data,start,end,report,run_id,to):
    label=lambda value:iso(value).astimezone(TZ).strftime('%Y-%m-%d %H:%M')
    test=snapshot['mode']=='test';period=label(start)+' — '+label(end)+' (Asia/Tashkent)'
    lines=['TEST — synthetic operational data only.' if test else 'KCAP Operations Digest','Reporting period: '+period,
           'Portfolio as of: '+label(snapshot['snapshot_at'])+' (Asia/Tashkent)','', 'Activity during the period']
    lines.extend(k+': '+str(v) for k,v in data['activity'].items());lines.extend(['','Current Portfolio'])
    lines.extend(k+': '+str(v) for k,v in data['portfolio'].items());lines.extend(['','Requires Attention'])
    issues={k:v for k,v in data['attention'].items() if v}
    lines.extend([k+': '+str(v) for k,v in issues.items()] or ['No outstanding issues.'])
    lines.extend(['','Attachment: '+report['filename'],'Operations Dashboard: '+DASHBOARD,
                  'This register is an operational snapshot and does not replace database backups.'])
    plain='\n'.join(lines)+'\n'
    esc=html.escape
    def table(values):
        return '<table role="presentation" width="100%" cellspacing="0" cellpadding="0">'+''.join(
            '<tr><td style="padding:8px 0;border-bottom:1px solid #e4ecee">'+esc(k)+'</td><td align="right" style="padding:8px 0;border-bottom:1px solid #e4ecee;color:#0b3154;font-weight:bold">'+str(v)+'</td></tr>' for k,v in values.items())+'</table>'
    content='<!doctype html><html lang="en"><body style="margin:0;background:#edf3f2;font-family:Arial,Helvetica,sans-serif;color:#334e60"><table role="presentation" width="100%"><tr><td align="center" style="padding:24px 12px"><table role="presentation" width="640" style="max-width:640px;width:100%;background:#fff;border:1px solid #d6e0e2" cellspacing="0" cellpadding="0"><tr><td style="padding:28px;border-bottom:4px solid #006f75"><img src="cid:kcap-logo" width="180" height="41" alt="KCAP — Business Gateway Platform" style="display:block;border:0"><p style="color:#4e6676;font-size:13px">Korea–Central Asia Business Platform</p></td></tr><tr><td style="padding:24px 28px"><p style="color:#006f75;font-size:13px">'+('TEST — synthetic data' if test else 'Operations')+'</p><h1 style="font-size:26px;color:#0b3154">KCAP Operations Digest</h1><p style="font-size:13px">Reporting period: '+esc(period)+'</p><p style="font-size:13px">Portfolio as of: '+esc(label(snapshot['snapshot_at']))+' (Asia/Tashkent)</p><h2 style="font-size:18px;color:#0b3154">Activity during the period</h2>'+table(data['activity'])+'<h2 style="font-size:18px;color:#0b3154">Current Portfolio</h2>'+table(data['portfolio'])+'<h2 style="font-size:18px;color:#0b3154">Requires Attention</h2>'+(table(issues) if issues else '<p>No outstanding issues.</p>')+'<p style="font-size:13px">Attachment: '+esc(report['filename'])+'</p><p><a href="'+DASHBOARD+'" style="color:#006f75">Open Operations Dashboard</a></p></td></tr><tr><td style="padding:20px 28px;background:#f7f9f9;border-top:1px solid #d6e0e2;font-size:13px"><strong>KCAP</strong><br><a href="mailto:'+MAILBOX+'" style="color:#006f75">'+MAILBOX+'</a><p>Operational snapshot. Database backups remain separate.</p></td></tr></table></td></tr></table></body></html>'
    m=EmailMessage(policy=SMTP);m['From']='KCAP <'+MAILBOX+'>';m['To']=', '.join(to);m['Reply-To']=MAILBOX
    m['Subject']=('[TEST] ' if test else '')+'KCAP Operations Digest | '+iso(end).astimezone(TZ).strftime('%Y-%m-%d')
    m['Message-ID']='<digest-'+run_id+'@forms.koreacentralasia.com>';m['Date']=dt.datetime.now(dt.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
    m['Auto-Submitted']='auto-generated';m['X-Auto-Response-Suppress']='All';m['Precedence']='bulk'
    m.set_content(plain,charset='utf-8');m.add_alternative(content,subtype='html',charset='utf-8')
    logo=pathlib.Path(config['mail_logo_path']).read_bytes()
    if not logo.startswith(b'\x89PNG'):raise ReportError('digest_logo_invalid')
    m.get_payload()[-1].add_related(logo,maintype='image',subtype='png',cid='<kcap-logo>',disposition='inline',filename='kcap-logo.png')
    book=pathlib.Path(report['path']).read_bytes()
    if hashlib.sha256(book).hexdigest()!=report['sha256']:raise ReportError('digest_attachment_integrity_failed')
    m.add_attachment(book,maintype='application',subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet',filename=report['filename'])
    return m.as_bytes()


class Digest:
    def __init__(self,config,notion,transport=None):self.config,self.notion,self.transport=config,notion,transport

    def run(self,mode,start,end):
        if mode not in {'test','production'}:raise ReportError('invalid_mode')
        if mode=='production' and not self.config.get('digest',{}).get('production_enabled'):
            raise ReportError('production_digest_disabled')
        begin,finish=iso(start),iso(end)
        if finish<=begin:raise ReportError('invalid_reporting_period')
        start,end=begin.isoformat(),finish.isoformat()
        to=recipients(self.config,mode)
        if not (pathlib.Path(self.config['state_directory'])/'operations.sqlite').is_file():
            raise ReportError('server_database_unavailable')
        ledger=Ledger(self.config['state_directory']);migrate(ledger.db)
        directory=ledger.directory
        with (directory/'digest.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise ReportError('digest_busy') from None
            old=ledger.db.execute('SELECT * FROM digest_runs WHERE mode=? AND period_start=? AND period_end=?',(mode,start,end)).fetchone()
            attempt=1
            if old:
                identifier=old['run_id'];previous=json.loads(old['result'] or '{}')
                if previous.get('recipients') and previous['recipients']!=to:raise ReportError('digest_recipient_set_changed')
                if old['state'] in {'submitted','review','dispatching'}:
                    if old['state']=='dispatching':
                        with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='review',error='interrupted_dispatch' WHERE run_id=?",(identifier,))
                    ledger.db.close()
                    return {'ok':old['state']=='submitted','duplicate_run':True,'state':'review' if old['state']=='dispatching' else old['state'],
                            'run_id':identifier,'mail_submitted':False,'previous':previous}
                attempt=int(previous.get('attempt',1))+1
                with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='collecting',error=NULL WHERE run_id=?",(identifier,))
            else:
                identifier=str(uuid.uuid4())
                with ledger.transaction():ledger.db.execute('INSERT INTO digest_runs VALUES(?,?,?,?,?,?,?,?)',
                    (identifier,mode,start,end,'collecting',utc(),dumps({'recipients':to,'attempt':1}),None))
            dispatch_started=False
            try:
                snapshot=SnapshotSource(self.config,self.notion).collect(mode);data=metrics(snapshot,start,end)
                report=Generator(self.config,self.notion).generate(mode,'digest:'+identifier+':'+str(attempt),{'source':'operations-digest'},snapshot=snapshot)
                raw=compose(self.config,snapshot,data,start,end,report,identifier,to);digest=ledger.blob(raw)
                record={'run_id':identifier,'mode':mode,'period_start':start,'period_end':end,'snapshot_at':snapshot['snapshot_at'],
                        'recipients':to,'metrics':data,'register':report,'raw_hash':digest,'attempt':attempt}
                with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='dispatching',result=? WHERE run_id=?",(dumps(record),identifier))
                dispatch_started=True
                try:
                    if self.transport:accepted=self.transport(to,raw)
                    else:accepted=subprocess.run(['/usr/sbin/sendmail','-oi','-f',MAILBOX,'--']+to,input=raw,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30).returncode==0
                except Exception:
                    with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='review',error='uncertain_transport' WHERE run_id=?",(identifier,))
                    return {'ok':False,'run_id':identifier,'state':'review','error':'uncertain_transport','mail_submitted':False}
                if not accepted:
                    # A multi-recipient sendmail refusal can include partial acceptance.
                    with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='review',error='transport_refused_needs_review' WHERE run_id=?",(identifier,))
                    return {'ok':False,'run_id':identifier,'state':'review','error':'transport_refused_needs_review','mail_submitted':False}
                record['submitted_at']=utc()
                with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state='submitted',result=? WHERE run_id=?",(dumps(record),identifier))
                return dict(record,ok=True,state='submitted',mail_submitted=True)
            except Exception as error:
                code=str(error) if isinstance(error,ReportError) else 'digest_generation_failed'
                state='review' if dispatch_started else 'failed'
                if dispatch_started:code='uncertain_dispatch_record'
                with ledger.transaction():ledger.db.execute("UPDATE digest_runs SET state=?,error=? WHERE run_id=?",(state,code,identifier))
                return {'ok':False,'run_id':identifier,'state':state,'error':code,'mail_submitted':False,'file':None}
            finally:ledger.db.close()


def scheduled(config,notion,now=None):
    settings=config.get('digest',{})
    if not settings.get('production_enabled'):return {'state':'disabled'}
    if not settings.get('first_report_date'):raise ReportError('digest_first_date_not_set')
    now=now or dt.datetime.now(TZ)
    end=dt.datetime.combine(dt.date.fromisoformat(settings['first_report_date']),dt.time(9),tzinfo=TZ)
    # Catch up one due three-calendar-day period per invocation. UTC cron and
    # host timezone do not alter the agreed 09:00 Asia/Tashkent schedule.
    database=pathlib.Path(config['state_directory'])/'operations.sqlite'
    if not database.is_file():raise ReportError('server_database_unavailable')
    db=sqlite3.connect(str(database))
    while end<=now:
        start=end-dt.timedelta(days=3)
        done=db.execute("SELECT state FROM digest_runs WHERE mode='production' AND period_start=? AND period_end=?",(start.astimezone(dt.timezone.utc).isoformat(),end.astimezone(dt.timezone.utc).isoformat())).fetchone()
        if not done or done[0] not in {'submitted','review','dispatching'}:
            db.close();return Digest(config,notion).run('production',start.isoformat(),end.isoformat())
        end+=dt.timedelta(days=3)
    db.close();return {'state':'not_due'}


def main():
    os.umask(0o077);p=argparse.ArgumentParser();p.add_argument('--config',default=str(pathlib.Path(__file__).with_name('config.json')));args=p.parse_args()
    config=json.loads(pathlib.Path(args.config).read_text())
    try:result=scheduled(config,Notion(config['token_path']))
    except Exception as error:result={'state':'review','error':str(error) if isinstance(error,ReportError) else 'digest_error'}
    print(dumps(result))


if __name__=='__main__':main()
