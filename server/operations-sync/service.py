"""Authenticated owner-only JSON CLI. No listening port or public download URL."""
import argparse
import base64
import hashlib
import hmac
import json
import os
import pathlib
import re
import sys
import time
import uuid
from store import Ledger, dumps, utc
from notion_sync import Notion
from reporting import ReportError, migrate, notion_url
from generator import Generator

VERSION='kcap-operations-service-v1'


def canonical(request):
    return dumps({key:request[key] for key in ['version','client_id','timestamp','nonce','action','body']}).encode()


def authorize(request,config,ledger):
    if set(request)!={'version','client_id','timestamp','nonce','action','body','signature'} or request['version']!=VERSION:
        raise ReportError('invalid_service_envelope')
    client=config.get('service_clients',{}).get(request['client_id'])
    if not client or not client.get('enabled') or not config.get('service_enabled'):
        raise ReportError('service_access_denied')
    timestamp=request['timestamp']
    if type(timestamp) is not int or abs(time.time()-timestamp)>60:
        raise ReportError('service_request_expired')
    if not isinstance(request['nonce'],str) or not re.fullmatch(r'[a-f0-9-]{36}',request['nonce']):
        raise ReportError('invalid_service_nonce')
    try:key=pathlib.Path(client['key_path']).read_bytes()
    except OSError:raise ReportError('service_key_unavailable') from None
    if len(key)<32 or not isinstance(request['signature'],str) or not hmac.compare_digest(
        hmac.new(key,canonical(request),hashlib.sha256).hexdigest(),request['signature']):
        raise ReportError('invalid_service_signature')
    if request['action'] not in client.get('actions',[]):
        raise ReportError('service_action_denied')
    body=request['body']
    if not isinstance(body,dict) or body.get('mode') not in client.get('modes',[]):
        raise ReportError('service_mode_denied')
    if request['action']=='register.generate':
        actor=body.get('actor',{})
        user,chat=actor.get('telegram_user_id'),actor.get('chat_id')
        if actor.get('chat_type')!='private' or not isinstance(user,str) or not user.isdigit() or chat!=user:
            raise ReportError('private_delivery_required')
        if user not in client.get('export_users',[]):
            raise ReportError('export_user_denied')
    with ledger.transaction():
        try:ledger.db.execute('INSERT INTO service_nonces VALUES(?,?,?)',(request['client_id'],request['nonce'],timestamp))
        except __import__('sqlite3').IntegrityError:raise ReportError('service_nonce_replayed') from None
    return client


def event_feed(ledger,body,client,config):
    mode=body['mode'];limit=body.get('limit',50)
    if type(limit) is not int or not 1<=limit<=100:raise ReportError('invalid_event_limit')
    instance=ledger.db.execute("SELECT value FROM metadata WHERE name='service_instance_id'").fetchone()
    if not instance:
        with ledger.transaction():ledger.db.execute('INSERT OR IGNORE INTO metadata VALUES(?,?)',('service_instance_id',str(uuid.uuid4())))
        instance=ledger.db.execute("SELECT value FROM metadata WHERE name='service_instance_id'").fetchone()
    cursor=body.get('cursor');event_after=review_after=0
    if cursor:
        try:
            value=json.loads(base64.urlsafe_b64decode(cursor+'='*(-len(cursor)%4)))
            if value['instance']!=instance[0] or value['mode']!=mode:raise ValueError()
            event_after,review_after=int(value['events']),int(value['reviews'])
            if min(event_after,review_after)<0:raise ValueError()
        except Exception:raise ReportError('invalid_event_cursor') from None
    events=[];scanned=event_after
    for row in ledger.db.execute('SELECT e.rowid AS seq,e.*,r.payload AS request_payload,r.notion_id,r.is_test FROM events e JOIN requests r USING(request_id) WHERE e.rowid>? ORDER BY e.rowid LIMIT 1000',(event_after,)):
        scanned=row['seq']
        if bool(row['is_test'])!=(mode=='test'):continue
        p=json.loads(row['request_payload'])
        block=ledger.db.execute('SELECT notion_block_id FROM projections WHERE event_id=?',(row['event_id'],)).fetchone()
        item={'event_id':row['event_id'],'sequence':row['seq'],'request_id':row['request_id'],'event_at':row['occurred_at'],
              'event_type':row['event_type'],'direction':row['direction'],'is_test':bool(row['is_test']),
              'request_type':p.get('request_type'),'company_name':p.get('company_name',''),
              'notion_url':notion_url(row['notion_id'],block[0] if block else None) if row['notion_id'] else None}
        item['country']=p.get('company_country') or ''
        item['safe_summary']={'New Request':'New enquiry registered','Incoming Client Communication':'Client message received','Outgoing Client Communication':'Client communication sent','Automatic Confirmation Sent':'Automatic receipt confirmation','Status Changed':'Request status updated'}[row['event_type']]
        events.append(item)
        if len(events)==limit:break
    reviews=[];scanned_review=review_after
    for row in ledger.db.execute('SELECT rowid AS seq,* FROM review WHERE rowid>? ORDER BY rowid LIMIT 1000',(review_after,)):
        scanned_review=row['seq'];p=json.loads(row['metadata'])
        if row['resolved_request_id'] or bool(p.get('is_test',False))!=(mode=='test'):continue
        item={'review_id':row['review_id'],'sequence':row['seq'],'recorded_at':row['recorded_at'],'reason':row['reason'],'request_id':None,'is_test':mode=='test'}
        location=ledger.db.execute('SELECT l.folder,l.uid FROM messages m JOIN locations l USING(message_key) WHERE m.raw_hash=? AND l.uid IS NOT NULL LIMIT 1',(row['raw_hash'],)).fetchone()
        if location:item['original_reference']='https://de.ahost.cloud:2096/3rdparty/roundcube/?_task=mail&_action=show&_mbox='+location['folder']+'&_uid='+location['uid']
        reviews.append(item)
        if len(reviews)==limit:break
    next_cursor=base64.urlsafe_b64encode(dumps({'instance':instance[0],'mode':mode,'events':scanned,'reviews':scanned_review}).encode()).decode().rstrip('=')
    return {'ok':True,'mode':mode,'events':events,'review_items':reviews,'next_cursor':next_cursor}


def handle(request,config,notion=None):
    path=pathlib.Path(config['state_directory'])/'operations.sqlite'
    if not path.is_file():raise ReportError('server_database_unavailable')
    ledger=Ledger(path.parent);migrate(ledger.db)
    try:
        client=authorize(request,config,ledger);body=request['body'];action=request['action']
        if action=='register.generate':
            if set(body)!={'mode','idempotency_key','actor'}:raise ReportError('invalid_generate_body')
            return Generator(config,notion or Notion(config['token_path'])).generate(body['mode'],body['idempotency_key'],
                     dict(body['actor'],client_id=request['client_id']))
        if action=='events.read':return event_feed(ledger,body,client,config)
        if action=='delivery.claim':
            target=body.get('target');identifier=body.get('item_id')
            if target not in client.get('notification_targets',[]) or not isinstance(identifier,str):raise ReportError('notification_target_denied')
            prefix,_,item_id=identifier.partition(':')
            table='events' if prefix=='event' else 'review' if prefix=='review' else None
            key='event_id' if table=='events' else 'review_id'
            if table is None or not ledger.db.execute('SELECT 1 FROM '+table+' WHERE '+key+'=?',(item_id,)).fetchone():raise ReportError('notification_item_unknown')
            if table=='events':
                flag=ledger.db.execute('SELECT r.is_test FROM events e JOIN requests r USING(request_id) WHERE e.event_id=?',(item_id,)).fetchone()[0]
            else:
                flag=json.loads(ledger.db.execute('SELECT metadata FROM review WHERE review_id=?',(item_id,)).fetchone()[0]).get('is_test',False)
            if bool(flag)!=(body['mode']=='test'):raise ReportError('notification_mode_denied')
            with ledger.transaction():
                db=ledger.db
                key=(request['client_id'],target,identifier)
                where=" WHERE consumer=? AND target=? AND item_id=?"
                previous=db.execute("SELECT * FROM consumer_deliveries"+where,key).fetchone()
                now=int(time.time())
                if previous:
                    state=previous['state']
                    if state=='claimed' and previous['updated_at']<=utc(now-300):
                        db.execute("UPDATE consumer_deliveries SET state='review',updated_at=?"+where,(utc(now),)+key)
                        state='review'
                    if state!='refused' or (previous['retry_at'] or 0)>now:
                        return {'ok':True,'claim':False,'state':state,'external_id':previous['external_id'],'retry_at':previous['retry_at']}
                    db.execute("UPDATE consumer_deliveries SET state='claimed',external_id=NULL,retry_at=NULL,claim_token=?,updated_at=?"+where,(request['nonce'],utc(now))+key)
                else:
                    db.execute('INSERT INTO consumer_deliveries(consumer,target,item_id,state,external_id,updated_at) VALUES(?,?,?,?,?,?)',key+('claimed',None,utc(now)))
            return {'ok':True,'claim':True,'state':'claimed','claim_token':request['nonce'] if previous else None}
        if action=='delivery.finish':
            state=body.get('state')
            if body.get('target') not in client.get('notification_targets',[]) or state not in {'delivered','review','refused'}:
                raise ReportError('notification_target_denied')
            # Ambiguous outcomes must be recorded as review, never as refused.
            delay=body.get('retry_after',60) if state=='refused' else 0
            if type(delay) is not int or not 0<=delay<=2147483647:
                raise ReportError('invalid_retry_after')
            key=(request['client_id'],body['target'],body.get('item_id'))
            external_id=str(body.get('external_id') or '')[:100]
            with ledger.transaction():
                previous=ledger.db.execute("SELECT state,external_id,claim_token FROM consumer_deliveries WHERE consumer=? AND target=? AND item_id=?",key).fetchone()
                if previous and previous['claim_token']!=body.get('claim_token'):
                    raise ReportError('notification_claim_mismatch')
                if previous and previous['state']==state and previous['external_id']==external_id:
                    return {'ok':True,'state':state}
                if not previous or previous['state']!='claimed':raise ReportError('notification_claim_missing')
                ledger.db.execute("UPDATE consumer_deliveries SET state=?,external_id=?,updated_at=?,retry_at=? WHERE consumer=? AND target=? AND item_id=?",
                    (state,external_id,utc(),int(time.time())+delay if state=='refused' else None)+key)
            return {'ok':True,'state':state}
        raise ReportError('service_action_unknown')
    finally:ledger.db.close()


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser();parser.add_argument('--config',default=str(pathlib.Path(__file__).with_name('config.json')));args=parser.parse_args()
    try:
        raw=sys.stdin.buffer.read(65537)
        if len(raw)>65536:raise ReportError('service_request_too_large')
        result=handle(json.loads(raw),json.loads(pathlib.Path(args.config).read_text()))
    except Exception as error:
        result={'ok':False,'error':str(error) if isinstance(error,ReportError) else 'service_request_failed','file':None}
    print(dumps(result))


if __name__=='__main__':main()
