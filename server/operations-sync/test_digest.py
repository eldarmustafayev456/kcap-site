import base64
import datetime as dt
import json
import pathlib
import tempfile
import unittest
from email.parser import BytesParser
from email.policy import default
from unittest.mock import patch
from reporting import SnapshotSource, ReportError, TZ, iso
from digest import Digest, metrics, scheduled, ACTIVITY
from test_register import fixture
from store import utc, dumps


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.ledger,self.notion,self.config,self.ids=fixture(self.temp.name)
        logo=pathlib.Path(self.temp.name)/'logo.png';logo.write_bytes(base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aSVEAAAAASUVORK5CYII='))
        self.config['mail_logo_path']=str(logo);self.config['digest']={'production_enabled':False,'first_report_date':None,
            'test_recipients':[{'email':'owner@unit.example.edu','can_receive_client_register':True,'test_only':True,'approved_at':utc()}],
            'production_recipients':[]}
        self.end=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=1);self.start=self.end-dt.timedelta(days=3);self.calls=[]
    def tearDown(self):self.ledger.db.close();self.temp.cleanup()
    def sender(self,to,raw):self.calls.append((to,raw));return True
    def run_digest(self,start=None,end=None):
        return Digest(self.config,self.notion,self.sender).run('test',(start or self.start).isoformat(),(end or self.end).isoformat())

    def test_activity_uses_shared_register_and_branding(self):
        result=self.run_digest();self.assertTrue(result['mail_submitted']);self.assertEqual(result['metrics']['activity']['New Requests'],4)
        self.assertEqual(result['metrics']['activity']['Automatic Confirmations Sent'],1)
        self.assertEqual(result['metrics']['activity']['Requests Accepted for Processing'],1);self.assertEqual(result['metrics']['activity']['Requests Closed'],1)
        self.assertEqual(result['register']['counts']['Requests'],4);self.assertEqual(len(self.calls),1)
        mail=BytesParser(policy=default).parsebytes(self.calls[0][1]);self.assertIn('[TEST]',str(mail['Subject']))
        self.assertEqual(len([p for p in mail.walk() if p.get_content_type()=='image/png']),1)
        attachments=[p for p in mail.iter_attachments() if p.get_content_type().endswith('spreadsheetml.sheet')];self.assertEqual(len(attachments),1)
        self.assertEqual(attachments[0].get_payload(decode=True),pathlib.Path(result['register']['path']).read_bytes())
        self.assertNotIn('PRIVATE_EMAIL_CANARY',mail.get_body(preferencelist=('plain',)).get_content())

    def test_no_activity_still_sends_current_portfolio(self):
        end=self.end-dt.timedelta(days=10);result=self.run_digest(end=end,start=end-dt.timedelta(days=3))
        self.assertTrue(result['mail_submitted']);self.assertEqual(set(result['metrics']['activity'].values()),{0})
        self.assertEqual(sum(result['metrics']['portfolio'].values()),4)

    def test_source_failure_does_not_send_zeros_or_old_attachment(self):
        self.notion.fail=True;failed=self.run_digest();self.assertFalse(failed['mail_submitted']);self.assertEqual(failed['error'],'notion_source_unavailable')
        self.assertEqual(self.calls,[]);self.assertIsNone(failed['file'])
        self.notion.fail=False;self.assertTrue(self.run_digest()['mail_submitted']);self.assertEqual(len(self.calls),1)

    def test_repeated_period_never_sends_second_report(self):
        first=self.run_digest();second=self.run_digest();self.assertTrue(second['duplicate_run']);self.assertFalse(second['mail_submitted'])
        self.assertEqual(len(self.calls),1);self.assertEqual(first['run_id'],second['run_id'])

    def test_uncertain_send_never_retries(self):
        def timeout(*args):raise TimeoutError()
        result=Digest(self.config,self.notion,timeout).run('test',self.start.isoformat(),self.end.isoformat())
        self.assertEqual(result['state'],'review');self.assertTrue(self.run_digest()['duplicate_run']);self.assertEqual(self.calls,[])

    def test_equivalent_timezone_period_does_not_send_twice(self):
        first=self.run_digest()
        second=self.run_digest(start=self.start.astimezone(TZ),end=self.end.astimezone(TZ))
        self.assertTrue(second['duplicate_run']);self.assertEqual(first['run_id'],second['run_id']);self.assertEqual(len(self.calls),1)

    def test_transport_refusal_requires_review_before_retry(self):
        result=Digest(self.config,self.notion,lambda *_:False).run('test',self.start.isoformat(),self.end.isoformat())
        self.assertEqual(result['state'],'review');self.assertTrue(self.run_digest()['duplicate_run']);self.assertEqual(self.calls,[])

    def test_unapproved_recipients_and_production_are_blocked(self):
        with self.assertRaisesRegex(ReportError,'production_digest_disabled'):Digest(self.config,self.notion,self.sender).run('production',self.start.isoformat(),self.end.isoformat())
        self.config['digest']['test_recipients'][0]['can_receive_client_register']=False
        with self.assertRaisesRegex(ReportError,'digest_recipient_rights_missing'):self.run_digest()
        self.assertEqual(self.calls,[])

    def test_period_boundary_is_half_open_and_technical_migration_not_business_acceptance(self):
        snapshot=SnapshotSource(self.config,self.notion).collect('test');stamp=self.end.isoformat()
        template=dict(snapshot['events'][0]);template.update(event_id='edge',event_type='New Request',occurred_at=stamp)
        snapshot['events']=[template];data=metrics(snapshot,self.start.isoformat(),stamp);self.assertEqual(data['activity']['New Requests'],0)
        template.update(event_type='Status Changed',occurred_at=self.start.isoformat(),source_key='status-standardization-v1:test',payload=dumps({'to':'In Progress'}))
        self.assertEqual(metrics(snapshot,self.start.isoformat(),stamp)['activity']['Requests Accepted for Processing'],0)

    def test_date_only_deadline_is_end_of_tashkent_day(self):
        snapshot=SnapshotSource(self.config,self.notion).collect('test');today=iso(snapshot['snapshot_at']).astimezone(TZ).date().isoformat()
        for r in snapshot['requests']:r['operational'].update(status='In Progress',due={'start':today},owner='TEST',next_action='Follow up',sync='Synced')
        value=metrics(snapshot,self.start.isoformat(),self.end.isoformat());self.assertEqual(value['attention']['Overdue actions'],0)
        self.assertEqual(sum(value['attention'].values()),0)

    def test_calendar_schedule_nine_tashkent_and_three_day_anchor(self):
        self.config['digest'].update(production_enabled=True,first_report_date='2026-12-05')
        before=dt.datetime(2026,12,5,8,59,tzinfo=TZ);self.assertEqual(scheduled(self.config,self.notion,before)['state'],'not_due')
        with patch('digest.Digest.run',return_value={'state':'called'}) as run:
            self.assertEqual(scheduled(self.config,self.notion,dt.datetime(2026,12,5,9,tzinfo=TZ))['state'],'called')
            self.assertEqual(run.call_args.args[1:],('2026-12-02T09:00:00+05:00','2026-12-05T09:00:00+05:00'))
        self.assertEqual(scheduled(dict(self.config,digest={'production_enabled':False}),self.notion)['state'],'disabled')


if __name__=='__main__':unittest.main(verbosity=2)
