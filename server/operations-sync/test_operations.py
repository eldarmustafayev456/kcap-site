import copy
import json
import pathlib
import sqlite3
import tempfile
import unittest
import uuid
from email.message import EmailMessage
from email.policy import SMTP
from store import Ledger, parse_message, utc, MAILBOX, stable_id
from notion_sync import Projector, NotionError
from worker import send_generic

RID = "KCAP-R-2026-1000007"
CLIENT = "person@client.example.edu"
PAYLOAD = {"request_type": "contact", "language": "ru", "company_name": "TEST Operations",
           "company_country": "TEST", "company_website": "", "contact_name": "TEST Contact",
           "contact_email": CLIENT, "message": "TEST request"}


def message(identifier="<client-message@client.example.edu>", subject=None, sender=CLIENT,
            to=MAILBOX, body="TEST reply", references=None, automatic=False, attachment=False):
    m = EmailMessage(policy=SMTP)
    m["From"] = sender; m["To"] = to
    m["Subject"] = subject or "[" + RID + "] TEST"
    m["Message-ID"] = identifier
    m["Date"] = "Sat, 05 Dec 2026 20:17:00 +0500"
    if references: m["In-Reply-To"] = references
    if automatic: m["Auto-Submitted"] = "auto-replied"
    m.set_content(body)
    if attachment:
        m.add_attachment(b"TEST document; no commercial terms.\n", maintype="text", subtype="plain", filename="test-document.txt")
    return m.as_bytes()


class FakeNotion:
    def __init__(self):
        self.pages = {}; self.blocks = {}; self.files = {}; self.writes = []
        self.lose_create = False; self.lose_append = False

    def query(self, source, prop, value, kind="rich_text"):
        result = []
        for page in self.pages.values():
            if page["source"] != source: continue
            actual = page["properties"].get(prop, {}).get(kind)
            if isinstance(actual, list):
                actual = "".join(x.get("text", {}).get("content", "") for x in actual)
            if actual == value: result.append(page)
        if len(result) > 1: raise NotionError("duplicate_identity_needs_review")
        return result

    def children(self, block):
        return copy.deepcopy(self.blocks.get(block, []))

    def upload(self, content, name, content_type):
        identifier = str(uuid.uuid4())
        self.files[identifier] = {"id": identifier, "status": "pending", "name": name}
        return identifier

    def send_upload(self, identifier, content, name, content_type):
        self.files[identifier]["status"] = "uploaded"; return self.files[identifier]

    def request(self, method, path, payload=None, **kwargs):
        self.writes.append((method, path, copy.deepcopy(payload)))
        if method == "POST" and path == "pages":
            identifier = str(uuid.uuid4())
            page = {"id": identifier, "source": payload["parent"]["data_source_id"],
                    "properties": copy.deepcopy(payload["properties"])}
            self.pages[identifier] = page
            self.blocks[identifier] = copy.deepcopy(payload.get("children", []))
            if self.lose_create:
                self.lose_create = False; raise NotionError("notion_ambiguous")
            return page
        if path.startswith("pages/"):
            identifier = path.split("/")[1]
            if method == "PATCH": self.pages[identifier]["properties"].update(copy.deepcopy(payload["properties"]))
            return copy.deepcopy(self.pages[identifier])
        if method == "PATCH" and path.startswith("blocks/"):
            identifier = path.split("/")[1]
            children = copy.deepcopy(payload["children"])
            for child in children:
                child["id"] = str(uuid.uuid4())
                self.blocks[child["id"]] = child[child["type"]].pop("children", [])
            self.blocks.setdefault(identifier, []).extend(children)
            if self.lose_append:
                self.lose_append = False; raise NotionError("notion_ambiguous")
            return {"results": children}
        if path.startswith("file_uploads/"):
            return self.files[path.split("/")[1]]
        raise RuntimeError("unexpected fake endpoint")


class OperationsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.temp.name)
        with self.ledger.transaction():
            self.ledger.request(RID, PAYLOAD, utc(), True)
            self.ledger.event(RID, utc(), "New Request", "incoming", "request:" + RID, {"fields": PAYLOAD})
        self.config = {"companies_source": "companies", "requests_source": "requests",
                       "ordinary_ack_enabled": True, "ordinary_ack_from": "2026-12-05T00:00:00+00:00",
                       "ordinary_ack_body": "TEST confirmation / ТЕСТ / 테스트"}

    def tearDown(self):
        self.ledger.db.close(); self.temp.cleanup()

    def ingest(self, raw, location="INBOX:first", folder="INBOX"):
        return self.ledger.ingest(raw, folder, location, "16", utc(), self.config["ordinary_ack_from"])

    def test_message_replay_deduplicates_across_folders(self):
        raw = message()
        one = self.ingest(raw); two = self.ingest(raw, "INBOX:copy")
        self.assertEqual(one, two)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM messages").fetchone()[0], 1)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 2)

    def test_same_message_id_changed_content_is_reviewed(self):
        self.ingest(message()); self.ingest(message(body="changed"), "INBOX:changed")
        self.assertEqual(self.ledger.db.execute("SELECT reason FROM review").fetchone()[0], "message_id_content_conflict")
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 2)

    def test_reference_links_reply_without_subject_id(self):
        event = self.ingest(message(subject="Re: hello", references="<ack-" + RID + "@forms.koreacentralasia.com>"))
        self.assertIsNotNone(event)

    def test_two_request_ids_require_review(self):
        self.assertIsNone(self.ingest(message(subject=RID + " KCAP-R-2026-1000008")))
        self.assertEqual(self.ledger.db.execute("SELECT reason FROM review").fetchone()[0], "ambiguous_request_ids")

    def test_unknown_request_never_creates_card_or_events(self):
        self.ingest(message(subject="[KCAP-R-2026-9999999] test"))
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM requests").fetchone()[0], 1)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)

    def test_wrong_sender_needs_operator(self):
        self.ingest(message(sender="another@client.example.edu"))
        self.assertEqual(self.ledger.db.execute("SELECT reason FROM review").fetchone()[0], "sender_needs_review")

    def test_auto_reply_not_counted_as_client_reply(self):
        self.ingest(message(automatic=True))
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM generic_outbox").fetchone()[0], 0)

    def test_internal_notification_never_generates_reply(self):
        self.ingest(message(sender=MAILBOX, automatic=True))
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM generic_outbox").fetchone()[0], 0)

    def test_outgoing_with_attachment_is_archived(self):
        identifier = self.ingest(message(sender=MAILBOX, to=CLIENT, attachment=True), "Sent:first", "INBOX.Sent")
        row = self.ledger.db.execute("SELECT * FROM events WHERE event_id=?", (identifier,)).fetchone()
        self.assertEqual(row["event_type"], "Outgoing Client Communication")
        payload = json.loads(row["payload"])
        self.assertEqual(payload["attachments"][0]["name"], "test-document.txt")
        self.assertTrue((pathlib.Path(self.temp.name) / "objects" / payload["raw_hash"]).is_file())

    def test_mail_never_changes_commercial_status(self):
        with self.ledger.transaction(): self.ledger.change_status(RID, "Closed", "TEST operator")
        self.ingest(message())
        self.ingest(message(sender=MAILBOX, to=CLIENT, identifier="<outgoing@test>"), "Sent:second", "INBOX.Sent")
        self.assertEqual(self.ledger.db.execute("SELECT status FROM requests").fetchone()[0], "Closed")

    def test_events_are_append_only(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.ledger.db.execute("UPDATE events SET direction='outgoing'")
        self.ledger.db.rollback()
        with self.assertRaises(sqlite3.IntegrityError): self.ledger.db.execute("DELETE FROM events")
        self.ledger.db.rollback()

    def test_generic_confirmation_exactly_one_accepted_submission(self):
        self.ingest(message()); calls = []
        transport = lambda address, raw: calls.append((address, raw)) or True
        send_generic(self.ledger, self.config, transport); send_generic(self.ledger, self.config, transport)
        self.assertEqual(len(calls), 1)
        parsed = parse_message(calls[0][1])
        self.assertTrue(parsed["automatic"])
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events WHERE event_type='Automatic Confirmation Sent'").fetchone()[0], 1)

    def test_generic_repeat_interval(self):
        self.ingest(message()); calls = []
        transport = lambda address, raw: calls.append(address) or True
        send_generic(self.ledger, self.config, transport)
        self.ingest(message(identifier="<second@test>"), "INBOX:second")
        send_generic(self.ledger, self.config, transport)
        self.assertEqual(len(calls), 1)

    def test_generic_uncertain_transport_does_not_resend(self):
        self.ingest(message())
        def failed(*args): raise TimeoutError()
        send_generic(self.ledger, self.config, failed)
        calls = []
        send_generic(self.ledger, self.config, lambda *a: calls.append(a) or True)
        self.assertEqual(calls, [])
        self.assertEqual(self.ledger.db.execute("SELECT state FROM generic_outbox").fetchone()[0], "review")

    def test_projection_and_file_upload_replay(self):
        self.ingest(message(attachment=True))
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        result = projector.sync()
        self.assertEqual(result["pending"], 0)
        self.assertEqual(len(fake.pages), 2)
        projector.sync()
        self.assertEqual(len(fake.pages), 2)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM projections").fetchone()[0], 2)
        self.assertEqual(len(fake.files), 2)

    def test_lost_create_response_adopts_existing_page(self):
        fake = FakeNotion(); fake.lose_create = True
        projector = Projector(self.ledger, fake, self.config)
        self.assertTrue(projector.sync()["review"])
        projector.sync()
        self.assertEqual(len(fake.pages), 2)

    def test_lost_append_response_adopts_existing_block(self):
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        projector.sync()
        self.ingest(message())
        fake.lose_append = True
        self.assertTrue(projector.sync()["review"])
        result = projector.sync()
        self.assertEqual(result["pending"], 0)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM projections").fetchone()[0], 2)

    def test_explicit_notion_status_change_is_logged_and_not_overwritten(self):
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        projector.sync()
        page = next(p for p in fake.pages.values() if p["source"] == "requests")
        page["properties"]["Статус"] = {"status": {"name": "Awaiting Response"}}
        self.ingest(message()); projector.sync()
        self.assertEqual(page["properties"]["Статус"]["status"]["name"], "Awaiting Response")
        self.assertEqual(self.ledger.db.execute("SELECT status FROM requests").fetchone()[0], "Awaiting Response")
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM events WHERE event_type='Status Changed'").fetchone()[0], 1)
        for method, path, payload in fake.writes:
            if method == "PATCH" and path.startswith("pages/"):
                self.assertNotIn("Статус", payload["properties"])

    def test_same_contact_can_represent_two_distinct_companies(self):
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        projector.sync()
        other = dict(PAYLOAD, company_name="TEST Other Company")
        with self.ledger.transaction():
            self.ledger.request("KCAP-R-2026-1000008", other, utc(), True)
        self.assertEqual(projector.sync()["review"], [])
        self.assertEqual(sum(p["source"] == "companies" for p in fake.pages.values()), 2)

    def test_large_attachment_keeps_history_and_following_messages(self):
        self.config["notion_file_max_bytes"] = 20
        self.ingest(message(attachment=True))
        self.ingest(message(identifier="<following@test>", body="Following reply"), "INBOX:following")
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        self.assertEqual(projector.sync()["pending"], 0)
        self.assertEqual(self.ledger.db.execute("SELECT COUNT(*) FROM projections").fetchone()[0], 3)
        page = next(p for p in fake.pages.values() if p["source"] == "requests")
        self.assertEqual(page["properties"]["Синхронизация"]["select"]["name"], "Review")
        self.assertEqual(page["properties"]["Статус"]["status"]["name"], "New")

    def test_one_notion_failure_does_not_stop_other_requests(self):
        fake = FakeNotion(); projector = Projector(self.ledger, fake, self.config)
        projector.sync()
        first = next(p for p in fake.pages.values() if p["source"] == "requests")
        first["properties"]["Статус"] = {"status": {"name": "unsupported"}}
        with self.ledger.transaction():
            self.ledger.request("KCAP-R-2026-1000008", PAYLOAD, utc(), True)
        self.assertEqual(len(projector.sync()["review"]), 1)
        self.assertEqual(sum(p["source"] == "requests" for p in fake.pages.values()), 2)

    def test_html_mail_is_text_only_and_does_not_execute(self):
        m = EmailMessage(); m["From"] = CLIENT; m["To"] = MAILBOX; m["Subject"] = RID
        m.set_content("<p>visible</p><script>secretAction()</script>", subtype="html")
        body = parse_message(m.as_bytes())["body"]
        self.assertIn("visible", body); self.assertNotIn("secretAction", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
