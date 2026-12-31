# Sulabham daily: validate a day JSON, update days/index.json, make poster cards + captions.
# usage (from repo root): python3 tools/daily/make_day.py days/YYYY-MM-DD.json
# output: cards/YYYY-MM-DD/<id>-en.png, <id>-te.png, captions-en.txt, captions-te.txt
import asyncio, base64, html, json, os, re, sys
from playwright.async_api import async_playwright
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'maps'))
import render as MAPS

HERE = os.path.dirname(os.path.abspath(__file__))
FS = os.path.join(HERE, 'fonts')
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SITE_URL = 'sulabham.in'

def f64(p): return 'data:font/woff2;base64,' + base64.b64encode(open(os.path.join(FS, p), 'rb').read()).decode()
FONTS = f"""
@font-face{{font-family:AK;src:url({f64('anek-telugu-latin-800-normal.woff2')});font-weight:800}}
@font-face{{font-family:AK;src:url({f64('anek-telugu-telugu-800-normal.woff2')});font-weight:800}}
@font-face{{font-family:AK;src:url({f64('anek-telugu-latin-700-normal.woff2')});font-weight:700}}
@font-face{{font-family:AK;src:url({f64('anek-telugu-telugu-700-normal.woff2')});font-weight:700}}
@font-face{{font-family:NS;src:url({f64('noto-sans-latin-400-normal.woff2')});font-weight:400}}
@font-face{{font-family:NS;src:url({f64('noto-sans-latin-600-normal.woff2')});font-weight:600}}
@font-face{{font-family:NT;src:url({f64('noto-sans-telugu-telugu-400-normal.woff2')});font-weight:400}}
@font-face{{font-family:NT;src:url({f64('noto-sans-telugu-telugu-600-normal.woff2')});font-weight:600}}
"""
LOGO = 'data:image/svg+xml;base64,' + base64.b64encode(open(os.path.join(ROOT, 'sulabham-icon.svg'), 'rb').read()).decode()

W = 'stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"'
ART = {
 'sirsyed': f'<path d="M40 300 Q120 260 200 300 Q280 260 360 300 V120 Q280 80 200 120 Q120 80 40 120 Z" {W}/><path d="M200 120V300" {W}/><path d="M70 150q50-20 100 0M70 190q50-20 100 0M70 230q50-20 100 0M230 150q50-20 100 0M230 190q50-20 100 0" {W} opacity=".7"/><path d="M300 40 Q380 10 370 90 L250 250" {W}/><path d="M250 250l-12 26 26-12" {W}/>',
 'poverty': f'<path d="M60 200 L200 80 L340 200" {W}/><path d="M90 180V340H310V180" {W}/><path d="M200 300c-60-40-70-80-40-100 20-12 40 0 40 16 0-16 20-28 40-16 30 20 20 60-40 100z" {W}/><path d="M270 120V80h30v66" {W}/>',
 'food': f'<path d="M80 250h240q-10 90-120 90T80 250z" {W}/><path d="M120 250V120M120 140l-24-18M120 140l24-18M120 175l-24-18M120 175l24-18M120 210l-24-18M120 210l24-18" {W}/><path d="M200 250V90M200 110l-24-18M200 110l24-18M200 145l-24-18M200 145l24-18M200 180l-24-18M200 180l24-18M200 215l-24-18M200 215l24-18" {W}/><path d="M280 250V130M280 150l-24-18M280 150l24-18M280 185l-24-18M280 185l24-18" {W}/>',
 'ghats': f'<path d="M10 320 L110 150 L170 230 L250 90 L390 320" {W}/><path d="M220 140l30-50 28 46" {W} opacity=".7"/><path d="M60 360 Q140 320 200 350 T360 340" {W}/><circle cx="330" cy="80" r="30" {W}/><path d="M70 300l40-60 30 40" {W} opacity=".6"/>',
 'unsc': f'<path d="M80 300 A120 120 0 1 1 320 300" {W}/><path d="M120 300 A80 80 0 1 1 280 300" {W} opacity=".6"/><circle cx="200" cy="200" r="42" {W}/><path d="M158 200h84M200 158c-20 26-20 58 0 84M200 158c20 26 20 58 0 84" {W}/><g fill="#fff"><circle cx="80" cy="330" r="10"/><circle cx="320" cy="330" r="10"/><circle cx="96" cy="140" r="10"/><circle cx="304" cy="140" r="10"/><circle cx="200" cy="66" r="10"/></g>',
 'law': f'<path d="M200 60V330M120 330h160M90 120h220" {W}/><path d="M90 120l-40 100h80zM310 120l-40 100h80z" {W}/><circle cx="200" cy="60" r="14" {W}/>',
 'rocket': f'<path d="M200 40c60 50 70 140 40 220h-80c-30-80-20-170 40-220z" {W}/><circle cx="200" cy="150" r="26" {W}/><path d="M160 260l-40 50 50-10M240 260l40 50-50-10M180 300l20 60 20-60" {W}/>',
 'trophy': f'<path d="M130 60h140v80a70 70 0 0 1-140 0z" {W}/><path d="M130 90H80q0 70 60 80M270 90h50q0 70-60 80M200 210v60M150 330h100l-10-60h-80z" {W}/>',
 'rupee': f'<path d="M120 80h170M120 140h170M120 80h50a60 60 0 0 1 0 120h-50l140 130" {W}/>',
 'leaf': f'<path d="M80 320C80 160 200 70 340 70c0 150-90 250-260 250z" {W}/><path d="M80 320L260 140" {W}/>',
 'shield': f'<path d="M200 50l130 50v90c0 80-60 140-130 170-70-30-130-90-130-170v-90z" {W}/><path d="M150 200l35 35 70-80" {W}/>',
 'calendar': f'<rect x="70" y="90" width="260" height="240" rx="20" {W}/><path d="M70 150h260M140 60v60M260 60v60" {W}/><path d="M130 210h40M190 210h40M250 210h40M130 270h40M190 270h40" {W}/>',
 'oci': f'<rect x="100" y="60" width="200" height="280" rx="18" {W}/><circle cx="200" cy="170" r="50" {W}/><path d="M200 120v100M150 170h100" {W} opacity=".7"/><path d="M140 270h120M160 300h80" {W}/>',
}

CSS = """
*{box-sizing:border-box}html,body{margin:0}
body{width:1080px;height:1350px;font-family:NS,NT,sans-serif;color:#16324a;background:#f6f8f9}
.te body,body.te{font-family:NT,NS,sans-serif}
.card{width:1080px;height:1350px;display:flex;flex-direction:column}
.top{position:relative;background:var(--c);color:#fff;padding:46px 56px 44px;overflow:hidden}
.top::after{content:"";position:absolute;inset:0;background:radial-gradient(circle at 85% 20%,rgba(255,255,255,.18),transparent 55%),linear-gradient(180deg,transparent 60%,rgba(0,0,0,.18));pointer-events:none}
.art{position:absolute;right:28px;top:120px;width:330px;height:330px;opacity:.33}
.brand{display:flex;align-items:center;gap:14px;font-family:AK;font-weight:800;font-size:38px;position:relative;z-index:1}
.brand img{width:58px;height:58px;background:#16324a;border-radius:14px;padding:4px}
.brand b{color:#ffd45c}
.date{position:absolute;right:56px;top:50px;z-index:1;background:#fff;color:var(--c);font-weight:600;font-size:26px;border-radius:999px;padding:8px 22px}
.tag{display:inline-block;margin-top:40px;font-size:28px;font-weight:600;background:rgba(255,255,255,.2);border-radius:999px;padding:6px 22px;position:relative;z-index:1}
.src{display:block;margin-top:32px;font-size:26px;opacity:.92;position:relative;z-index:1}
.src+.tag{margin-top:12px}
h1{font-family:AK;font-weight:800;font-size:var(--h,92px);line-height:1.04;margin:22px 0 0;max-width:820px;position:relative;z-index:1;text-shadow:0 2px 0 rgba(0,0,0,.12)}
.line{font-size:var(--l,33px);line-height:1.4;margin:20px 0 0;max-width:900px;position:relative;z-index:1}
.bot{flex:1;display:flex;flex-direction:column;padding:34px 56px 0;min-height:0}
.facts{flex:1;min-height:0;overflow:hidden;font-size:var(--f,29px);line-height:1.38}
html.en .facts{font-size:24px}
.row{display:flex;gap:22px;padding:13px 0;border-bottom:2px solid #e3e9ee}
html.en .row{padding:8px 0}
.row:first-child{padding-top:0}
.k{flex:0 0 31%;font-weight:600;color:#52677a}
.v{flex:1}
.visuals{margin-top:12px;max-height:330px;overflow:hidden;border:2px solid #d6dfe5;border-radius:14px;padding:12px 16px;background:#fff}
.visuals .vh{font-size:22px;font-weight:700;color:#16324a;margin:0 0 8px}
.visuals .vcap{font-size:18px;color:#52677a;margin:8px 0 0;line-height:1.25}
.vflow{display:flex;align-items:stretch;gap:6px;justify-content:center}
.vflow .vs{flex:1;border:2px solid var(--c);border-radius:10px;padding:8px;text-align:center;font-size:20px;font-weight:600;display:flex;align-items:center;justify-content:center;gap:6px}
.vflow .va{align-self:center;font-size:25px;font-weight:800;color:var(--c)}
.vtl{list-style:none;margin:0;padding:0 0 0 6px;display:grid;gap:5px}
.vtl li{display:grid;grid-template-columns:135px 1fr;gap:12px;align-items:start;font-size:19px;line-height:1.22}
.vtl b{color:var(--c);font-weight:800}
.vcmp{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.vcmp>div{background:#f6f8f9;border-top:5px solid var(--c);border-radius:8px;padding:8px;font-size:18px}
.vcmp h4{margin:0 0 4px;font-size:20px}.vcmp ul{margin:0;padding-left:18px}
.vbars{display:grid;gap:6px}.vbar{display:grid;grid-template-columns:34% 1fr;gap:8px;align-items:center;font-size:18px}
.vtrack{height:22px;background:#e5ebef;border-radius:6px;overflow:hidden;position:relative}.vfill{height:100%;background:var(--c);border-radius:6px}.vval{position:absolute;right:5px;top:1px;font-size:15px;font-weight:800;color:#16324a}
.vmm{text-align:center}.vmmc{display:inline-block;background:#16324a;color:#fff;border-radius:9px;padding:7px 12px;font-size:20px;font-weight:700}
.vbranches{display:grid;grid-template-columns:repeat(3,1fr);gap:7px;margin-top:8px}.vbranch{border:2px solid var(--c);border-top-width:5px;border-radius:8px;padding:6px;font-size:16px}.vbranch b{display:block;color:var(--c);font-size:18px}.vbranch ul{margin:3px 0 0;padding-left:16px}
.vdots{display:grid;gap:7px}.vdotrow{display:flex;align-items:center;gap:5px;font-size:18px}.vdot{width:15px;height:15px;border-radius:50%;display:inline-block}
.visuals img{display:block;width:100%;max-height:250px;object-fit:contain}
.trap{margin-top:22px;background:#fbe9e7;border-left:10px solid #b3322b;border-radius:12px;padding:16px 22px;font-size:var(--t,27px);line-height:1.4}
.trap b{color:#b3322b}
.foot{display:flex;justify-content:space-between;align-items:center;gap:20px;background:#16324a;color:#fff;padding:24px 56px;margin-top:28px;font-size:24px}
.foot b{color:#ffd45c;font-size:27px}
.foot .r{text-align:right;opacity:.9}
"""

LAB = {'en': {'trap': 'Exam trap:', 'more': 'Full explanation + practice MCQ', 'join': 'Telegram · WhatsApp: Sulabham'},
       'te': {'trap': 'పరీక్ష ఉచ్చు:', 'more': 'పూర్తి వివరణ + ప్రాక్టీస్ MCQ', 'join': 'టెలిగ్రామ్ · వాట్సాప్: సులభం'}}
MON = {'en': ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'],
       'te': ['జనవరి','ఫిబ్రవరి','మార్చి','ఏప్రిల్','మే','జూన్','జూలై','ఆగస్టు','సెప్టెంబర్','అక్టోబర్','నవంబర్','డిసెంబర్']}

def e(s): return html.escape(s, quote=False)

def visual_html(it, m):
    """Render the same bilingual diagram types used on the Today page into shareable topic cards."""
    L = lambda o: o[m] if o else ''
    out = []
    palette = ['#1d4f91', '#9b2c2c', '#1f7a55', '#a86b00', '#7a3b8f', '#2c6e8f']
    for p in it.get('pics', []):
        typ = p.get('type')
        h = f'<div class="vh">{e(L(p.get("h")))}</div>' if p.get('h') else ''
        body = ''
        if typ == 'map' and p.get('src'):
            body = f'<img src="{e(p["src"].replace("{m}", m))}" alt="{e(L(p.get("h")) or "map")}">'
        elif typ == 'flow':
            body = '<div class="vflow">' + ''.join(
                (('<span class="va">→</span>' if i else '') +
                 f'<div class="vs" style="--c:{it["color"]}">{(x.get("i", "") + " ") if x.get("i") else ""}{e(L(x["t"]))}</div>')
                for i, x in enumerate(p.get('items', []))
            ) + '</div>'
        elif typ == 'timeline':
            body = '<ol class="vtl">' + ''.join(
                f'<li><b>{e(str(x.get("y", "")))}</b><span>{e(L(x["t"]))}</span></li>'
                for x in p.get('items', [])
            ) + '</ol>'
        elif typ == 'compare':
            body = '<div class="vcmp">' + ''.join(
                f'<div style="--c:{palette[i]}"><h4>{e(L(c["h"]))}</h4><ul>' +
                ''.join(f'<li>{e(L(x))}</li>' for x in c.get('l', [])) + '</ul></div>'
                for i, c in enumerate((p.get('a', {}), p.get('b', {})))
            ) + '</div>'
        elif typ == 'bars':
            items = p.get('items', [])
            mx = max([x.get('v', 0) for x in items] or [1]) or 1
            body = '<div class="vbars">' + ''.join(
                f'<div class="vbar"><span>{e(L(x["t"]))}</span><span class="vtrack"><span class="vfill" style="display:block;width:{100*x.get("v",0)/mx:.1f}%;--c:{it["color"]}"></span><span class="vval">{e(str(x.get("vl", x.get("v", ""))))}</span></span></div>'
                for x in items
            ) + '</div>'
        elif typ == 'dots':
            body = '<div class="vdots">' + ''.join(
                '<div class="vdotrow">' + ''.join(f'<i class="vdot" style="background:{e(g.get("color", it["color"]))}"></i>' for _ in range(min(int(g.get("n", 0)), 24))) +
                f'<b>{int(g.get("n", 0))}</b> {e(L(g["t"]))}</div>' for g in p.get('groups', [])
            ) + '</div>'
        elif typ == 'mindmap':
            body = f'<div class="vmm"><div class="vmmc">{e(L(p.get("c")))}</div><div class="vbranches">' + ''.join(
                f'<div class="vbranch" style="--c:{palette[i % len(palette)]}"><b>{e(L(b["t"]))}</b><ul>' +
                ''.join(f'<li>{e(L(x))}</li>' for x in b.get('l', [])) + '</ul></div>'
                for i, b in enumerate(p.get('br', []))
            ) + '</div></div>'
        if body:
            cap = f'<p class="vcap">{e(L(p.get("cap")))}</p>' if p.get('cap') else ''
            out.append(f'<section class="visuals">{h}{body}{cap}</section>')
    return ''.join(out)

def page(D, it, m):
    L = lambda o: o[m] if o else ''
    y, mo, d = D['date'].split('-')
    date = f"{int(d)} {MON[m][int(mo)-1]} {y}"
    facts = ''.join(f'<div class="row"><div class="k">{e(L(k))}</div><div class="v">{e(L(v))}</div></div>' for k, v in [it['facts'][i] for i in it.get('cf', range(min(5, len(it.get('facts', [])))))])
    src = f'<span class="src">{e(L(it["src"]))}</span>' if it.get('src') else ''
    trap = f'<div class="trap"><b>{LAB[m]["trap"]}</b> {e(L(it["trap"]))}</div>' if it.get('trap') else ''
    visuals = visual_html(it, m)
    return f"""<!doctype html><html class="{m}"><head><meta charset="utf-8"><style>{FONTS}{CSS}</style></head>
<body class="{m}"><div class="card" style="--c:{it['color']}">
<div class="top"><svg class="art" viewBox="0 0 400 400">{ART.get(it.get('icon') or it['id'], ART['calendar'])}</svg>
<div class="brand"><img src="{LOGO}" alt="">{'<span>సులభం</span>' if m=='te' else '<span>Sula<b>bham</b></span>'}</div><div class="date">{date}</div>
{src}<span class="tag">{e(L(it['tag']))}</span><h1>{e(L(it['title']))}</h1><p class="line">{e(L(it['line']))}</p></div>
<div class="bot"><div class="facts">{facts}</div>{visuals}{trap}</div>
<div class="foot"><div><b>{LAB[m]['more']}</b><br>{SITE_URL}/today.html</div><div class="r">{LAB[m]['join']}</div></div>
</div>
<script>
// shrink fonts until everything fits
(function(){{var r=document.documentElement.style,f=document.querySelector('.facts'),h1=document.querySelector('h1');
var hs=92;
var fs=29,ts=27,ls=33;
function over(){{return f.scrollHeight>f.clientHeight+2}}
while(h1.getBoundingClientRect().height>hs*2.2&&hs>64){{hs-=4;r.setProperty('--h',hs+'px')}}
var n=0;while(over()&&n<24){{n++;if(fs>20){{fs-=1;r.setProperty('--f',fs+'px')}}if(ts>20&&n%2){{ts-=1;r.setProperty('--t',ts+'px')}}if(ls>26&&n%3==0){{ls-=1;r.setProperty('--l',ls+'px')}}}}
window.__fit={{hs:hs,fs:fs,ts:ts,ls:ls,over:over()}};}})();
</script></body></html>"""

def caption(D, m):
    L = lambda o: o[m] if o else ''
    y, mo, d = D['date'].split('-')
    head = {'en': f"📅 TODAY IN SULABHAM | {int(d)} {MON['en'][int(mo)-1].title()} {y}",
            'te': f"📅 సులభం · నేటి ప్రత్యేకం | {int(d)} {MON['te'][int(mo)-1]} {y}"}[m]
    out = [head, '']
    for it in D['items']:
        icon = '🗓️' if it['kind'] == 'day' else '📰'
        block = [f"{icon} {L(it['title'])}", L(it['line'])]
        if it.get('trap'): block.append(f"⚠️ {LAB[m]['trap']} {L(it['trap'])}")
        url = f"https://{SITE_URL}/today.html?d={D['date']}&m={m}#{it['id']}"
        block.append(('👉 Full explanation + MCQ: ' if m == 'en' else '👉 పూర్తి వివరణ + MCQ: ') + url)
        short = [block[0], block[1], block[-1]]
        out.append('\n'.join(short)); out.append('')
        # one caption per card too
        os.makedirs(CAPDIR, exist_ok=True)
        cap = head + '\n\n' + '\n'.join(block) + '\n\n#APPSC #Group2 #Group1 #CurrentAffairs #Sulabham'
        if len(cap) > 1000: cap = head + '\n\n' + '\n'.join(short) + '\n\n#APPSC #CurrentAffairs #Sulabham'  # Telegram photo caption limit 1024
        open(os.path.join(CAPDIR, f"{it['id']}-{m}.txt"), 'w', encoding='utf-8').write(cap)
    out.append('#APPSC #Group1 #Group2 #APDSC #APPolice #CurrentAffairs #Sulabham')
    open(os.path.join(CAPDIR, f"all-{m}.txt"), 'w', encoding='utf-8').write('\n'.join(out))


QLAB = {'en': {'h': 'Daily Quiz', 'sub': '10 questions on today\'s topics · APPSC exam pattern', 'q1': 'Question 1', 'more': '+ 9 more questions with answers & explanations', 'go': 'Attempt now — see your score', 'post': '📝 *SULABHAM · DAILY QUIZ*', 'n': '10 questions · APPSC pattern · based on today\'s topics', 'ans': '✅ Answers, explanations & your score', 'key': '🔑 *Answers — Daily Quiz*', 'keyl': '📖 Explanations', 'part': 'Part'},
        'te': {'h': 'నేటి క్విజ్', 'sub': 'నేటి అంశాలపై 10 ప్రశ్నలు · APPSC పరీక్ష విధానం', 'q1': 'ప్రశ్న 1', 'more': '+ జవాబులు, వివరణలతో మరో 9 ప్రశ్నలు', 'go': 'ఇప్పుడే రాయండి — మీ స్కోరు చూడండి', 'post': '📝 *సులభం · నేటి క్విజ్*', 'n': '10 ప్రశ్నలు · APPSC విధానం · నేటి అంశాల ఆధారంగా', 'ans': '✅ జవాబులు, వివరణలు & మీ స్కోరు', 'key': '🔑 *జవాబులు — నేటి క్విజ్*', 'keyl': '📖 వివరణలు', 'part': 'భాగం'}}

def validate_quiz(D):
    Q = D.get('quiz')
    assert Q and len(Q) == 10, 'quiz: exactly 10 questions required'
    ids = {it['id'] for it in D['items']}
    # APPSC-level minimum: most questions must test multi-statement reasoning,
    # not isolated names, dates, places or amounts.
    statement_count = sum(1 for q in Q if isinstance(q.get('st'), list) and len(q['st']) >= 3)
    assert statement_count >= 7, f'quiz: only {statement_count}/10 questions have 3+ statements; require at least 7 for APPSC Group 2/1 depth'
    # Morning has exactly five items and two questions per item. Evening has 6-12
    # items but only ten questions, so this morning-only distribution rule must not apply.
    if len(ids) == 5:
        topic_counts = {item_id: sum(1 for q in Q if q.get('topic') == item_id) for item_id in ids}
        assert all(count == 2 for count in topic_counts.values()), f'quiz: expected exactly 2 questions per morning item; got {topic_counts}'
    answer_counts = [sum(1 for q in Q if q.get('a') == answer) for answer in range(4)]
    assert all(1 <= count <= 4 for count in answer_counts), f'quiz: correct answers must be spread across a-d; got {answer_counts}'
    for i, q in enumerate(Q):
        w = f'quiz Q{i+1}'
        for k in ('q', 'why'): assert q.get(k, {}).get('en') and q[k].get('te'), f'{w}: {k} needs en+te'
        assert isinstance(q.get('st'), list) and 3 <= len(q['st']) <= 4, f'{w}: needs 3-4 bilingual statements in st (not answer options)'
        st_en_all = [x.get('en', '').strip().casefold() for x in q.get('st', [])]
        st_te_all = [x.get('te', '').strip().casefold() for x in q.get('st', [])]
        assert len(set(st_en_all)) == len(st_en_all) and len(set(st_te_all)) == len(st_te_all), f'{w}: statements must be unique in both languages'
        labels = []
        for x in q.get('st', []):
            assert x.get('en') and x.get('te'), f'{w}: st needs en+te'
            match = re.match(r'^([IVX]+)[.)]\s+', x['en'].strip(), re.I)
            assert match, f'{w}: each English statement must start with a Roman numeral label (I., II., III., IV.)'
            labels.append(match.group(1).upper())
        expected_labels = ['I', 'II', 'III', 'IV'][:len(q['st'])]
        assert labels == expected_labels, f'{w}: statement labels must be unique and ordered as {expected_labels}'
        assert len(q['o']) == 4 and all(o.get('en') and o.get('te') for o in q['o']), f'{w}: 4 options en+te'
        st_en = {x['en'].strip().casefold() for x in q['st']}
        opt_en = {o['en'].strip().casefold() for o in q['o']}
        opt_te = {o['te'].strip().casefold() for o in q['o']}
        assert len(opt_en) == 4 and len(opt_te) == 4, f'{w}: answer options must be unique in both languages'
        assert not st_en.intersection(opt_en), f'{w}: st contains duplicated answer options; put statements in st and combinations in o'
        assert isinstance(q.get('a'), int) and not isinstance(q.get('a'), bool) and 0 <= q['a'] < 4, f'{w}: a must be integer 0-3'
        assert q.get('topic') in ids, f'{w}: topic must be one of the item ids'

def quiz_page(D, m):
    L = lambda o: o[m]
    y, mo, d = D['date'].split('-'); date = f"{int(d)} {MON[m][int(mo)-1]} {y}"
    q = D['quiz'][0]; Lb = QLAB[m]
    option_labels = ('a', 'b', 'c', 'd') if m == 'en' else ('ఎ', 'బి', 'సి', 'డి')
    st = ''.join(f'<p class="st">{e(L(x))}</p>' for x in q.get('st', []))
    ops = ''.join(f'<div class="op"><b>({option_labels[j]})</b> {e(L(o))}</div>' for j, o in enumerate(q['o']))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{FONTS}
*{{box-sizing:border-box}}html,body{{margin:0}}
body{{width:1080px;height:1350px;font-family:{'NT,NS' if m=='te' else 'NS,NT'},sans-serif;color:#16324a;background:#f6f8f9}}
.card{{width:1080px;height:1350px;display:flex;flex-direction:column}}
.top{{position:relative;padding:46px 56px 40px;color:#1b1500;background:radial-gradient(circle at 88% 15%,rgba(255,255,255,.45),transparent 40%),linear-gradient(135deg,#ffd45c,#e3a400)}}
.brand{{display:flex;align-items:center;gap:14px;font-family:AK;font-weight:800;font-size:36px}}
.brand img{{width:58px;height:58px;background:#16324a;border-radius:14px;padding:4px}}
.date{{position:absolute;right:56px;top:50px;background:#16324a;color:#ffd45c;font-weight:600;font-size:26px;border-radius:999px;padding:8px 22px}}
h1{{font-family:AK;font-weight:800;font-size:110px;line-height:1;margin:26px 0 6px}}
.sub{{font-size:32px;font-weight:600}}
.big{{position:absolute;right:56px;bottom:30px;font-family:AK;font-weight:800;font-size:150px;line-height:1;color:rgba(22,50,74,.16)}}
.bot{{flex:1;min-height:0;padding:34px 56px 0;display:flex;flex-direction:column}}
.qbox{{flex:1;min-height:0;overflow:hidden;background:#fff;border:3px solid #16324a;border-radius:24px;padding:26px 30px;font-size:var(--f,31px);line-height:1.4}}
.ql{{font-weight:800;color:#b3322b;font-size:24px;letter-spacing:.06em;margin-bottom:6px}}
.qt{{font-weight:600;margin:0 0 10px}}
.st{{margin:4px 0 4px 16px}}
.op{{margin:10px 0 0;padding:10px 16px;border:2px solid #d6dfe5;border-radius:14px;background:#f6f8f9}}
.more{{margin:18px 0 0;font-size:30px;font-weight:700;color:#1f7a55;text-align:center}}
.foot{{display:flex;justify-content:space-between;align-items:center;gap:20px;background:#16324a;color:#fff;padding:24px 56px;margin-top:22px;font-size:24px}}
.foot b{{color:#ffd45c;font-size:28px}}
</style></head><body><div class="card">
<div class="top"><div class="brand"><img src="{LOGO}" alt="">{'<span>సులభం</span>' if m=='te' else '<span>Sulabham</span>'}</div><div class="date">{date}</div>
<h1>📝 {Lb['h']}</h1><div class="sub">{Lb['sub']}</div><div class="big">10</div></div>
<div class="bot"><div class="qbox" id="qb"><div class="ql">{Lb['q1']}</div><p class="qt">{e(L(q['q']))}</p>{st}{ops}</div>
<div class="more">{Lb['more']}</div></div>
<div class="foot"><div><b>{Lb['go']}</b><br>{SITE_URL}/{D.get('_qshort','today.html?tab=quiz')}</div><div style="font-size:50px">👉</div></div>
</div><script>document.fonts.ready.then(function(){{var b=document.getElementById('qb'),f=31;while(b.scrollHeight>b.clientHeight+2&&f>18){{f--;document.documentElement.style.setProperty('--f',f+'px')}}window.__fit={{font:f,over:b.scrollHeight>b.clientHeight+2}};}});</script></body></html>"""

def quiz_texts(D, m, cdir):
    L = lambda o: o[m]; Lb = QLAB[m]
    option_labels = ('a', 'b', 'c', 'd') if m == 'en' else ('ఎ', 'బి', 'సి', 'డి')
    y, mo, d = D['date'].split('-'); date = f"{int(d)} {MON[m][int(mo)-1]} {y}"
    url = f"https://{SITE_URL}/" + D.get('_qurl', f"today.html?d={D['date']}&tab=quiz") + ('&m=te' if m == 'te' else '')
    blocks = []
    for i, q in enumerate(D['quiz']):
        b = [f"*{i+1}.* {L(q['q'])}"] + [L(x) for x in q.get('st', [])] + [f"({option_labels[j]}) {L(o)}" for j, o in enumerate(q['o'])]
        blocks.append('\n'.join(b))
    head = f"{Lb['post']} | {date}\n{Lb['n']}"
    tail = f"{Lb['ans']}:\n👉 {url}\n\n#APPSC #Group1 #Group2 #DailyQuiz #Sulabham"
    posts, cur = [], []
    for b in blocks:
        if cur and len('\n\n'.join(cur + [b])) + len(head) + len(tail) > 3800:
            posts.append(cur); cur = []
        cur.append(b)
    posts.append(cur)
    out = []
    for k, pb in enumerate(posts):
        h = head + (f" · {Lb['part']} {k+1}/{len(posts)}" if len(posts) > 1 else '')
        out.append(f"===== Post {k+1} of {len(posts)} =====\n" + h + '\n\n' + '\n\n'.join(pb) + '\n\n' + tail)
    # Answer key repeats the exact visible option label AND option text so it
    # remains unambiguous even if a platform strips formatting from the question.
    keyline = ' · '.join(
        f"{i+1}-({option_labels[q['a']]}) {L(q['o'][q['a']])}"
        for i, q in enumerate(D['quiz'])
    )
    expl = '\n'.join(
        f"{i+1}. Correct answer: ({option_labels[q['a']]}) {L(q['o'][q['a']])}\n{L(q['why'])}"
        for i, q in enumerate(D['quiz'])
    )
    out.append(f"===== Answers post (send in the evening) =====\n{Lb['key']} | {date}\n{keyline}\n\n{Lb['keyl']}:\n{expl}\n\n👉 {url}")
    open(os.path.join(cdir, f'quiz-{m}.txt'), 'w', encoding='utf-8').write('\n\n'.join(out))

REQ = ['id', 'kind', 'color', 'tag', 'title', 'line', 'easy', 'facts']

PL = {'en': {'h': 'WhatsApp / Telegram QUIZ POLLS', 'how': 'For each question: open Create quiz -> paste QUESTION in the question box -> paste each option in its own box -> tick the CORRECT option -> send.\nWhatsApp limits: question 255, option 100 characters. Telegram: question 300, option 100, explanation 200.',
             'pre': 'FIRST send this as a normal message (too long for the quiz box):', 'q': 'QUESTION', 'o': 'OPTIONS', 'c': 'CORRECT (tick this)', 'x': 'EXPLANATION (Telegram explanation box, or reply in WhatsApp after some time)', 'see': '(statements in the message above)', 'end': 'Last message (after Q10):', 'endt': 'Full quiz with explanations & your score'},
      'te': {'h': 'వాట్సాప్ / టెలిగ్రామ్ క్విజ్ పోల్స్', 'how': 'ప్రతి ప్రశ్నకు: Create Quiz తెరవండి → ప్రశ్నను ప్రశ్న బాక్స్‌లో నమోదు చేయండి → నాలుగు ఎంపికలను ఒక్కొక్కటిగా నమోదు చేయండి → సరైన ఎంపికను గుర్తించి పంపండి.\nఎంపికల క్రమం: (ఎ), (బి), (సి), (డి). వాట్సాప్ పరిమితి: ప్రశ్న 255, ఎంపిక 100 అక్షరాలు. టెలిగ్రామ్: ప్రశ్న 300, ఎంపిక 100, వివరణ 200.',
             'pre': 'ముందుగా ఈ ప్రకటనలను సాధారణ సందేశంగా పంపండి (క్విజ్ ప్రశ్న బాక్స్‌లో సరిపోకపోతే):', 'q': 'ప్రశ్న', 'o': 'ఎంపికలు', 'c': 'సరైన సమాధానం (దీన్ని గుర్తించండి)', 'x': 'వివరణ', 'see': '(పైన ఇచ్చిన ప్రకటనలను చూడండి)', 'end': 'చివరి సందేశం (10వ ప్రశ్న తర్వాత):', 'endt': 'వివరణలతో పూర్తి క్విజ్ మరియు మీ స్కోరు'}}

def quiz_polls(D, m, cdir):
    L = lambda o: o[m]; P = PL[m]
    option_labels = ('a', 'b', 'c', 'd') if m == 'en' else ('ఎ', 'బి', 'సి', 'డి')
    url = f"https://{SITE_URL}/" + D.get('_qurl', f"today.html?d={D['date']}&tab=quiz") + ('&m=te' if m == 'te' else '')
    out = [f"######## {P['h']} | {D['date']} ########\n{P['how']}"]
    for i, q in enumerate(D['quiz']):
        n = i + 1; st = [L(x) for x in q.get('st', [])]
        full = f"Q{n}. {L(q['q'])}" + ('\n' + '\n'.join(st) if st else '')
        b = [f"==================== Q{n} ===================="]
        if len(full) <= 255:
            ques = full
        else:
            b += [P['pre'], f"Q{n}. {L(q['q'])}\n" + '\n'.join(st), '']
            ques = f"Q{n}. {L(q['q'])} {P['see']}"
            if len(ques) > 255: ques = ques[:252] + '...'
        b += [f"--- {P['q']} ---", ques, '', f"--- {P['o']} ---"]
        b += [f"({option_labels[j]}) {L(o)}"[:100] for j, o in enumerate(q['o'])]
        why = L(q['why']); why = why if len(why) <= 200 else why[:197] + '...'
        b += ['', f"--- {P['c']} ---", f"({option_labels[q['a']]}) {L(q['o'][q['a']])}"[:100], '', f"--- {P['x']} ---", why]
        out.append('\n'.join(b))
    out.append(f"==================== END ====================\n{P['end']}\n✅ {P['endt']}:\n👉 {url}")
    open(os.path.join(cdir, f'quiz-polls-{m}.txt'), 'w', encoding='utf-8').write('\n\n'.join(out))


def summary_page(D, m):
    """One-page poster of the whole morning edition (like the evening current-affairs summary)."""
    y, mo, d = D['date'].split('-'); date = f"{int(d)} {MON[m][int(mo)-1]} {y}"
    h = {'en': ('Today in Sulabham', "Today's importance + editorials, made easy", "Today's importance", 'Editorials & news — explained', 'Read all + 10-question quiz'),
         'te': ('నేటి ప్రత్యేకం', 'నేటి ప్రాముఖ్యత + సంపాదకీయాలు, సులభంగా', 'నేటి ప్రాముఖ్యత', 'సంపాదకీయాలు & వార్తలు — సులభ వివరణ', 'పూర్తిగా చదవండి + 10 ప్రశ్నల క్విజ్')}[m]
    if not D.get('quiz'): h = h[:4] + ({'en': 'Read the full explanations', 'te': 'పూర్తి వివరణలు చదవండి'}[m],)
    def rows(kind, em):
        return ''.join(f'<li><span class="em">{em}</span><span><b>{e(it["title"][m])}</b><small>{e(it["line"][m])}</small></span></li>' for it in D['items'] if it['kind'] == kind)
    day_rows = rows('day', '🗓️')
    article_rows = rows('article', '📰')
    day_section = f'<h2>{h[2]}</h2><ol>{day_rows}</ol>' if day_rows else ''
    article_section = f'<h2>{h[3]}</h2><ol>{article_rows}</ol>' if article_rows else ''
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{FONTS}
*{{box-sizing:border-box}}html,body{{margin:0}}
body{{width:1080px;height:1350px;font-family:{'NT,NS' if m=='te' else 'NS,NT'},sans-serif;color:#16324a;background:#f6f8f9}}
.card{{width:1080px;height:1350px;display:flex;flex-direction:column}}
.top{{position:relative;padding:44px 56px 34px;color:#fff;background:radial-gradient(circle at 88% 12%,rgba(255,212,92,.5),transparent 45%),linear-gradient(135deg,#9b2c2c,#d0612b)}}
.brand{{display:flex;align-items:center;gap:14px;font-family:AK;font-weight:800;font-size:36px}}
.brand img{{width:58px;height:58px;background:#fff;border-radius:14px;padding:4px}}
.date{{position:absolute;right:56px;top:48px;background:#ffd45c;color:#1b1500;font-weight:600;font-size:26px;border-radius:999px;padding:8px 22px}}
h1{{font-family:AK;font-weight:800;font-size:86px;line-height:1.05;margin:22px 0 6px}}
.sub{{font-size:30px;opacity:.95}}
.bot{{flex:1;min-height:0;padding:22px 56px 0;overflow:hidden;font-size:var(--f,32px)}}
h2{{font-family:AK;font-weight:800;font-size:1.05em;margin:.5em 0 .25em;color:#9b2c2c;display:flex;align-items:center;gap:12px}}
h2::before{{content:"";width:10px;height:1em;border-radius:5px;background:#e3a400}}
ol{{list-style:none;margin:0;padding:0;line-height:1.28}}
li{{display:flex;gap:16px;align-items:flex-start;padding:.32em 0;border-bottom:2px solid #d6dfe5}}
li .em{{flex:0 0 auto;font-size:1.1em}}
li b{{display:block;font-weight:600}}
li small{{display:block;font-size:.66em;color:#52677a;line-height:1.3;margin-top:2px}}
.foot{{display:flex;justify-content:space-between;align-items:center;gap:20px;background:#16324a;color:#fff;padding:24px 56px;margin-top:16px;font-size:24px}}
.foot b{{color:#ffd45c;font-size:28px}}
</style></head><body><div class="card">
<div class="top"><div class="brand"><img src="{LOGO}" alt="">{'<span>సులభం</span>' if m=='te' else '<span>Sulabham</span>'}</div><div class="date">{date}</div>
<h1>🌅 {h[0]}</h1><div class="sub">{h[1]}</div></div>
<div class="bot" id="bx">{day_section}{article_section}</div>
<div class="foot"><div><b>{h[4]}</b><br>{SITE_URL}/today.html</div><div style="font-size:50px">👉</div></div>
</div><script>document.fonts.ready.then(function(){{var b=document.getElementById('bx'),f=32;while(b.scrollHeight>b.clientHeight+2&&f>16){{f--;document.documentElement.style.setProperty('--f',f+'px')}}window.__fit={{font:f,over:b.scrollHeight>b.clientHeight+2}};}});</script></body></html>"""

def validate(D):
    assert D['date'] and D['day']['en'] and D['day']['te']
    ids = set()
    for it in D['items']:
        for k in REQ: assert k in it, f"{it.get('id')}: missing {k}"
        assert it['id'] not in ids, 'duplicate id ' + it['id']; ids.add(it['id'])
        assert it['kind'] in ('day', 'article')
        def bi(o, where):
            assert isinstance(o, dict) and o.get('en') and o.get('te'), f"{it['id']}: {where} needs en+te"
            assert not re.search(r'[\u4e00-\u9fff]', o['te']), f"{it['id']}: {where} Telugu contains unexpected CJK characters"
        for k in ('tag', 'title', 'line', 'trap', 'tip', 'mains', 'src'):
            if k in it: bi(it[k], k)
        for p in it['easy']: bi(p, 'easy')
        for r in it['facts']: bi(r[0], 'fact key'); bi(r[1], 'fact value')
        if 'chain' in it: bi(it['chain']['h'], 'chain'); [bi(x, 'chain item') for x in it['chain']['l']]
        for pc in it.get('pics', []):
            assert pc['type'] in ('timeline', 'flow', 'compare', 'dots', 'bars', 'map', 'mindmap'), f"{it['id']}: bad pic type"
            if pc['type'] == 'mindmap': bi(pc['c'], 'mindmap centre'); assert 3 <= len(pc['br']) <= 8, 'mindmap: 3-8 branches'; [bi(b['t'], 'mindmap branch') or [bi(z, 'mindmap leaf') for z in b.get('l', [])] for b in pc['br']]
            if pc['type'] == 'map': MAPS.validate(pc)
            if 'h' in pc: bi(pc['h'], 'pic h')
            if 'cap' in pc: bi(pc['cap'], 'pic cap')
            if pc['type'] in ('timeline', 'flow', 'bars'): [bi(x['t'], 'pic item') for x in pc['items']]
            if pc['type'] == 'bars': assert all(isinstance(x['v'], (int, float)) for x in pc['items'])
            if pc['type'] == 'compare': [bi(c['h'], 'pic') or [bi(x, 'pic') for x in c['l']] for c in (pc['a'], pc['b'])]
            if pc['type'] == 'dots': [bi(g['t'], 'pic') for g in pc['groups']]
        assert it.get('refs'), f"{it['id']}: add at least one source in refs"
        for r in it['refs']: assert r.get('t') and str(r.get('u','')).startswith('https://'), f"{it['id']}: each ref needs t and an https:// u"
        if 'mcq' in it:
            q = it['mcq']; bi(q['q'], 'mcq'); [bi(x, 'mcq st') for x in q['st']]; assert len(q['o']) == 4; [bi(x, 'mcq option') for x in q['o']]
            assert 0 <= q['a'] < 4; bi(q['why'], 'mcq why')

def validate_words(D):
    W = D.get('words')
    if not W: return
    ids = {it['id'] for it in D['items']}
    assert len(W) == 5, 'words: exactly 5 words of the day'
    for i, w in enumerate(W):
        for k in ('w', 'te', 'en', 'ex'): assert str(w.get(k, '')).strip(), f'words[{i}]: needs {k}'
        assert not re.search(r'[\u4e00-\u9fff]', w['te']), f'words[{i}]: Telugu contains unexpected CJK characters'
        # topic is optional metadata and is not used by the word-card renderer.
        # Keep the five bilingual vocabulary entries if Gemini supplies a stale/nonexistent
        # topic id; discard only that invalid metadata rather than blocking the edition.
        if w.get('topic') not in ids:
            w.pop('topic', None)

def words_text(D, cdir):
    W = D.get('words')
    if not W: return
    for m in ('en', 'te'):
        h = '📚 *సులభం · నేటి 5 కొత్త పదాలు*' if m == 'te' else "📚 *Sulabham · Today's 5 new words*"
        L = [h + ' | ' + D['day'][m], '']
        for n, w in enumerate(W, 1):
            definition = w['en'] if m == 'en' else w['te']
            L.append(f"{n}. *{w['w']}* — {definition}")
            L.append(f"   Example: “{w['ex']}”" if m == 'en' else f"   ఉదాహరణ: “{w['ex']}”")
        L += ['', ('👉 ' + ('నేటి అంశాలు: ' if m == 'te' else "Today's topics: ") + f"https://{SITE_URL}/today.html?d={D['date']}" + ('&m=te' if m == 'te' else ''))]
        open(os.path.join(cdir, f'words-{m}.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')

async def main(src):
    global CAPDIR
    D = json.load(open(src, encoding='utf-8'))
    # Gemini may choose a bars visual but omit numeric values. Preserve its
    # bilingual labels as a flow instead of crashing the entire morning edition.
    for it in D.get('items', []):
        for pc in it.get('pics', []):
            if pc.get('type') == 'bars' and any(
                not isinstance(x.get('v'), (int, float)) for x in pc.get('items', [])
            ):
                if all(isinstance(x, dict) and x.get('t') for x in pc.get('items', [])):
                    pc['type'] = 'flow'
                    pc['items'] = [{'i': '📊', 't': x['t']} for x in pc['items']]
                else:
                    it['pics'].remove(pc)
    # Gemini can occasionally emit an incomplete dots visual. The documented schema
    # requires groups[]. Convert a usable labelled items[] payload to a flow;
    # otherwise drop only the malformed optional visual, never fail the whole edition.
    for it in D.get('items', []):
        for pc in list(it.get('pics', [])):
            if pc.get('type') == 'dots' and not isinstance(pc.get('groups'), list):
                labelled = pc.get('items')
                if isinstance(labelled, list) and labelled and all(
                    isinstance(x, dict) and isinstance(x.get('t'), dict) for x in labelled
                ):
                    pc['type'] = 'flow'
                    pc['items'] = [{'i': '•', 't': x['t']} for x in labelled]
                    pc.pop('groups', None)
                else:
                    it['pics'].remove(pc)
    validate(D)
    if D.get('quiz'): validate_quiz(D)
    validate_words(D)
    idx_p = os.path.join(ROOT, 'days', 'index.json')
    idx = json.load(open(idx_p)) if os.path.exists(idx_p) else []
    if D['date'] not in idx: idx.append(D['date'])
    idx.sort(reverse=True); json.dump(idx, open(idx_p, 'w'), separators=(',', ':'))
    cdir = os.path.join(ROOT, 'cards', D['date']); os.makedirs(cdir, exist_ok=True)
    nm = sum(MAPS.build(it.get('pics', []), cdir, f"map-{it['id']}", f"cards/{D['date']}") for it in D['items'])
    if nm: json.dump(D, open(src, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    CAPDIR = cdir + '/_cap'
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={'width': 1080, 'height': 1350})
        for it in D['items']:
            for m in ('en', 'te'):
                await pg.set_content(page(D, it, m)); await pg.wait_for_timeout(250)
                await pg.screenshot(path=os.path.join(cdir, f"{it['id']}-{m}.png"))
        for m in ('en', 'te'):
            await pg.set_content(summary_page(D, m)); await pg.wait_for_timeout(300)
            await pg.screenshot(path=os.path.join(cdir, f"summary-{m}.png"))
        for m in ('en', 'te') if D.get('quiz') else ():
            await pg.set_content(quiz_page(D, m)); await pg.wait_for_timeout(250)
            await pg.screenshot(path=os.path.join(cdir, f"quiz-{m}.png"))
        await b.close()
    import subprocess; subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'compress_cards.py'), cdir], check=False)
    for m in ('en', 'te') if D.get('quiz') else (): quiz_texts(D, m, cdir); quiz_polls(D, m, cdir)
    for m in ('en', 'te'): caption(D, m)
    words_text(D, cdir)
    # merge captions into one file per language
    for m in ('en', 'te'):
        parts = []
        for it in D['items']:
            parts.append(f"===== Photo: {it['id']}-{m}.png =====\n" + open(os.path.join(CAPDIR, f"{it['id']}-{m}.txt"), encoding='utf-8').read())
        parts.append('===== One text post with all topics =====\n' + open(os.path.join(CAPDIR, f'all-{m}.txt'), encoding='utf-8').read())
        open(os.path.join(cdir, f'captions-{m}.txt'), 'w', encoding='utf-8').write('\n\n'.join(parts))
    import shutil; shutil.rmtree(CAPDIR)
    print('done', D['date'], len(D['items']), 'items ->', cdir)

if __name__ == '__main__':
    asyncio.run(main(sys.argv[1]))
