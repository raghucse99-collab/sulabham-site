# Incrementally add Economy Vol 4 + Mock Test 4 to the existing pack WITHOUT changing the code or salt.
# usage: PACK_CODE=G12-XXXXXX python3 add_eco4.py <repo root> <dir with source PDFs + emt4.json>   (code is never stored in the repo)
import json, os, sys, base64, re, shutil, secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from pypdf import PdfReader, PdfWriter
R, SRC = sys.argv[1], sys.argv[2]
pj = os.path.join(R, 'pk/pack.json'); pack = json.load(open(pj, encoding='utf-8'))
code = re.sub(r'[^A-Z0-9]', '', os.environ['PACK_CODE'].upper())
KEY = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(pack['salt']), iterations=pack['iter']).derive(code.encode())
g = AESGCM(KEY); b64 = lambda b: base64.b64encode(b).decode()
def enc(b): n = secrets.token_bytes(12); return n + g.encrypt(n, b, None)
raw = base64.b64decode(pack['enc']); locked = json.loads(g.decrypt(raw[:12], raw[12:], None))  # raises if code wrong
def locked_file(src, fid):
    d = open(src, 'rb').read(); fn = f'pk/files/{fid}.bin'; open(os.path.join(R, fn), 'wb').write(enc(d)); return {'file': fn, 'kb': round(len(d) / 1024)}
def sample(src, dst, n=3):
    r = PdfReader(src); w = PdfWriter()
    for i in range(min(n, len(r.pages))): w.add_page(r.pages[i])
    w.write(os.path.join(R, dst))
B = lambda en, te: {'en': en, 'te': te}
B = lambda en, te: {'en': en, 'te': te}
pe, pt = os.path.join(SRC, 'APPSC_Economy_Vol4_Andhra_Pradesh_Economy.pdf'), os.path.join(SRC, 'APPSC_Economy_Vol4_Andhra_Pradesh_Economy_Telugu.pdf')
soc = next((s for s in pack['subjects'] if s['id'] == 'eco'), None)
if soc is None:
    soc = {'id': 'eco', 'name': B('Indian & AP Economy', 'భారత & ఏపీ ఆర్థిక వ్యవస్థ'), 'icon': '💹', 'color': '#2e7d32', 'done': False,
           'marks': B('Group 2 Mains Paper II Section A (75 marks); Group 1 Prelims Paper I Part C — Indian and AP Economy and Planning', 'గ్రూప్ 2 మెయిన్స్ పేపర్ II సెక్షన్ A (75 మార్కులు); గ్రూప్ 1 ప్రిలిమ్స్ పేపర్ I పార్ట్ C — భారత, ఏపీ ఆర్థిక వ్యవస్థ, ప్రణాళిక'),
           'coverage': {'en': 'pk/free/eco-syllabus-coverage-en.pdf', 'te': 'pk/free/eco-syllabus-coverage-te.pdf'}, 'vols': [], 'tests': [], 'soon': [], 'status': {}}
    pack['subjects'].append(soc)
soc['vols'] = [v for v in soc['vols'] if v['n'] != 4]
v = {'n': 4, 'title': B('Volume 4 — Andhra Pradesh Economy', 'సంపుటి 4 — ఆంధ్రప్రదేశ్ ఆర్థిక వ్యవస్థ'),
 'desc': B('GSDP, sector shares and per capita income (2025-26), AP revenue, expenditure, debt and the Budget 2026-27 with Super Six schemes, Finance Commissions (15th and 16th), AP Reorganisation Act 2014, SASCI, Polavaram and externally aided projects, agriculture and allied sectors, cooperatives and marketing, Industrial Policy 4.0, single window, MSMEs, corridors and ports, services, IT and e-governance — all regions of AP · picture-led, 7 chapters, mini-MCQs', 'GSDP, రంగాల వాటా, తలసరి ఆదాయం (2025-26), ఏపీ ఆదాయం, వ్యయం, అప్పులు, సూపర్ సిక్స్‌తో బడ్జెట్ 2026-27, ఆర్థిక సంఘాలు (15, 16), ఏపీ పునర్వ్యవస్థీకరణ చట్టం 2014, SASCI, పోలవరం, విదేశీ సహాయ ప్రాజెక్టులు, వ్యవసాయం, అనుబంధ రంగాలు, సహకార సంఘాలు, మార్కెటింగ్, పారిశ్రామిక విధానం 4.0, సింగిల్ విండో, MSMEలు, కారిడార్లు, ఓడరేవులు, సేవలు, IT, ఈ-పాలన — ఏపీ అన్ని ప్రాంతాలు · చిత్రాలతో, 7 అధ్యాయాలు'),
 'free': False, 'pages': {'en': len(PdfReader(pe).pages), 'te': len(PdfReader(pt).pages)}, 'sample': {}}
for m, s in (('en', pe), ('te', pt)):
    dst = f'pk/sample/eco-vol4-{m}-sample.pdf'; sample(s, dst); v['sample'][m] = dst
v['enc'] = {'en': locked_file(pe, 'eco-vol4-en'), 'te': locked_file(pt, 'eco-vol4-te')}
soc['vols'].append(v); soc['vols'].sort(key=lambda x: x['n'])
qs = json.load(open(os.path.join(SRC, 'emt4.json'), encoding='utf-8')); assert len(qs) == 50
soc['tests'] = [t for t in soc['tests'] if t['id'] != 'eco-mt4']
soc['tests'].append({'id': 'eco-mt4', 'title': B('Economy Mock Test 4 — Andhra Pradesh Economy', 'ఆర్థిక మాక్ టెస్ట్ 4 — ఆంధ్రప్రదేశ్ ఆర్థిక వ్యవస్థ'), 'n': 50, 'free_all': False, 'enc': locked_file(os.path.join(SRC, 'APPSC_Economy_MockTest4_ExamPattern_Bilingual.pdf'), 'eco-mt4')})
pack['tests']['eco-mt4'] = qs[:pack['free_q']]; locked['tests']['eco-mt4'] = qs[pack['free_q']:]
soc['status'] = B('Complete — 4 volumes (incl. Andhra Pradesh economy) + 4 mock tests', 'పూర్తి — 4 సంపుటాలు (ఆంధ్రప్రదేశ్ ఆర్థిక వ్యవస్థతో) + 4 మాక్ టెస్ట్\u200cలు')
soc['soon'] = []
soc['done'] = True
for m, nm in (('en', 'English'), ('te', 'Telugu')):
    shutil.copy(os.path.join(SRC, f'APPSC_Economy_Syllabus_Coverage_{nm}.pdf'), os.path.join(R, f'pk/free/eco-syllabus-coverage-{m}.pdf'))
pack['enc'] = b64(enc(json.dumps(locked, ensure_ascii=False).encode()))
json.dump(pack, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok; subjects', [s['id'] for s in pack['subjects']], 'vols', [x['n'] for x in soc['vols']], 'tests', [t['id'] for t in soc['tests']])
