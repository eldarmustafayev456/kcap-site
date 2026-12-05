"""One bounded background cycle: durable intake, mail, acknowledgements, then Notion."""
import argparse
import datetime as dt
import fcntl
import json
import os
import pathlib
import sqlite3
import subprocess
import time
from email.message import EmailMessage
from email.policy import SMTP
from store import Ledger, MAILBOX, parse_message, safe_recipient, scan_mail, utc, dumps
from notion_sync import Notion, Projector, NotionError


def generic_message(config, row):
    message = EmailMessage(policy=SMTP)
    message["From"] = "KCAP <" + MAILBOX + ">"
    message["To"] = row["recipient"]
    message["Reply-To"] = MAILBOX
    message["Subject"] = (("[" + row["request_id"] + "] ") if row["request_id"] else "") + "KCAP | Enquiry received"
    message["Message-ID"] = row["message_id"]
    message["Date"] = dt.datetime.now(dt.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    message["Auto-Submitted"] = "auto-replied"
    message["X-Auto-Response-Suppress"] = "All"
    message["Precedence"] = "bulk"
    if row["message_key"].startswith("<"):
        message["In-Reply-To"] = row["message_key"]
        message["References"] = row["message_key"]
    message.set_content(config["ordinary_ack_body"], charset="utf-8")
    if config.get("ordinary_brand_renderer"):
        rendered = subprocess.run(
            [config.get("php_binary", "/opt/cpanel/ea-php84/root/usr/bin/php"), config["ordinary_brand_renderer"]],
            input=json.dumps({"plain": config["ordinary_ack_body"], "request_id": row["request_id"] or "",
                              "language": config.get("ordinary_ack_header_language", "en")}, ensure_ascii=False).encode(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
        if rendered.returncode:
            raise RuntimeError("ordinary_branding_failed")
        branded = json.loads(rendered.stdout)
        if not branded.get("html") or not branded.get("logo_base64"):
            raise RuntimeError("ordinary_branding_incomplete")
        message.add_alternative(branded["html"], subtype="html", charset="utf-8")
        message.get_payload()[-1].add_related(__import__("base64").b64decode(branded["logo_base64"], validate=True),
            maintype="image", subtype="png", cid="<kcap-logo>", disposition="inline", filename="kcap-logo.png")
    return message.as_bytes()


def send_generic(ledger, config, transport=None):
    if not config.get("ordinary_ack_enabled"):
        return {"state": "disabled"}
    db = ledger.db
    # Backfill the brief handover window using the native configuration's actual mtime.
    for mail in db.execute("SELECT * FROM messages WHERE received_at>=?", (config["ordinary_ack_from"],)).fetchall():
        value = json.loads(mail["metadata"])
        if (value.get("folder") == "INBOX" and not value["automatic"]
                and len(value["reply_addresses"]) == 1 and safe_recipient(value["reply_addresses"][0])):
            with ledger.transaction():
                db.execute("""INSERT OR IGNORE INTO generic_outbox
                  (message_key,request_id,recipient,created_at,message_id) VALUES(?,?,?,?,?)""",
                  (mail["message_key"], mail["request_id"], value["reply_addresses"][0], mail["received_at"],
                   "<receipt-" + __import__("store").stable_id(mail["message_key"]) + "@forms.koreacentralasia.com>"))
    with ledger.transaction():
        db.execute("UPDATE generic_outbox SET state='review',error='interrupted_dispatch' WHERE state='dispatching'")
    sent = 0
    for row in db.execute("SELECT * FROM generic_outbox WHERE state='pending' AND retry_at<=? LIMIT 10",
                          (time.time(),)).fetchall():
        cooldown = db.execute("SELECT sent_at FROM cooldowns WHERE recipient=?", (row["recipient"],)).fetchone()
        if cooldown and cooldown[0] > time.time() - 86400:
            with ledger.transaction():
                db.execute("UPDATE generic_outbox SET state='suppressed',error='repeat_interval' WHERE message_key=?",
                           (row["message_key"],))
            continue
        raw = generic_message(config, row)
        raw_hash = ledger.blob(raw)
        with ledger.transaction():
            db.execute("UPDATE generic_outbox SET state='dispatching',attempts=attempts+1,raw_hash=? WHERE message_key=?",
                       (raw_hash, row["message_key"]))
        try:
            if transport:
                accepted = transport(row["recipient"], raw)
            else:
                result = subprocess.run(["/usr/sbin/sendmail", "-oi", "-f", "<>", "--", row["recipient"]],
                                        input=raw, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
                accepted = result.returncode == 0
        except Exception:
            with ledger.transaction():
                db.execute("UPDATE generic_outbox SET state='review',error='uncertain_transport' WHERE message_key=?",
                           (row["message_key"],))
            continue
        with ledger.transaction():
            if accepted:
                now = utc()
                db.execute("UPDATE generic_outbox SET state='submitted',submitted_at=?,error=NULL WHERE message_key=?",
                           (now, row["message_key"]))
                db.execute("INSERT OR REPLACE INTO cooldowns VALUES(?,?)", (row["recipient"], time.time()))
                if row["request_id"]:
                    ledger.event(row["request_id"], now, "Automatic Confirmation Sent", "outgoing",
                                 "ordinary-ack:" + row["message_key"],
                                 {"from": MAILBOX, "to": row["recipient"], "message_id": row["message_id"],
                                  "evidence": "local sendmail accepted; empty envelope; 24-hour repeat limit",
                                  "submitted_message": {"hash": raw_hash,
                                      "name": "ordinary-confirmation.eml.txt", "content_type": "text/plain"}})
                sent += 1
            else:
                db.execute("UPDATE generic_outbox SET state=?,retry_at=?,error='transport_refused' WHERE message_key=?",
                           ("review" if row["attempts"] >= 4 else "pending", time.time() + 60, row["message_key"]))
    return {"submitted": sent, "review": db.execute("SELECT COUNT(*) FROM generic_outbox WHERE state='review'").fetchone()[0]}


def resolve(ledger, message_key, request_id):
    row = ledger.db.execute("SELECT * FROM messages WHERE message_key=?", (message_key,)).fetchone()
    if not row or row["request_id"] or not ledger.db.execute("SELECT 1 FROM requests WHERE request_id=?", (request_id,)).fetchone():
        raise RuntimeError("resolution_needs_review")
    payload = json.loads(row["metadata"])
    with ledger.transaction():
        event = ledger.event(request_id, row["received_at"],
                             "Outgoing Client Communication" if payload["folder"] == "INBOX.Sent" else "Incoming Client Communication",
                             "outgoing" if payload["folder"] == "INBOX.Sent" else "incoming",
                             "mail:" + message_key, payload)
        ledger.db.execute("UPDATE messages SET request_id=?,event_id=? WHERE message_key=?",
                          (request_id, event, message_key))
        ledger.db.execute("UPDATE review SET resolved_request_id=? WHERE raw_hash=?", (request_id, row["raw_hash"]))
        ledger.db.execute("UPDATE generic_outbox SET request_id=? WHERE message_key=?", (request_id, message_key))
        ack = ledger.db.execute("SELECT * FROM generic_outbox WHERE message_key=? AND state='submitted'", (message_key,)).fetchone()
        if ack:
            ledger.event(request_id, ack["submitted_at"], "Automatic Confirmation Sent", "outgoing",
                         "ordinary-ack:" + message_key,
                         {"from": MAILBOX, "to": ack["recipient"], "message_id": ack["message_id"],
                          "evidence": "confirmed ordinary outbox; linked by operator after review",
                          "submitted_message": {"hash": ack["raw_hash"], "name": "ordinary-confirmation.eml.txt",
                                                "content_type": "text/plain"}})


def seed_legacy(ledger, file):
    for record in json.loads(pathlib.Path(file).read_text()):
        with ledger.transaction():
            ledger.request(record["request_id"], record["payload"], record["created_at"], True,
                           record["notion_id"], record["status"])
            ledger.event(record["request_id"], record["migrated_at"], "Status Changed", "internal",
                         "status-standardization-v1:" + record["request_id"],
                         {"from": record["legacy_status"], "to": record["status"],
                          "actor": "owner-authorized operational schema migration"})


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(pathlib.Path(__file__).with_name("config.json")))
    parser.add_argument("--ingest-only", action="store_true")
    parser.add_argument("--seed")
    parser.add_argument("--resolve-message")
    parser.add_argument("--request-id")
    args = parser.parse_args()
    config = json.loads(pathlib.Path(args.config).read_text())
    if not config.get("enabled"):
        print('{"state":"disabled"}')
        return
    directory = pathlib.Path(config["state_directory"])
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (directory / "worker.lock").open("a") as lock:
        try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('{"state":"busy"}'); return
        ledger = Ledger(directory)
        if args.seed: seed_legacy(ledger, args.seed)
        if args.resolve_message: resolve(ledger, args.resolve_message, args.request_id)
        ledger.import_intake(config["intake_database"], config)
        scan_mail(ledger, config["maildir"], config)
        result = {"state": "completed", "checked_at": utc()}
        result["ordinary_ack"] = send_generic(ledger, config)
        if not args.ingest_only:
            try:
                result["notion"] = Projector(ledger, Notion(config["token_path"]), config).sync()
            except Exception as error:
                # Only fixed error codes are emitted; message contents and credentials stay private.
                code = str(error)
                result["notion"] = {"state": "review", "code": code if
                    __import__("re").fullmatch(r"[a-z_0-9]+", code) else "sync_error"}
        result["events"] = ledger.db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        result["mail_review"] = ledger.db.execute("SELECT COUNT(*) FROM review WHERE resolved_request_id IS NULL").fetchone()[0]
        result["integrity"] = ledger.db.execute("PRAGMA integrity_check").fetchone()[0]
        temporary = directory / "worker-status.json.new"
        temporary.write_text(dumps(result)); temporary.replace(directory / "worker-status.json")
        ledger.db.close()
        if not args.ingest_only and config.get("digest", {}).get("production_enabled"):
            try:
                from digest import scheduled
                digest_result = scheduled(config, Notion(config["token_path"]))
            except Exception:
                digest_result = {"state": "review", "error": "digest_schedule_error"}
            temporary = directory / "digest-status.json.new"
            temporary.write_text(dumps(digest_result)); temporary.replace(directory / "digest-status.json")
            result["digest"] = digest_result
        print(dumps(result))


if __name__ == "__main__":
    main()
