"""Independent, append-only KCAP communication ledger. Python 3.9+, stdlib only."""
import contextlib
import datetime as dt
import hashlib
import html.parser
import json
import os
import pathlib
import re
import sqlite3
import uuid
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses

MAILBOX = "project@koreacentralasia.com"
KINDS = {"New Request", "Automatic Confirmation Sent", "Outgoing Client Communication",
         "Incoming Client Communication", "Status Changed"}
STATUSES = {"New", "In Progress", "Awaiting Response", "Closed"}
ID_RE = re.compile(r"\bKCAP-R-\d{4}-\d{4,12}\b")
NAMESPACE = uuid.UUID("862bb637-4124-49f0-9c9f-314b9b5364bc")


def utc(epoch=None):
    return dt.datetime.fromtimestamp(epoch, dt.timezone.utc).isoformat(timespec="seconds") if epoch is not None else dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def stable_id(key):
    return str(uuid.uuid5(NAMESPACE, key))


class Ledger:
    def __init__(self, directory):
        self.directory = pathlib.Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        (self.directory / "objects").mkdir(mode=0o700, exist_ok=True)
        self.db = sqlite3.connect(str(self.directory / "operations.sqlite"), timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA synchronous=FULL;
        PRAGMA busy_timeout=10000;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS requests(
          request_id TEXT PRIMARY KEY,payload TEXT NOT NULL,company_key TEXT NOT NULL,
          status TEXT NOT NULL CHECK(status IN ('New','In Progress','Awaiting Response','Closed')),
          notion_id TEXT,created_at TEXT NOT NULL,is_test INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS events(
          event_id TEXT PRIMARY KEY,request_id TEXT NOT NULL REFERENCES requests(request_id),
          occurred_at TEXT NOT NULL,event_type TEXT NOT NULL,direction TEXT NOT NULL,
          source_key TEXT UNIQUE NOT NULL,payload TEXT NOT NULL,recorded_at TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
          BEGIN SELECT RAISE(ABORT,'append_only_events'); END;
        CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
          BEGIN SELECT RAISE(ABORT,'append_only_events'); END;
        CREATE TABLE IF NOT EXISTS messages(
          message_key TEXT PRIMARY KEY,fingerprint TEXT NOT NULL,request_id TEXT,
          event_id TEXT,raw_hash TEXT NOT NULL,metadata TEXT NOT NULL,received_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS locations(
          location_key TEXT PRIMARY KEY,message_key TEXT NOT NULL,folder TEXT NOT NULL,uid TEXT);
        CREATE TABLE IF NOT EXISTS review(
          review_id TEXT PRIMARY KEY,reason TEXT NOT NULL,metadata TEXT NOT NULL,
          raw_hash TEXT,recorded_at TEXT NOT NULL,resolved_request_id TEXT);
        CREATE TABLE IF NOT EXISTS entities(
          entity_key TEXT PRIMARY KEY,notion_id TEXT,uncertain INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS projections(
          event_id TEXT PRIMARY KEY,notion_block_id TEXT,uncertain INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS uploads(
          object_hash TEXT PRIMARY KEY,upload_id TEXT,state TEXT NOT NULL DEFAULT 'new');
        CREATE TABLE IF NOT EXISTS generic_outbox(
          message_key TEXT PRIMARY KEY,request_id TEXT,recipient TEXT NOT NULL,
          state TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,
          retry_at INTEGER NOT NULL DEFAULT 0,submitted_at TEXT,error TEXT,
          created_at TEXT NOT NULL,message_id TEXT NOT NULL,raw_hash TEXT);
        CREATE TABLE IF NOT EXISTS cooldowns(recipient TEXT PRIMARY KEY,sent_at REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS metadata(name TEXT PRIMARY KEY,value TEXT NOT NULL);
        """)
        self.db.commit()

    @contextlib.contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def blob(self, content):
        digest = hashlib.sha256(content).hexdigest()
        target = self.directory / "objects" / digest
        try:
            with target.open("xb") as stream:
                stream.write(content)
        except FileExistsError:
            pass
        return digest

    def event(self, request_id, occurred_at, event_type, direction, source_key, payload):
        if event_type not in KINDS or direction not in {"incoming", "outgoing", "internal"}:
            raise ValueError("invalid_event")
        identifier = stable_id(source_key)
        self.db.execute(
            "INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?)",
            (identifier, request_id, occurred_at, event_type, direction, source_key, dumps(payload), utc()))
        return identifier

    def request(self, request_id, payload, created_at, is_test=False, notion_id=None, status="New"):
        # Identity uses the complete supplied identity, never the company name alone.
        identity = "|".join(str(payload.get(k, "")).strip().casefold() for k in
                            ("company_name", "company_country", "company_website", "contact_email"))
        company_key = "KCAP-CO-" + hashlib.sha256(identity.encode()).hexdigest()[:40]
        self.db.execute("INSERT OR IGNORE INTO requests VALUES(?,?,?,?,?,?,?)",
                        (request_id, dumps(payload), company_key, status, notion_id, created_at, int(is_test)))

    def change_status(self, request_id, status, actor, observed_at=None):
        if status not in STATUSES:
            raise ValueError("invalid_status")
        row = self.db.execute("SELECT status FROM requests WHERE request_id=?", (request_id,)).fetchone()
        if not row or row["status"] == status:
            return None
        before = row["status"]
        source = "status:" + request_id + ":" + str(uuid.uuid4())
        self.db.execute("UPDATE requests SET status=? WHERE request_id=?", (status, request_id))
        return self.event(request_id, observed_at or utc(), "Status Changed", "internal", source,
                          {"from": before, "to": status, "actor": actor,
                           "meaning": "explicit operator/Notion status change; never inferred from mail"})

    def review(self, key, reason, metadata, raw_hash=None):
        self.db.execute("INSERT OR IGNORE INTO review VALUES(?,?,?,?,?,NULL)",
                        (stable_id("review:" + key), reason, dumps(metadata), raw_hash, utc()))

    def import_intake(self, intake_path, config):
        """Read the live intake; do not modify its queue, renderer or delivery worker."""
        source = sqlite3.connect("file:" + str(intake_path) + "?mode=ro", uri=True)
        source.row_factory = sqlite3.Row
        allowed = set(config.get("bootstrap_request_ids", []))
        tests = set(config.get("test_request_ids", []))
        for row in source.execute("SELECT * FROM requests ORDER BY seq"):
            if row["seq"] < config["new_requests_from_seq"] and row["request_id"] not in allowed:
                continue
            payload = json.loads(row["payload"])
            with self.transaction():
                self.request(row["request_id"], payload, row["created_at"], row["request_id"] in tests)
                self.event(row["request_id"], row["created_at"], "New Request", "incoming",
                           "request:" + row["request_id"], {"source": "website", "fields": payload})
        if source.execute("SELECT 1 FROM sqlite_master WHERE name='acknowledgements'").fetchone():
            for row in source.execute("""SELECT r.request_id,a.submitted_at FROM acknowledgements a
                 JOIN requests r ON r.seq=a.request_seq WHERE a.mail_state='submitted'"""):
                if not self.db.execute("SELECT 1 FROM requests WHERE request_id=?", (row["request_id"],)).fetchone():
                    continue
                with self.transaction():
                    payload = {"message_id": "<ack-" + row["request_id"] + "@forms.koreacentralasia.com>",
                               "evidence": "live intake outbox: local mail transport accepted",
                               "from": MAILBOX,
                               "to": json.loads(self.db.execute("SELECT payload FROM requests WHERE request_id=?",
                                      (row["request_id"],)).fetchone()[0])["contact_email"]}
                    archived = pathlib.Path(intake_path).parent / "mail-archive" / ("ack-" + row["request_id"] + ".eml")
                    if archived.exists():
                        content = archived.read_bytes()
                        payload["submitted_message"] = {"hash": self.blob(content), "size": len(content),
                            "name": row["request_id"] + "-submitted-message.eml.txt", "content_type": "text/plain"}
                    self.event(row["request_id"], row["submitted_at"], "Automatic Confirmation Sent", "outgoing",
                               "website-ack:" + row["request_id"], payload)
                    sent = dt.datetime.fromisoformat(row["submitted_at"]).timestamp()
                    self.db.execute("""INSERT INTO cooldowns VALUES(?,?) ON CONFLICT(recipient)
                        DO UPDATE SET sent_at=MAX(sent_at,excluded.sent_at)""", (payload["to"].lower(), sent))
        source.close()

    def associate(self, parsed):
        explicit = set(ID_RE.findall(parsed["subject"]))
        known = {row[0] for row in self.db.execute("SELECT request_id FROM requests")}
        if len(explicit) > 1:
            return None, "ambiguous_request_ids"
        if explicit:
            identifier = next(iter(explicit))
            return (identifier, None) if identifier in known else (None, "unknown_request_id")
        candidates = set()
        for reference in re.findall(r"<[^<>\s]+>", parsed["references"]):
            row = self.db.execute("SELECT request_id FROM messages WHERE message_key=?", (reference,)).fetchone()
            if row and row[0]:
                candidates.add(row[0])
            for identifier in known:
                if reference in {"<ack-" + identifier + "@forms.koreacentralasia.com>",
                                 "<" + identifier + "@forms.koreacentralasia.com>"}:
                    candidates.add(identifier)
        if len(candidates) == 1:
            return candidates.pop(), None
        return None, "ambiguous_thread" if candidates else "missing_request_id"

    def ingest(self, raw, folder, location_key, uid, received_at, auto_reply_from=None):
        parsed = parse_message(raw)
        raw_hash = self.blob(raw)
        previous = self.db.execute("SELECT * FROM messages WHERE message_key=?", (parsed["message_key"],)).fetchone()
        with self.transaction():
            self.db.execute("INSERT OR IGNORE INTO locations VALUES(?,?,?,?)",
                            (location_key, parsed["message_key"], folder, uid))
            if previous:
                if previous["fingerprint"] != parsed["fingerprint"]:
                    self.review(location_key, "message_id_content_conflict", parsed["headers"], raw_hash)
                return previous["event_id"]
            # Incoming is trusted only from INBOX, outgoing only from the account's Sent folder.
            direction = "outgoing" if folder == "INBOX.Sent" else "incoming"
            identifier, reason = self.associate(parsed)
            if direction == "incoming" and MAILBOX in parsed["from_addresses"]:
                reason = "internal_service_message"
                identifier = None
            if identifier:
                request = self.db.execute("SELECT payload FROM requests WHERE request_id=?", (identifier,)).fetchone()
                contact = json.loads(request[0])["contact_email"].lower()
                if direction == "incoming" and parsed["from_addresses"] != [contact]:
                    reason, identifier = "sender_needs_review", None
                if direction == "outgoing" and (MAILBOX not in parsed["from_addresses"] or contact not in parsed["to_addresses"]):
                    reason, identifier = "outgoing_recipients_need_review", None
            if identifier and parsed["automatic"] and direction == "incoming":
                reason, identifier = "automatic_mail_needs_review", None
            attachments = []
            for name, mime, content in parsed.pop("attachment_bytes"):
                attachments.append({"name": name, "content_type": mime, "hash": self.blob(content), "size": len(content)})
            parsed["attachments"] = attachments
            parsed["raw_hash"] = raw_hash
            parsed["folder"] = folder
            parsed["uid"] = uid
            parsed["received_at"] = received_at
            event_id = None
            if identifier:
                event_id = self.event(identifier, received_at,
                                      "Outgoing Client Communication" if direction == "outgoing" else "Incoming Client Communication",
                                      direction, "mail:" + parsed["message_key"], parsed)
            elif reason != "internal_service_message":
                self.review(parsed["message_key"], reason, parsed["headers"], raw_hash)
            self.db.execute("INSERT INTO messages VALUES(?,?,?,?,?,?,?)",
                            (parsed["message_key"], parsed["fingerprint"], identifier, event_id, raw_hash,
                             dumps(parsed), received_at))
            # Ordinary confirmations run before Notion projection and never change status.
            if (auto_reply_from and received_at >= auto_reply_from and direction == "incoming"
                    and not parsed["automatic"] and len(parsed["reply_addresses"]) == 1
                    and safe_recipient(parsed["reply_addresses"][0])):
                mid = "<receipt-" + stable_id(parsed["message_key"]) + "@forms.koreacentralasia.com>"
                self.db.execute("""INSERT OR IGNORE INTO generic_outbox
                    (message_key,request_id,recipient,created_at,message_id) VALUES(?,?,?,?,?)""",
                    (parsed["message_key"], identifier, parsed["reply_addresses"][0], received_at, mid))
            return event_id


class TextOnly(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.output = []; self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.skip += 1
        if tag in ("p", "br", "div", "li"): self.output.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.skip = max(0, self.skip - 1)
    def handle_data(self, value):
        if not self.skip: self.output.append(value)


def addresses(message, header):
    return [address.lower() for _, address in getaddresses(message.get_all(header, [])) if address]


def safe_recipient(address):
    if len(address) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_{}|~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,63}", address):
        return False
    local, domain = address.lower().rsplit("@", 1)
    return (domain not in {"koreacentralasia.com", "example.com", "example.org", "example.net"}
            and not domain.endswith((".invalid", ".test", ".example", ".localhost"))
            and not re.match(r"^(mailer-daemon|postmaster|no-?reply)([+._-]|$)", local))


def parse_message(raw):
    message = BytesParser(policy=policy.default).parsebytes(raw)
    subject = str(message.get("Subject", ""))
    attachments = []
    text = []
    html_text = []
    for part in message.walk():
        if part.is_multipart(): continue
        content = part.get_payload(decode=True) or b""
        name = part.get_filename()
        if part.get_content_disposition() == "attachment":
            name = re.sub(r"[\x00-\x1f/\\]", "_", pathlib.PurePath(name or "attachment.bin").name)[:160]
            attachments.append((name, part.get_content_type(), content)); continue
        if part.get_content_disposition() == "inline" and part.get("Content-ID"):
            continue
        if part.get_content_type() in ("text/plain", "text/html"):
            decoded = content.decode(part.get_content_charset() or "utf-8", errors="replace")
            (text if part.get_content_type() == "text/plain" else html_text).append(decoded)
    if not text:
        parser = TextOnly(); parser.feed("\n".join(html_text)); text = ["".join(parser.output)]
    body = "\n".join(text)
    sender = addresses(message, "From")
    targets = addresses(message, "To")
    reply = addresses(message, "Reply-To") or sender
    auto = str(message.get("Auto-Submitted", "")).lower()
    precedence = str(message.get("Precedence", "")).lower()
    automatic = bool((auto and auto != "no") or precedence in {"bulk", "junk", "list", "auto_reply"}
                     or message.get("List-ID") or message.get("List-Unsubscribe")
                     or str(message.get("X-Spam-Flag", "")).lower() == "yes"
                     or str(message.get("X-Spam-Status", "")).lower().startswith("yes")
                     or any(v in str(message.get("X-Auto-Response-Suppress", "")).lower()
                            for v in ("all", "autoreply", "oof"))
                     or str(message.get("Return-Path", "missing")).strip() == "<>")
    headers = {"from": sender, "to": targets, "subject": subject,
               "message_id": str(message.get("Message-ID", "")),
               "date_header": str(message.get("Date", ""))}
    fingerprint = hashlib.sha256(dumps([sender, targets, subject, str(message.get("Date", "")), body,
                                       [(n, hashlib.sha256(b).hexdigest()) for n, _, b in attachments]]).encode()).hexdigest()
    mids = message.get_all("Message-ID", [])
    mid = str(mids[0]).strip() if len(mids) == 1 else ""
    message_key = mid if re.fullmatch(r"<[^<>\s]{1,990}>", mid) else "sha256:" + fingerprint
    return {"message_key": message_key, "fingerprint": fingerprint, "subject": subject,
            "body": body, "from_addresses": sender, "to_addresses": targets,
            "reply_addresses": reply, "automatic": automatic, "headers": headers,
            "references": str(message.get("In-Reply-To", "")) + " " + str(message.get("References", "")),
            "attachment_bytes": attachments}


def scan_mail(ledger, maildir, config):
    maildir = pathlib.Path(maildir)
    for subdir, folder in [("", "INBOX"), (".Sent", "INBOX.Sent")]:
        directory = maildir / subdir
        uidmap = {}
        uidlist = directory / "dovecot-uidlist"
        if uidlist.exists():
            for line in uidlist.read_text(errors="replace").splitlines()[1:]:
                match = re.match(r"^(\d+).*? :(.*)$", line)
                if match: uidmap[match[2].split(":2,")[0]] = match[1]
        for part in ("new", "cur"):
            if not (directory / part).is_dir(): continue
            for file in sorted((directory / part).iterdir()):
                if not file.is_file(): continue
                uid = file.name.split(":2,")[0]
                location = folder + ":" + uid
                if ledger.db.execute("SELECT 1 FROM locations WHERE location_key=?", (location,)).fetchone(): continue
                if file.stat().st_size > config.get("max_raw_bytes", 25000000):
                    with ledger.transaction(): ledger.review(location, "message_too_large", {"folder": folder})
                    continue
                if utc(file.stat().st_mtime) < config["history_from"]:
                    with file.open("rb") as stream:
                        head = BytesParser(policy=policy.default).parse(stream, headersonly=True)
                    candidates = ID_RE.findall(str(head.get("Subject", "")) + " " +
                                              str(head.get("References", "")) + " " + str(head.get("In-Reply-To", "")))
                    known = {r[0] for r in ledger.db.execute("SELECT request_id FROM requests")}
                    if not known.intersection(candidates):
                        with ledger.transaction():
                            ledger.db.execute("INSERT OR IGNORE INTO locations VALUES(?,?,?,?)",
                                              (location, "historical-unrelated", folder, uidmap.get(uid)))
                        continue
                ledger.ingest(file.read_bytes(), folder, location, uidmap.get(uid),
                              utc(file.stat().st_mtime), config.get("ordinary_ack_from"))
