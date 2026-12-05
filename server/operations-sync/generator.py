"""One generator shared by the private service and the management digest."""
import datetime as dt
import hashlib
import json
import pathlib
import uuid
from reporting import SnapshotSource, ReportError, migrate, rows, TZ, iso
from xlsx_writer import fill
from store import Ledger, dumps, utc


class Generator:
    def __init__(self, config, notion):
        self.config, self.notion = config, notion

    def generate(self, mode, idempotency_key, actor, snapshot=None):
        if not isinstance(idempotency_key, str) or len(idempotency_key) > 100 or len(idempotency_key) < 8:
            raise ReportError('invalid_generation_key')
        state = pathlib.Path(self.config['state_directory'])
        if not (state/'operations.sqlite').is_file():
            raise ReportError('server_database_unavailable')
        ledger = Ledger(state);migrate(ledger.db)
        fingerprint = hashlib.sha256(dumps({'mode':mode,'actor':actor}).encode()).hexdigest()
        old = ledger.db.execute('SELECT * FROM register_runs WHERE idempotency_key=?',(idempotency_key,)).fetchone()
        if old:
            try:
                if old['fingerprint'] != fingerprint:
                    raise ReportError('generation_key_conflict')
                if old['state'] != 'ready':
                    raise ReportError('generation_not_ready' if old['state'] in {'collecting','rendering'} else 'previous_generation_failed')
                if (dt.datetime.now(dt.timezone.utc)-iso(old['snapshot_at'])).total_seconds()>self.config.get('generation_retry_ttl_seconds',60):
                    raise ReportError('generation_retry_expired')
                file=pathlib.Path(old['path'])
                if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=old['sha256']:
                    raise ReportError('generated_file_integrity_failed')
                result=json.loads(old['result']);result['same_request_retry']=True
                return result
            finally:ledger.db.close()
        identifier=str(uuid.uuid4())
        with ledger.transaction():
            ledger.db.execute('INSERT INTO register_runs(generation_id,idempotency_key,fingerprint,mode,state,created_at) VALUES(?,?,?,?,?,?)',
                              (identifier,idempotency_key,fingerprint,mode,'collecting',utc()))
        try:
            snapshot=SnapshotSource(self.config,self.notion).collect(mode) if snapshot is None else snapshot
            if snapshot['mode']!=mode or (dt.datetime.now(dt.timezone.utc)-iso(snapshot['snapshot_at'])).total_seconds()>120:
                raise ReportError('source_snapshot_not_current')
            data=rows(snapshot)
            with ledger.transaction():ledger.db.execute("UPDATE register_runs SET state='rendering',snapshot_at=? WHERE generation_id=?",(snapshot['snapshot_at'],identifier))
            date=iso(snapshot['snapshot_at']).astimezone(TZ).strftime('%Y-%m-%d')
            name='KCAP Operations Register — '+date+'.xlsx'
            directory=pathlib.Path(self.config.get('register_output_directory',str(state.parent/'register-output')))/identifier
            target=fill(self.config['register_template'],directory/name,data,snapshot)
            content=target.read_bytes()
            result={'ok':True,'generation_id':identifier,'filename':name,'path':str(target),'sha256':hashlib.sha256(content).hexdigest(),
                    'bytes':len(content),'snapshot_at':snapshot['snapshot_at'],'capture_started_at':snapshot['capture_started_at'],
                    'mode':mode,'counts':{key:len(value) for key,value in data.items()},'event_watermark':snapshot['event_watermark'],
                    'historical_intake_pending':snapshot['historical_intake_pending'],'same_request_retry':False}
            with ledger.transaction():ledger.db.execute("UPDATE register_runs SET state='ready',path=?,sha256=?,result=? WHERE generation_id=?",
                                                       (str(target),result['sha256'],dumps(result),identifier))
            return result
        except Exception as error:
            code=str(error) if isinstance(error,ReportError) else 'generation_failed'
            with ledger.transaction():ledger.db.execute("UPDATE register_runs SET state='failed',error=? WHERE generation_id=?",(code,identifier))
            raise ReportError(code) from None
        finally:ledger.db.close()
