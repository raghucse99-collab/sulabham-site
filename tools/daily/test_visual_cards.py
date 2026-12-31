#!/usr/bin/env python3
"""Render each bilingual diagram in its own realistic topic poster and detect clipping."""
import asyncio
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "daily"))
import make_day as daily

B = lambda en, te: {"en": en, "te": te}
PICS = [
    ("flow", {"type": "flow", "h": B("How implementation works", "అమలు ఎలా జరుగుతుంది"), "items": [
        {"i": "1", "t": B("Review", "సమీక్ష")}, {"i": "2", "t": B("Approval", "ఆమోదం")}, {"i": "3", "t": B("Monitoring", "పర్యవేక్షణ")}]}),
    ("timeline", {"type": "timeline", "h": B("Key stages", "ముఖ్య దశలు"), "items": [
        {"y": "2024", "t": B("Proposal announced", "ప్రతిపాదన ప్రకటింపు")}, {"y": "2025", "t": B("Rules notified", "నిబంధనల ప్రకటన")}, {"y": "2026", "t": B("Implementation review", "అమలు సమీక్ష")}]}),
    ("compare", {"type": "compare", "h": B("Compare the approaches", "విధానాల పోలిక"),
        "a": {"h": B("Earlier", "గతంలో"), "l": [B("Paper records", "కాగితపు రికార్డులు"), B("Manual checks", "మాన్యువల్ తనిఖీలు")]},
        "b": {"h": B("Now", "ప్రస్తుతం"), "l": [B("Digital records", "డిజిటల్ రికార్డులు"), B("Online tracking", "ఆన్‌లైన్ పర్యవేక్షణ")]}}),
    ("bars", {"type": "bars", "h": B("Illustrative comparison", "ఉదాహరణ పోలిక"), "items": [
        {"t": B("Service A", "సేవ A"), "v": 80, "vl": "80"}, {"t": B("Service B", "సేవ B"), "v": 60, "vl": "60"}, {"t": B("Service C", "సేవ C"), "v": 40, "vl": "40"}]}),
    ("dots", {"type": "dots", "h": B("Groups in a process", "ప్రక్రియలో సమూహాలు"), "groups": [
        {"t": B("Applicants", "దరఖాస్తుదారులు"), "n": 4, "color": "#1d4f91"}, {"t": B("Officers", "అధికారులు"), "n": 3, "color": "#9b2c2c"}]}),
    ("mindmap", {"type": "mindmap", "h": B("Main dimensions", "ప్రధాన అంశాలు"), "c": B("Public policy", "ప్రజా విధానం"), "br": [
        {"t": B("Design", "రూపకల్పన"), "l": [B("Rules", "నియమాలు"), B("Budget", "బడ్జెట్")]},
        {"t": B("Delivery", "అమలు"), "l": [B("Services", "సేవలు"), B("Access", "అందుబాటు")]},
        {"t": B("Review", "సమీక్ష"), "l": [B("Results", "ఫలితాలు"), B("Audit", "ఆడిట్")]}]}),
    ("map", {"type": "map", "h": B("Location and coverage", "ప్రాంతం - పరిధి"), "src": "data:image/svg+xml;base64,{m}"}),
]
SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="560" height="240"><rect width="560" height="240" fill="#dcebf5"/><path d="M60 180 L170 60 L260 140 L360 40 L500 190" stroke="#1d4f91" stroke-width="8" fill="none"/><circle cx="260" cy="140" r="12" fill="#b3322b"/><text x="280" y="220" font-size="20" text-anchor="middle" fill="#16324a">Illustrative map</text></svg>'
MAP_SRC = base64.b64encode(SVG.encode()).decode()
OUT_DIR = ROOT / "test-results"

async def test_real_edition(browser):
    """Render the actual 30 Dec 2026 morning items through the production page() function."""
    import json
    edition_path = ROOT / "days" / "2026-12-30.json"
    if not edition_path.is_file():
        raise AssertionError("Real-edition fixture days/2026-12-30.json is missing")
    data = json.loads(edition_path.read_text(encoding="utf-8"))
    assert len(data.get("items", [])) == 5, "Expected the five real morning items"
    for item in data["items"]:
        assert item.get("pics"), f"{item['id']}: no explanatory visual to test"
        for lang in ("en", "te"):
            page = await browser.new_page(viewport={"width": 1080, "height": 1350})
            await page.set_content(daily.page(data, item, lang))
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(180)
            result = await page.evaluate("""() => {
                const card = document.querySelector('.card');
                const visual = document.querySelector('.visuals');
                const facts = document.querySelector('.facts');
                const trap = document.querySelector('.trap');
                const fit = window.__fit || {};
                return {
                    card: {w: card.offsetWidth, h: card.offsetHeight, scroll: card.scrollHeight},
                    visual: visual ? {client: visual.clientHeight, scroll: visual.scrollHeight,
                        bottom: visual.getBoundingClientRect().bottom} : null,
                    facts: facts ? {client: facts.clientHeight, scroll: facts.scrollHeight,
                        children: facts.children.length} : null,
                    trapVisible: !!trap && trap.getBoundingClientRect().bottom <= card.getBoundingClientRect().bottom,
                    fit
                };
            }""")
            assert result["card"]["w"] == 1080 and result["card"]["h"] == 1350, f"{item['id']}/{lang}: wrong poster dimensions {result}"
            assert result["visual"] is not None, f"{item['id']}/{lang}: missing rendered visual"
            assert result["visual"]["scroll"] <= result["visual"]["client"] + 2, f"{item['id']}/{lang}: diagram is clipped {result}"
            assert result["visual"]["bottom"] <= 1352, f"{item['id']}/{lang}: visual falls outside poster {result}"
            assert result["trapVisible"], f"{item['id']}/{lang}: exam trap is clipped {result}"
            out = OUT_DIR / f"real-{item['id']}-{lang}.png"
            await page.screenshot(path=str(out), full_page=True)
            assert out.stat().st_size > 10_000, f"{item['id']}/{lang}: screenshot unexpectedly small"
            await page.close()



async def test_summary_and_quiz(browser):
    """Check real morning summary and quiz posters in both languages for clipping."""
    import json
    data = json.loads((ROOT / "days" / "2026-12-30.json").read_text(encoding="utf-8"))
    for lang in ("en", "te"):
        for kind, html, selector in (
            ("summary", daily.summary_page(data, lang), "#bx"),
            ("quiz", daily.quiz_page(data, lang), "#qb"),
        ):
            page = await browser.new_page(viewport={"width": 1080, "height": 1350})
            await page.set_content(html)
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(180)
            metrics = await page.evaluate("""selector => {
                const card = document.querySelector('.card');
                const box = document.querySelector(selector);
                return {
                    width: card.offsetWidth, height: card.offsetHeight,
                    client: box.clientHeight, scroll: box.scrollHeight,
                    bottom: box.getBoundingClientRect().bottom,
                    cardBottom: card.getBoundingClientRect().bottom,
                    visibleText: box.innerText.length
                };
            }""", selector)
            assert metrics["width"] == 1080 and metrics["height"] == 1350, f"{kind}/{lang}: wrong poster size {metrics}"
            assert metrics["scroll"] <= metrics["client"] + 2, f"{kind}/{lang}: content is clipped {metrics}"
            assert metrics["bottom"] <= metrics["cardBottom"] + 2, f"{kind}/{lang}: content extends outside poster {metrics}"
            assert metrics["visibleText"] > 150, f"{kind}/{lang}: unexpectedly little content {metrics}"
            out = OUT_DIR / f"real-{kind}-{lang}.png"
            await page.screenshot(path=str(out), full_page=True)
            assert out.stat().st_size > 10_000, f"{kind}/{lang}: screenshot unexpectedly small"
            await page.close()

async def main(browser):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "te"):
        for kind, pic in PICS:
            p = dict(pic)
            if kind == "map":
                p["src"] = p["src"].format(m=MAP_SRC)
            item = {"id": kind, "color": "#1d4f91", "pics": [p]}
            rendered = daily.visual_html(item, lang)
            assert 'class="visuals"' in rendered, f"{lang}/{kind}: visual wrapper missing"
            title = "Topic explanation" if lang == "en" else "విషయ వివరణ"
            facts = ("A clear, short explanation connects the current issue with its process and exam relevance."
                     if lang == "en" else "ప్రస్తుత అంశాన్ని దాని ప్రక్రియతో, పరీక్ష ప్రాముఖ్యతతో అనుసంధానించే సరళమైన వివరణ.")
            html = f"""<!doctype html><html class="{lang}"><head><meta charset="utf-8"><style>
            {daily.FONTS}{daily.CSS}
            .top{{min-height:390px}}.top h1{{color:#fff}}.facts{{flex:0 0 auto;max-height:190px}}
            .visuals{{flex:0 0 auto}}.bot{{padding-bottom:12px}}
            </style></head><body class="{lang}" style="--c:#1d4f91">
            <div class="card"><div class="top"><div class="brand">SULABHAM · APPSC</div>
            <div class="tag">{title}</div><h1>{'Understanding the issue' if lang == 'en' else 'అంశాన్ని అర్థం చేసుకుందాం'}</h1>
            <div class="line">{'Simple explanation for learners' if lang == 'en' else 'ప్రారంభ స్థాయి అభ్యాసకుల కోసం సరళ వివరణ'}</div></div>
            <div class="bot"><div class="facts">{facts}</div>{rendered}
            <div class="trap"><b>{'Remember:' if lang == 'en' else 'గుర్తుంచుకోండి:'}</b> {'Understand the relationship, not just the label.' if lang == 'en' else 'పేరు మాత్రమే కాకుండా సంబంధాన్ని అర్థం చేసుకోండి.'}</div></div>
            <div class="foot"><b>SULABHAM</b><span class="r">APPSC · Group 2 / Group 1</span></div></div></body></html>"""
            page = await browser.new_page(viewport={"width": 1080, "height": 1350})
            await page.set_content(html)
            await page.evaluate("document.fonts.ready")
            await page.wait_for_timeout(100)
            metrics = await page.locator(".visuals").evaluate("""el => ({
                client: el.clientHeight, scroll: el.scrollHeight,
                bottom: el.getBoundingClientRect().bottom,
                cardBottom: document.querySelector('.card').getBoundingClientRect().bottom
            })""")
            assert metrics["scroll"] <= metrics["client"] + 2, f"{lang}/{kind}: diagram content clipped: {metrics}"
            assert metrics["bottom"] <= metrics["cardBottom"] + 2, f"{lang}/{kind}: visual extends beyond poster: {metrics}"
            out = OUT_DIR / f"visual-card-{kind}-{lang}.png"
            await page.screenshot(path=str(out), full_page=True)
            assert out.stat().st_size > 10_000, f"{lang}/{kind}: screenshot unexpectedly small"
            await page.close()
    await test_real_edition(browser)
    await test_summary_and_quiz(browser)

if __name__ == "__main__":
    from playwright.async_api import async_playwright
    async def entry():
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            try:
                await main(browser)
            finally:
                await browser.close()
    asyncio.run(entry())
