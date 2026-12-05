import copy
import datetime as dt
import hashlib
import hmac
import json
import pathlib
import sqlite3
import tempfile
import time
import unittest
import uuid
import xml.etree.ElementTree as ET
import zipfile
from store import Ledger, dumps, utc
from reporting import SnapshotSource, ReportError, HEADERS, rows, iso, TZ, migrate
from generator import Generator
from service import handle, canonical, VERSION


def rich(value,kind='rich_text'):
    return {'type':kind,kind:[{'plain_text':value,'text':{'content':value}}] if value else []}


class FixtureNotion:
    def __init__(self):self.pages=[];self.companies=[];self.fail=False;self.broken_pagination=False
    def request(self,method,path,payload=None):
        if self.fail:raise RuntimeError('source unavailable')
        values=self.pages if 'data_sources/requests/' in path else self.companies
        return {'results':copy.deepcopy(values),'has_more':self.broken_pagination,'next_cursor':None}


def fixture(directory):
    directory=pathlib.Path(directory);ledger=Ledger(directory/'state');migrate(ledger.db)
    intake=directory/'intake.sqlite';db=sqlite3.connect(intake);db.execute('CREATE TABLE requests(request_id TEXT PRIMARY KEY)');db.commit()
    notion=FixtureNotion();now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0);when=lambda minutes:(now-dt.timedelta(minutes=minutes)).isoformat()
    ids=[]
    for i,kind in enumerate(['project_interest','showroom_offer','business_landing','contact','contact'],1):
        rid='KCAP-R-2026-'+str(2000000+i);ids.append(rid);company=1 if i in {1,3} else 2 if i in {2,4} else 3
        page_id='11111111-1111-4111-8111-'+str(i).zfill(12);company_page='22222222-2222-4222-8222-'+str(company).zfill(12)
        p={'request_type':kind,'company_name':'TEST Company '+str(company),'company_country':'TEST Country',
           'company_website':'https://company'+str(company)+'.example.edu','contact_name':'TEST Contact '+str(i),
           'contact_email':'contact'+str(i)+'@client.example.edu','language':['ru','en','ko'][i%3],
           'project_id':'KCAP-TEST-'+str(i),'project_title':'TEST Project '+str(i),'message':'Synthetic request details',
           'offer_type':'technology' if i==2 else '', 'category':'industry' if i==2 else '',
           'offer_name':'TEST Offer' if i==2 else '', 'offer_url':'https://offer.example.edu' if i==2 else '',
           'service_mode':'market_entry' if i==3 else '', 'topic':'general' if kind=='contact' else ''}
        with ledger.transaction():
            ledger.request(rid,p,when(180-i),i<5,page_id)
            ledger.event(rid,when(180-i),'New Request','incoming','fixture:'+rid,{'fields':p})
        db.execute('INSERT INTO requests VALUES(?)',(rid,))
        props={'ID заявки':rich(rid),'Статус':{'type':'status','status':{'name':'Closed' if i==1 else 'New'}},
               'Ответственный':{'type':'people','people':[{'id':'test-owner-id','name':'TEST Owner'}] if i==1 else []},
               'Следующий шаг':rich('TEST follow-up' if i<4 else ''),'Срок':{'type':'date','date':{'start':(now-dt.timedelta(days=1)).date().isoformat()} if i<4 else None},
               'Результат закрытия':rich('Technical pilot completed' if i==1 else ''),
               'Компания':{'type':'relation','relation':[{'id':company_page}]},
               'Тестовая запись':{'type':'checkbox','checkbox':i<5},
               'Синхронизация':{'type':'select','select':{'name':'Synced'}}}
        notion.pages.append({'id':page_id,'properties':props,'last_edited_time':when(0)})
    db.commit();db.close()
    for i in range(1,4):
        notion.companies.append({'id':'22222222-2222-4222-8222-'+str(i).zfill(12),
            'properties':{'Ключ компании':rich('KCAP-CO-TEST-'+str(i)), 'Компания':rich('TEST Company '+str(i),'title'),
                          'Страна':rich('TEST Country'),'Домен':{'type':'url','url':'https://company'+str(i)+'.example.edu'}}})
    with ledger.transaction():
        ledger.event(ids[0],when(110),'Automatic Confirmation Sent','outgoing','fixture:ack',{'evidence':'local accepted'})
        ledger.event(ids[0],when(100),'Outgoing Client Communication','outgoing','fixture:out',{'subject':ids[0],'body':'PRIVATE_EMAIL_CANARY','attachments':['PRIVATE_ATTACHMENT_CANARY']})
        ledger.event(ids[0],when(90),'Incoming Client Communication','incoming','fixture:in',{'subject':ids[0],'body':'PRIVATE_EMAIL_CANARY'})
        ledger.change_status(ids[0],'In Progress','TEST operator',when(80));ledger.change_status(ids[0],'Closed','TEST operator',when(70))
    key=directory/'test-service.key';key.write_bytes(b'x'*32)
    config={'state_directory':str(directory/'state'),'intake_database':str(intake),'companies_source':'companies','requests_source':'requests',
            'reports_check_worker_health':False,'register_template':str(pathlib.Path(__file__).with_name('register-template.xlsx')),
            'register_output_directory':str(directory/'exports'),'service_enabled':True,
            'service_clients':{'telegram-test':{'enabled':True,'key_path':str(key),'modes':['test'],
                'actions':['register.generate','events.read','delivery.claim','delivery.finish'],
                'export_users':['123456789','987654321'],'notification_targets':['test-group:new']}}}
    return ledger,notion,config,ids


def envelope(config,action='register.generate',body=None):
    request={'version':VERSION,'client_id':'telegram-test','timestamp':int(time.time()),'nonce':str(uuid.uuid4()),'action':action,
             'body':body or {'mode':'test','idempotency_key':str(uuid.uuid4()),'actor':{'telegram_user_id':'123456789','chat_id':'123456789','chat_type':'private'}}}
    key=pathlib.Path(config['service_clients']['telegram-test']['key_path']).read_bytes()
    request['signature']=hmac.new(key,canonical(request),hashlib.sha256).hexdigest();return request


class RegisterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.ledger,self.notion,self.config,self.ids=fixture(self.temp.name)
    def tearDown(self):self.ledger.db.close();self.temp.cleanup()
    def source(self,mode='test'):return SnapshotSource(self.config,self.notion).collect(mode)

    def test_exact_columns_four_directions_and_canonical_company_join(self):
        data=rows(self.source());self.assertEqual([len(x) for x in HEADERS.values()],[6,22,6]);self.assertEqual(len(data['Companies']),2)
        self.assertEqual([r[4] for r in data['Companies']],[2,2]);self.assertEqual(len(data['Requests']),4)
        self.assertEqual({r[4] for r in data['Requests']},{'Projects','Showroom','Business Landing','Contact'})

    def test_production_excludes_all_test_rows_and_events(self):
        data=rows(self.source('production'));self.assertEqual(len(data['Requests']),1);self.assertEqual(data['Requests'][0][0],self.ids[4])
        self.assertEqual(len(data['Companies']),1);self.assertTrue(all(r[0]==self.ids[4] for r in data['Communications']))

    def test_current_notion_state_wins_and_last_communication_excludes_status(self):
        self.notion.pages[0]['properties']['Следующий шаг']=rich('Changed now')
        row=rows(self.source())['Requests'][0];self.assertEqual(row[15],'Closed');self.assertEqual(row[16],'TEST Owner');self.assertEqual(row[17],'Changed now')
        self.assertEqual(row[20],'Technical pilot completed');expected=self.ledger.db.execute("SELECT occurred_at FROM events WHERE source_key='fixture:in'").fetchone()[0]
        self.assertEqual(row[19],expected)

    def test_confidential_correspondence_never_enters_export(self):
        encoded=json.dumps(rows(self.source()));self.assertNotIn('PRIVATE_EMAIL_CANARY',encoded);self.assertNotIn('PRIVATE_ATTACHMENT_CANARY',encoded)

    def test_notion_failure_produces_no_file(self):
        self.notion.fail=True
        with self.assertRaisesRegex(ReportError,'notion_source_unavailable'):Generator(self.config,self.notion).generate('test',str(uuid.uuid4()),{})
        self.assertFalse(list(pathlib.Path(self.temp.name).rglob('*.xlsx')))

    def test_stale_worker_does_not_turn_into_zero_data(self):
        self.config['reports_check_worker_health']=True
        with self.assertRaisesRegex(ReportError,'server_sync_not_current'):self.source()

    def test_missing_database_never_creates_empty_source(self):
        self.config['state_directory']=str(pathlib.Path(self.temp.name)/'missing')
        with self.assertRaisesRegex(ReportError,'server_database_unavailable'):self.source()
        self.assertFalse(pathlib.Path(self.config['state_directory']).exists())

    def test_missing_or_duplicate_notion_request_blocks_export(self):
        self.notion.pages.append(copy.deepcopy(self.notion.pages[0]))
        with self.assertRaisesRegex(ReportError,'duplicate_notion_request_id'):self.source()

    def test_missing_notion_property_is_not_an_empty_owner(self):
        del self.notion.pages[0]['properties']['Ответственный']
        with self.assertRaisesRegex(ReportError,'notion_required_property_missing'):self.source()

    def test_historical_intake_gap_blocks_working_export(self):
        d=sqlite3.connect(self.config['intake_database']);d.execute("INSERT INTO requests VALUES('KCAP-R-2026-1999999')");d.commit();d.close()
        with self.assertRaisesRegex(ReportError,'historical_intake_needs_review'):self.source('production')
        self.assertEqual(len(self.source()['requests']),4)

    def test_test_flag_mismatch_blocks_export(self):
        self.notion.pages[0]['properties']['Тестовая запись']['checkbox']=False
        with self.assertRaisesRegex(ReportError,'test_flag_not_reconciled'):self.source()

    def test_incomplete_pagination_blocks_export(self):
        self.notion.broken_pagination=True
        with self.assertRaisesRegex(ReportError,'notion_pagination_incomplete'):self.source()

    def test_one_generation_for_semantic_retry_and_expiry(self):
        g=Generator(self.config,self.notion);key=str(uuid.uuid4());one=g.generate('test',key,{'user':'TEST'});two=g.generate('test',key,{'user':'TEST'})
        self.assertEqual(one['path'],two['path']);self.assertTrue(two['same_request_retry'])
        self.assertEqual(self.ledger.db.execute('SELECT COUNT(*) FROM register_runs').fetchone()[0],1)
        self.ledger.db.execute("UPDATE register_runs SET snapshot_at='2020-01-01T00:00:00+00:00'");self.ledger.db.commit()
        with self.assertRaisesRegex(ReportError,'generation_retry_expired'):g.generate('test',key,{'user':'TEST'})

    def test_saved_xlsx_has_only_three_sheets_literal_text_dates_and_no_private_body(self):
        p=json.loads(self.ledger.db.execute('SELECT payload FROM requests WHERE request_id=?',(self.ids[0],)).fetchone()[0]);p['project_title']='=HYPERLINK("https://bad.example","run")'
        self.ledger.db.execute('UPDATE requests SET payload=? WHERE request_id=?',(dumps(p),self.ids[0]));self.ledger.db.commit()
        result=Generator(self.config,self.notion).generate('test',str(uuid.uuid4()),{})
        with zipfile.ZipFile(result['path']) as z:
            content=b''.join(z.read(n) for n in z.namelist() if n.endswith('.xml'));self.assertNotIn(b'PRIVATE_EMAIL_CANARY',content)
            ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
            wb=ET.fromstring(z.read('xl/workbook.xml'));self.assertEqual([s.get('name') for s in wb.findall('m:sheets/m:sheet',ns)],list(HEADERS))
            sheet=ET.fromstring(z.read('xl/worksheets/sheet2.xml'));self.assertEqual(sheet.findall('.//m:f',ns),[])
            cells={c.get('r'):c for c in sheet.findall('m:sheetData/m:row/m:c',ns)}
            self.assertEqual(cells['J6'].get('t'),'inlineStr');self.assertTrue(''.join(cells['J6'].itertext()).startswith('='))
            self.assertGreater(float(cells['D6'].find('m:v',ns).text),40000)
            self.assertEqual(sheet.find('m:sheetViews/m:sheetView/m:pane',ns).get('xSplit'),'3')

    def test_private_actor_signed_request_and_nonce_replay(self):
        request=envelope(self.config);result=handle(request,self.config,self.notion);self.assertTrue(result['ok'])
        with self.assertRaisesRegex(ReportError,'service_nonce_replayed'):handle(request,self.config,self.notion)

    def test_signature_tampering_is_rejected(self):
        request=envelope(self.config);request['body']['mode']='production'
        with self.assertRaisesRegex(ReportError,'invalid_service_signature'):handle(request,self.config,self.notion)

    def test_group_delivery_and_unknown_users_are_denied(self):
        r=envelope(self.config);r['body']['actor']['chat_type']='group';r['signature']=hmac.new(b'x'*32,canonical(r),hashlib.sha256).hexdigest()
        with self.assertRaisesRegex(ReportError,'private_delivery_required'):handle(r,self.config,self.notion)
        r=envelope(self.config);r['body']['actor'].update(telegram_user_id='555',chat_id='555');r['signature']=hmac.new(b'x'*32,canonical(r),hashlib.sha256).hexdigest()
        with self.assertRaisesRegex(ReportError,'export_user_denied'):handle(r,self.config,self.notion)

    def test_monotonic_cursor_and_delivery_claim_prevent_duplicate_notifications(self):
        first=handle(envelope(self.config,'events.read',{'mode':'test','limit':2}),self.config,self.notion)
        second=handle(envelope(self.config,'events.read',{'mode':'test','limit':100,'cursor':first['next_cursor']}),self.config,self.notion)
        self.assertTrue(set(x['event_id'] for x in first['events']).isdisjoint(x['event_id'] for x in second['events']))
        eid=first['events'][0]['event_id'];body={'mode':'test','target':'test-group:new','item_id':'event:'+eid}
        self.assertTrue(handle(envelope(self.config,'delivery.claim',body),self.config,self.notion)['claim'])
        self.assertFalse(handle(envelope(self.config,'delivery.claim',body),self.config,self.notion)['claim'])


    def test_retry_refusal_and_reconcile_interrupted_send(self):
        def call(action, **fields):
            return handle(envelope(self.config,action,dict(mode='test',**fields)),self.config,self.notion)
        events=call('events.read',limit=2)['events']
        target={'target':'test-group:new','item_id':'event:'+events[0]['event_id']}
        self.assertTrue(call('delivery.claim',**target)['claim'])
        call('delivery.finish',**target,state='refused',retry_after=90)
        self.assertFalse(call('delivery.claim',**target)['claim'])
        self.ledger.db.execute('UPDATE consumer_deliveries SET retry_at=0')
        self.ledger.db.commit()
        retry=call('delivery.claim',**target)
        self.assertTrue(retry['claim'])
        with self.assertRaisesRegex(ReportError,'notification_claim_mismatch'):
            call('delivery.finish',**target,state='refused')
        receipt=dict(target,state='delivered',claim_token=retry['claim_token'],external_id='9')
        self.assertEqual(call('delivery.finish',**receipt),call('delivery.finish',**receipt))
        self.assertFalse(call('delivery.claim',**target)['claim'])
        target['item_id']='event:'+events[1]['event_id']
        self.assertTrue(call('delivery.claim',**target)['claim'])
        self.ledger.db.execute("UPDATE consumer_deliveries SET updated_at='2000-01-01' WHERE item_id=?",(target['item_id'],))
        self.ledger.db.commit()
        recovered=call('delivery.claim',**target)
        self.assertFalse(recovered['claim'])
        self.assertEqual(recovered['state'],'review')


if __name__=='__main__':unittest.main(verbosity=2)
