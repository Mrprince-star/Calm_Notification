from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit, unquote
import json
import sys

root = Path(__file__).resolve().parents[1]
pages = [root / "index.html", *sorted((root / "calm-notifications").rglob("*.html"))]
errors = []
class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.refs = []
        self.jsonld = False
        self.data = ""
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        for key in ("href", "src"):
            if a.get(key):
                self.refs.append(a[key])
        if tag == "script" and a.get("type") == "application/ld+json":
            self.jsonld = True
            self.data = ""
    def handle_data(self, data):
        if self.jsonld:
            self.data += data
    def handle_endtag(self, tag):
        if tag == "script" and self.jsonld:
            try:
                json.loads(self.data)
            except ValueError as exc:
                errors.append(f"Invalid JSON-LD: {exc}")
            self.jsonld = False

parsed = {}
for page in pages:
    p = Page()
    p.feed(page.read_text(encoding="utf-8"))
    parsed[page.resolve()] = p
for page, p in parsed.items():
    for ref in p.refs:
        u = urlsplit(ref)
        if u.scheme or u.netloc:
            continue
        path = unquote(u.path)
        target = ((root / path.lstrip("/")) if path.startswith("/") else (page.parent / path)).resolve() if path else page
        if target.is_dir():
            target = target / "index.html"
        if not target.is_relative_to(root) or not target.is_file():
            errors.append(f"{page.relative_to(root)}: missing local target {ref}")
        elif u.fragment and target in parsed and unquote(u.fragment) not in parsed[target].ids:
            errors.append(f"{page.relative_to(root)}: missing anchor {ref}")
if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"Checked {len(pages)} HTML pages for local links and JSON-LD.")
