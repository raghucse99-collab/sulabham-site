#!/usr/bin/env python3
"""Smoke-test bilingual current-affairs diagram cards in Chromium."""
import asyncio
import base64
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "daily"))
import make_day as daily

B = lambda en, te: {"en": en, "te": te}
PICS = [
    {"type": "flow", "h": B("Execution flow", "అమలు విధానం"), "items": [
        {"i": "1", "t": B("Review", "సమీక్ష")}, {"i": "2", "t": B("Approval", "ఆమోదం")}, {"i": "3", "t": B("Monitoring", "పర్యవేక్షణ")}]},
    {"type": "timeline", "h": B("Key dates", "ముఖ్య తేదీలు"), "items": [
        {"y": "2024", "t": B("Proposal", "ప్రతిపాదన")}, {"y": "2025", "t": B("Implementation", "అమలు")}]},
    {"type": "compare", "h": B("Compare", "పోలిక"),
     "a": {"h": B("Before", "ముందు"), "l": [B("Old process", "పాత విధానం")]},
     "b": {"h": B("After", "తర్వాత"), "l": [B("New process", "కొత్త విధానం")]}},
    {"type": "bars", "h": B("Allocation", "కేటాయింపు"), "items": [
        {"t": B("Health", "ఆరోగ్యం"), "v": 80, "vl": "80"}, {"t": B("Education", "విద్య"), "v": 60, "vl": "60"}]},
    {"type": "dots", "h": B("Distribution", "పంపిణీ"), "groups": [
        {"t": B("Group A", "గ్రూప్ A"), "n": 4, "color": "#1d4f91"}]},
    {"type": "mindmap", "h": B("Key factors", "ముఖ్య అంశాలు"), "c": B("Policy", "విధానం"), "br": [
        {"t": B("Design", "రూపకల్పన"), "l": [B("Rules", "నియమాలు")]},
        {"t": B("Delivery", "అమలు"), "l": [B("Services", "సేవలు")]},
        {"t": B("Review", "సమీక్ష"), "l": [B("Results", "ఫలితాలు")]}]},
    {"type": "map", "h": B("Map preview", "పటం"), "src": "data:image/svg+xml;base64,{m}"},
]
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="240"><rect width="560" height="240" fill="#dcebf5"/><circle cx="280" cy="120" r="70" fill="#1d4f91"/></svg>'
MAP_SRC = base64.b64encode(SVG.encode()).decode()

async def main():
    for lang in ("en", "te"):
        pics = [dict(p) for p in PICS]
        pics[-1]["src"] = pics[-1]["src"].format(m=MAP_SRC)
        item = {"id": "smoke", "color": "#1d4f91", "pics": pics}
        rendered = daily.visual_html(item, lang)
        for cls in ("vflow", "vtl", "vcmp", "vbars", "vdots", "vmm", "visuals"):
            assert cls in rendered, f"{lang}: missing {cls} output"
        assert ("Execution flow" if lang == "en" else "అమలు విధానం") in rendered
        html = f"""<!doctype html><html class="{lang}"><head><meta charset="utf-8"><style>{daily.FONTS}{daily.CSS}body{{height:1350px}}.card{{height:1350px}}.bot{{padding-bottom:24px}}</style></head><body class="{lang}"><div class="card"><div class="top"><h1>Visual smoke test</h1></div><div class="bot"><div class="facts">Facts and explanation</div>{rendered}</div></div></body></html>"""
        async with await browser.new_page(viewport={"width": 1080, "height": 1350}) as page:
            await page.set_content(html)
            await page.wait_for_timeout(150)
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
                out = f.name
            await page.screenshot(path=out, full_page=True)
            assert os.path.getsize(out) > 10_000, f"{lang}: screenshot unexpectedly small"
            os.unlink(out)

async def run():
    async with await playwright.chromium.launch() as browser:
        await main()

if __name__ == "__main__":
    from playwright.async_api import async_playwright
    async def entry():
        async with async_playwright() as p:
            global playwright
            playwright = p
            await run()
    asyncio.run(entry())
