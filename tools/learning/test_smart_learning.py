#!/usr/bin/env python3
"""Static and JavaScript syntax checks for the first Group 2 Smart Learning lesson."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "learn-group2.html"
HOME = ROOT / "index.html"
REQUIRED_IDS = {
    "headline", "learn", "apply", "test", "remember", "options",
    "analysis", "retry", "flashQuestion", "flashAnswer", "reveal",
    "hard", "known", "due", "lang",
}

class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.links = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])

html = PAGE.read_text(encoding="utf-8")
home = HOME.read_text(encoding="utf-8")
audit = Audit()
audit.feed(html)
assert len(audit.ids) == len(set(audit.ids)), "Duplicate HTML id found"
missing = REQUIRED_IDS - set(audit.ids)
assert not missing, f"Missing required UI elements: {sorted(missing)}"
assert 'href="learn-group2.html"' in home, "Home page does not link to the lesson"
for href in audit.links:
    if href.endswith(".html") and not href.startswith(("http://", "https://")):
        assert (ROOT / href).is_file(), f"Broken local page link: {href}"
assert "data-te=" in html and "te:{" in html, "Bilingual content missing"
assert '"sul_rev"' in html and '"sul_fc"' in html, "Existing revision stores are not reused"
assert "i===2" in html and "n===2" in html, "Correct answer and feedback indices are inconsistent"
assert "saveAttempt(n===2)" in html, "Quiz result is not saved to revision tracking"
assert "Option analysis" in html and "q.whyTe" in html, "Per-option bilingual explanations missing"
assert "localStorage" in html, "Local revision persistence missing"

scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
assert len(scripts) == 1, f"Expected one inline script, found {len(scripts)}"
with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as f:
    f.write(scripts[0])
    js_path = f.name
try:
    subprocess.run(["node", "--check", js_path], check=True)
finally:
    Path(js_path).unlink(missing_ok=True)

print("Smart Learning checks passed: HTML IDs, local links, bilingual copy, answer mapping, revision stores and JavaScript syntax.")
