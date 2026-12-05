"""Fresh, validated operational snapshot. Standard library; no stale fallback."""
import datetime as dt
import json
import pathlib
import re
import sqlite3
import time
from zoneinfo import ZoneInfo
from store import Ledger, STATUSES, KINDS, utc, dumps

TZ = ZoneInfo("Asia/Tashkent")
CHANNELS = {"project_interest": "Projects", "showroom_offer": "Showroom",
            "business_landing": "Business Landing", "contact": "Contact"}
MAIL_KINDS = {"Automatic Confirmation Sent", "Outgoing Client Communication", "Incoming Client Communication"}
HEADERS = {
    "Companies": ["Company ID", "Company Name", "Country", "Website", "Request Count", "Notion URL"],
    "Requests": ["Request ID", "Company ID", "Company Name", "Received At", "Direction", "Contact Name",
                 "Contact Email", "Language", "Object ID", "Subject", "Request Details", "Offer Type",
                 "Offer Category", "Offer URL", "Service Mode", "Status", "Owner", "Next Action", "Due Date",
                 "Last Communication", "Close Result", "Notion URL"],
    "Communications": ["Request ID", "Event At", "Event Type", "Summary", "Delivery / Match", "Original Reference"]}


class ReportError(RuntimeError):
    pass


def iso(value):
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError()
        return parsed.astimezone(dt.timezone.utc)
    except (ValueError, TypeError, AttributeError):
        raise ReportError("invalid_source_timestamp") from None


def text_prop(properties, name):
    value = properties.get(name)
    if not isinstance(value, dict):
        raise ReportError("notion_required_property_missing")
    kind = value.get("type")
    if kind not in {"title", "rich_text"}:
        raise ReportError("notion_property_type_changed")
    return "".join(x.get("plain_text", x.get("text", {}).get("content", "")) for x in value.get(kind, []))


def legacy(payload, name):
    p = payload.get("legacy_properties", {}).get(name)
    if isinstance(p, dict):
        if p.get("type") in {"title", "rich_text"}:
            return text_prop({name: p}, name)
        return p.get(p.get("type"), "") or ""
    return p or ""


def notion_url(identifier, block=None):
    value = "https://app.notion.com/p/" + identifier.replace("-", "")
    return value + ("#" + block.replace("-", "") if block else "")


def migrate(db):
    # Existing intake/ledger schemas remain untouched; this is the same SQLite file.
    db.executescript("""
    CREATE TABLE IF NOT EXISTS companies(company_id TEXT PRIMARY KEY,notion_id TEXT UNIQUE NOT NULL,
      name TEXT NOT NULL,country TEXT NOT NULL,website TEXT NOT NULL,origin TEXT NOT NULL,verified_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS request_company_links(request_id TEXT PRIMARY KEY,company_id TEXT NOT NULL,
      preliminary_key TEXT NOT NULL,verified_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS operational_state(request_id TEXT PRIMARY KEY,notion_id TEXT NOT NULL,
      properties TEXT NOT NULL,verified_at TEXT NOT NULL,notion_edited_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS register_runs(generation_id TEXT PRIMARY KEY,idempotency_key TEXT UNIQUE NOT NULL,
      fingerprint TEXT NOT NULL,mode TEXT NOT NULL,state TEXT NOT NULL,created_at TEXT NOT NULL,
      snapshot_at TEXT,path TEXT,sha256 TEXT,result TEXT,error TEXT);
    CREATE TABLE IF NOT EXISTS service_nonces(client_id TEXT NOT NULL,nonce TEXT NOT NULL,created_at INTEGER NOT NULL,
      PRIMARY KEY(client_id,nonce));
    CREATE TABLE IF NOT EXISTS consumer_deliveries(consumer TEXT NOT NULL,target TEXT NOT NULL,item_id TEXT NOT NULL,
      state TEXT NOT NULL,external_id TEXT,updated_at TEXT NOT NULL,PRIMARY KEY(consumer,target,item_id));
    CREATE TABLE IF NOT EXISTS digest_runs(run_id TEXT PRIMARY KEY,mode TEXT NOT NULL,period_start TEXT NOT NULL,
      period_end TEXT NOT NULL,state TEXT NOT NULL,created_at TEXT NOT NULL,result TEXT,error TEXT,
      UNIQUE(mode,period_start,period_end));
    """)
    # Upgrade existing delivery records in the same ledger; concurrent CLI calls serialize here.
    db.execute("BEGIN IMMEDIATE")
    try:
        fields = {row[1] for row in db.execute("PRAGMA table_info(consumer_deliveries)")}
        if "retry_at" not in fields:
            db.execute("ALTER TABLE consumer_deliveries ADD COLUMN retry_at INTEGER")
        if "claim_token" not in fields:
            db.execute("ALTER TABLE consumer_deliveries ADD COLUMN claim_token TEXT")
    except Exception:
        db.rollback()
        raise
    db.commit()


def all_pages(notion, source):
    result = []
    cursor = None
    seen = set()
    for _ in range(100):
        payload = {"page_size": 100}
        if cursor:
            payload["start_cursor"] = cursor
        try:
            response = notion.request("POST", "data_sources/" + source + "/query", payload)
        except Exception:
            raise ReportError("notion_source_unavailable") from None
        if not isinstance(response.get("results"), list):
            raise ReportError("notion_source_incomplete")
        result.extend(response["results"])
        if not response.get("has_more"):
            return result
        cursor = response.get("next_cursor")
        if not cursor or cursor in seen:
            raise ReportError("notion_pagination_incomplete")
        seen.add(cursor)
    raise ReportError("notion_source_too_large")


class SnapshotSource:
    def __init__(self, config, notion):
        self.config, self.notion = config, notion

    def collect(self, mode):
        if mode not in {"test", "production"}:
            raise ReportError("invalid_mode")
        started = utc()
        path = pathlib.Path(self.config["state_directory"]) / "operations.sqlite"
        if not path.is_file():
            raise ReportError("server_database_unavailable")
        if self.config.get("reports_check_worker_health", True):
            try:
                health = json.loads(path.with_name("worker-status.json").read_text())
                if health.get("integrity") != "ok" or health.get("state") != "completed" or (
                    dt.datetime.now(dt.timezone.utc) - iso(health["checked_at"])).total_seconds() > 180:
                    raise ValueError()
            except Exception:
                raise ReportError("server_sync_not_current") from None
        try:
            db = sqlite3.connect("file:" + str(path) + "?mode=ro", uri=True)
            db.row_factory = sqlite3.Row
            db.execute("BEGIN")
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ReportError("server_integrity_failed")
            requests = [dict(r) for r in db.execute("SELECT * FROM requests ORDER BY created_at,request_id")]
            events = [dict(r) for r in db.execute("SELECT rowid AS sequence,* FROM events ORDER BY rowid")]
            projections = {r["event_id"]: r["notion_block_id"] for r in db.execute("SELECT * FROM projections")}
            reviews = [dict(r) for r in db.execute("SELECT rowid AS sequence,* FROM review")]
            db.close()
        except sqlite3.Error:
            raise ReportError("server_database_unavailable") from None
        by_id = {r["request_id"]: r for r in requests}
        if len(by_id) != len(requests) or len({e["event_id"] for e in events}) != len(events):
            raise ReportError("duplicate_server_identity")
        remote = all_pages(self.notion, self.config["requests_source"])
        company_pages = all_pages(self.notion, self.config["companies_source"])
        remote_by_id, company_by_page, company_keys = {}, {}, set()
        for page in remote:
            identifier = text_prop(page["properties"], "ID заявки")
            if not identifier or identifier in remote_by_id:
                raise ReportError("duplicate_notion_request_id")
            remote_by_id[identifier] = page
        if set(remote_by_id) != set(by_id):
            raise ReportError("request_inventory_not_reconciled")
        for page in company_pages:
            props = page["properties"]
            key = text_prop(props, "Ключ компании")
            if not key or key in company_keys:
                raise ReportError("company_identity_not_reconciled")
            company_keys.add(key)
            company_by_page[page["id"].replace("-", "")] = (key, page)
        ignored = self.config.get("reports_ignored_intake_request_ids", {})
        try:
            intake = sqlite3.connect("file:" + self.config["intake_database"] + "?mode=ro", uri=True)
            unknown = [r[0] for r in intake.execute("SELECT request_id FROM requests")
                       if r[0] not in by_id and r[0] not in ignored]
            intake.close()
        except sqlite3.Error:
            raise ReportError("intake_database_unavailable") from None
        if mode == "production" and unknown:
            raise ReportError("historical_intake_needs_review")
        selected, canonical, links, operational = [], {}, {}, {}
        for rid, row in by_id.items():
            page = remote_by_id[rid]
            props = page["properties"]
            if page["id"].replace("-", "") != (row["notion_id"] or "").replace("-", ""):
                raise ReportError("request_page_identity_changed")
            required = {"Статус", "Ответственный", "Следующий шаг", "Срок", "Результат закрытия", "Компания", "Тестовая запись", "Синхронизация"}
            if not required.issubset(props):
                raise ReportError("notion_required_property_missing")
            test = bool(props["Тестовая запись"].get("checkbox"))
            if test != bool(row["is_test"]):
                raise ReportError("test_flag_not_reconciled")
            status = (props["Статус"].get("status") or {}).get("name")
            if status not in STATUSES:
                raise ReportError("unexpected_operational_status")
            relations = props["Компания"].get("relation", [])
            if props["Компания"].get("has_more") or len(relations) != 1:
                raise ReportError("company_relation_needs_review")
            cid_page = relations[0]["id"].replace("-", "")
            if cid_page not in company_by_page:
                raise ReportError("company_source_incomplete")
            cid, company = company_by_page[cid_page]
            payload = json.loads(row["payload"])
            cp = company["properties"]
            profile = canonical.setdefault(cid, {"company_id": cid, "notion_id": company["id"],
                "name": "", "country": "", "website": "", "origin": "server_form"})
            for key, raw_name, notion_name in [("name", "company_name", "Компания"), ("country", "company_country", "Страна"),
                                              ("website", "company_website", "Домен")]:
                value = payload.get(raw_name, "") or ""
                if not value and payload.get("legacy_properties"):
                    value = (cp[notion_name].get("url") or "") if key == "website" else text_prop(cp, notion_name)
                    profile["origin"] = "verified_legacy_import"
                if value and profile[key] and value.strip().rstrip("/").casefold() != profile[key].strip().rstrip("/").casefold():
                    raise ReportError("conflicting_company_primary_data")
                if value:
                    profile[key] = value
            links[rid] = cid
            owners = props["Ответственный"].get("people", [])
            if any(not p.get("name") for p in owners):
                raise ReportError("owner_name_unavailable")
            state = {"status": status, "owner": "; ".join(p["name"] for p in owners),
                     "owner_ids": [p["id"] for p in owners], "next_action": text_prop(props, "Следующий шаг"),
                     "due": props["Срок"].get("date"), "close_result": text_prop(props, "Результат закрытия"),
                     "sync": (props["Синхронизация"].get("select") or {}).get("name"), "is_test": test,
                     "notion_edited_at": page.get("last_edited_time", started)}
            operational[rid] = state
            if test == (mode == "test"):
                selected.append(dict(row, data=payload, company_id=cid, operational=state))
        wanted = {r["request_id"] for r in selected}
        selected_events = [e for e in events if e["request_id"] in wanted]
        if any(e["event_type"] not in KINDS or e["direction"] not in {"incoming", "outgoing", "internal"} for e in selected_events):
            raise ReportError("unexpected_event_schema")
        for r in selected:
            if not canonical[r["company_id"]]["name"]:
                raise ReportError("company_name_missing")
            iso(r["created_at"])
        for e in selected_events:
            iso(e["occurred_at"])
        ended = utc()
        if (iso(ended) - iso(started)).total_seconds() > self.config.get("report_max_capture_seconds", 120):
            raise ReportError("source_capture_too_old")
        # Save only a completely validated source read. This never replaces an unavailable live read.
        ledger = Ledger(path.parent)
        migrate(ledger.db)
        with ledger.transaction():
            for profile in canonical.values():
                ledger.db.execute("INSERT OR REPLACE INTO companies VALUES(?,?,?,?,?,?,?)",
                    (profile["company_id"], profile["notion_id"], profile["name"], profile["country"], profile["website"], profile["origin"], ended))
            for rid, cid in links.items():
                ledger.db.execute("INSERT OR REPLACE INTO request_company_links VALUES(?,?,?,?)", (rid, cid, by_id[rid]["company_key"], ended))
                ledger.db.execute("INSERT OR REPLACE INTO operational_state VALUES(?,?,?,?,?)",
                    (rid, by_id[rid]["notion_id"], dumps(operational[rid]), ended, operational[rid]["notion_edited_at"]))
        ledger.db.close()
        review_selected = [r for r in reviews if not r["resolved_request_id"] and
                           bool(json.loads(r["metadata"]).get("is_test", False)) == (mode == "test")]
        return {"mode": mode, "capture_started_at": started, "snapshot_at": ended, "requests": selected,
                "companies": canonical, "events": selected_events, "projections": projections,
                "reviews": reviews, "open_reviews": review_selected,
                "historical_intake_pending": unknown, "event_watermark": max([e["sequence"] for e in events] or [0])}


def communication_summary(event, snapshot):
    payload = json.loads(event["payload"])
    kind, rid = event["event_type"], event["request_id"]
    if kind == "New Request":
        summary, delivery = "New enquiry registered", "Durably stored"
    elif kind == "Status Changed":
        summary = str(payload.get("from", "")) + " → " + str(payload.get("to", ""))
        delivery = "Operator status change" if not event["source_key"].startswith("status-standardization-") else "Legacy status normalization"
    elif kind == "Automatic Confirmation Sent":
        summary, delivery = "Automatic receipt confirmation", "Local transport accepted; inbox delivery not inferred"
    else:
        summary = "Client message received" if event["direction"] == "incoming" else "Client communication sent"
        manual = any(r["resolved_request_id"] == rid and r["raw_hash"] == payload.get("raw_hash") for r in snapshot["reviews"])
        if manual:
            delivery = "Manually matched"
        elif rid in payload.get("subject", ""):
            delivery = "Matched by Request ID"
        else:
            delivery = "Matched by References"
        if event["direction"] == "outgoing":
            delivery = "Sent folder; " + delivery.lower()
    request = next(r for r in snapshot["requests"] if r["request_id"] == rid)
    block = snapshot["projections"].get(event["event_id"])
    reference = notion_url(request["notion_id"], block) if block else "Event ID: " + event["event_id"]
    return [rid, event["occurred_at"], kind, summary, delivery, reference]


def rows(snapshot):
    requests, companies, communications = [], [], []
    counts = {}
    last = {}
    for event in snapshot["events"]:
        if event["event_type"] in MAIL_KINDS:
            rid = event["request_id"]
            if rid not in last or iso(event["occurred_at"]) > iso(last[rid]):
                last[rid] = event["occurred_at"]
    for r in snapshot["requests"]:
        p, state, rid, cid = r["data"], r["operational"], r["request_id"], r["company_id"]
        counts[cid] = counts.get(cid, 0) + 1
        channel = CHANNELS.get(p.get("request_type"))
        if channel is None:
            raise ReportError("unknown_request_direction")
        due = (state["due"] or {}).get("end") or (state["due"] or {}).get("start")
        requests.append([rid, cid, snapshot["companies"][cid]["name"], r["created_at"], channel,
            p.get("contact_name") or legacy(p, "Контактное лицо"), p.get("contact_email", ""), p.get("language", ""),
            p.get("project_id") or legacy(p, "ID объекта"),
            p.get("project_title") or p.get("offer_name") or p.get("topic") or p.get("service_mode") or channel + " enquiry",
            p.get("message") or p.get("offer_description") or legacy(p, "Сообщение"), p.get("offer_type", ""),
            p.get("category", ""), p.get("offer_url", ""), p.get("service_mode", ""), state["status"], state["owner"],
            state["next_action"], due, last.get(rid), state["close_result"], notion_url(r["notion_id"])])
    for cid in sorted(counts):
        c = snapshot["companies"][cid]
        companies.append([cid, c["name"], c["country"], c["website"], counts[cid], notion_url(c["notion_id"])])
    for event in sorted(snapshot["events"], key=lambda e: (iso(e["occurred_at"]), e["event_id"])):
        communications.append(communication_summary(event, snapshot))
    result = {"Companies": companies, "Requests": requests, "Communications": communications}
    if any(len(row) != len(HEADERS[name]) for name, data in result.items() for row in data):
        raise ReportError("register_column_mismatch")
    return result
