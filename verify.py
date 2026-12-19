"""Verify the generated public static release without network requests."""
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
from collections import Counter
import json
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent / "dist"
ORIGIN = "https://www.koreacentralasia.com"
LANGS = ("en", "ko", "ru")

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links = []
        self.ids = set()
        self.forms = []
        self.canonicals = []
        self.alternates = {}
        self.lang = None
        self.h1 = 0
        self.feed(source)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang")
        if tag == "h1": self.h1 += 1
        if a.get("id"): self.ids.add(a["id"])
        if tag == "form": self.forms.append(a)
        if tag in ("a", "link", "img", "script"):
            value = a.get("href") if tag in ("a", "link") else a.get("src")
            if value: self.links.append(value)
        if tag == "link" and a.get("rel") == "canonical": self.canonicals.append(a["href"])
        if tag == "link" and a.get("rel") == "alternate": self.alternates[a.get("hreflang")] = a.get("href")

assert ROOT.is_dir(), "Run python build.py first."
parsed = {p.resolve(): Page(p.read_text()) for p in ROOT.rglob("*.html")}
assert len(parsed) == 86, f"Expected 86 HTML pages, got {len(parsed)}"
localized = [p for p in parsed if p.relative_to(ROOT).parts[0] in LANGS]
assert len(localized) == 84, "Expected 84 localized pages"
errors = []
forms = Counter()
for path, page in parsed.items():
    rel = path.relative_to(ROOT)
    source = path.read_text()
    for value in page.links:
        u = urlsplit(value)
        if u.netloc or u.scheme:
            if u.netloc.endswith("chatgpt.site") or "127.0.0.1" in u.netloc:
                errors.append(f"{rel}: preview link {value}")
            continue
        target = (ROOT / unquote(u.path).lstrip("/") if u.path.startswith("/") else path.parent / unquote(u.path)) if u.path else path
        if u.path.endswith("/") or target.is_dir(): target /= "index.html"
        if not target.exists(): errors.append(f"{rel}: missing {value}")
        elif u.fragment and target.resolve() in parsed and u.fragment not in parsed[target.resolve()].ids:
            errors.append(f"{rel}: missing anchor {value}")
    if path in localized:
        locale = rel.parts[0]
        route = "/" + str(rel).removesuffix("index.html")
        assert page.lang == locale, str(rel)
        directory = f"/{locale}/members/"
        assert directory in page.links, f"{rel}: missing directory"
        if route == directory:
            assert not page.forms and f"/{locale}/contact/#enquiry" in page.links
            assert f"/{locale}/showroom/" in page.links
            for other in LANGS:
                assert f"/{other}/members/" in page.links
        assert f"/{locale}/terms/" in page.links, f"{rel}: missing Terms link"
        assert page.h1 == 1, f"{rel}: expected one h1"
        assert page.canonicals == [ORIGIN + route], f"{rel}: canonical mismatch"
        for other in LANGS:
            expected = ORIGIN + "/" + other + route[len(locale)+1:]
            assert page.alternates.get(other) == expected, f"{rel}: {other} alternate mismatch"
        assert 'name="robots" content="index,follow"' in source, f"{rel}: not public"
        assert "connect-src https://forms.koreacentralasia.com" in source and "form-action 'none'" in source, f"{rel}: missing scoped form policy"
        assert 'data-theme-toggle' in source and 'id="ui-labels"' in source, str(rel)
    for form in page.forms:
        if "data-mailto" not in form: continue
        assert form["data-mailto"] == "project@koreacentralasia.com", str(rel)
        assert form.get("data-endpoint") == "https://forms.koreacentralasia.com/website-enquiry.php", str(rel)
        assert form.get("data-consent-version") == "website-forms-2026-12-05", str(rel)
        assert 'name="privacy_consent" required' in source, str(rel)
        assert form.get("action") in (None, "#"), str(rel)
        forms[form.get("data-intake", "contact")] += 1
assert not errors, "\n".join(errors)
assert dict(forms) == {"contact":3,"showroom_offer":3,"business_landing":3,"project_interest":24}, forms
assert not list(ROOT.rglob("*.php")), "Server code must not be deployed"
assert not list(ROOT.rglob("*.json")), "Raw source data must not be deployed"
assert not (ROOT / "admin").exists(), "Legacy editor must not be deployed"
for path in (ROOT / "assets").glob("*.js"):
    source = path.read_text()
    for transport in ("fetch(", "XMLHttpRequest", "sendBeacon("):
        if path.name == "release-mail-v1.js":
            assert transport != "fetch(" or source.count("fetch(") == 1
            assert "https://forms.koreacentralasia.com/website-enquiry.php" in source
            assert "credentials:\'omit\'" in source
            assert "sessionStorage" in source and "SHA-256" in source
        else:
            assert transport not in source, f"{path.name}: unexpected network submission"
robots = (ROOT / "robots.txt").read_text()
assert "Disallow: /\n" not in robots and ORIGIN + "/sitemap.xml" in robots
sitemap = ET.parse(ROOT / "sitemap.xml")
locations = [e.text for e in sitemap.getroot().iter() if e.tag.endswith("}loc")]
assert set(locations) == {parsed[p].canonicals[0] for p in localized}
assert len(locations) == 84 and all(u.startswith(ORIGIN + "/") for u in locations)
print(json.dumps({"localized_pages":len(localized),"html_pages":len(parsed),"forms":dict(forms),"broken_links":errors,"canonical_domain":ORIGIN,"transport":"durable aHost intake and fixed project mailbox notifications"}, indent=2))

