# Incrementally add Indian Society Vol 2 + Mock Test 2 to the existing pack WITHOUT changing the code or salt.
# usage: PACK_CODE=G12-XXXXXX python3 add_soc2.py <repo root> <dir with source PDFs + smt2.json>   (code is never stored in the repo)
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
pe, pt = os.path.join(SRC, 'APPSC_Indian_Society_Vol2_Issues_Welfare.pdf'), os.path.join(SRC, 'APPSC_Indian_Society_Vol2_Issues_Welfare_Telugu.pdf')
soc = next((s for s in pack['subjects'] if s['id'] == 'soc'), None)
if soc is None:
    soc = {'id': 'soc', 'name': B('Indian Society', 'భారతీయ సమాజం'), 'icon': '👥', 'color': '#00796b', 'done': False,
           'marks': B('Group 2 Screening Test — Section: Indian Society (30 questions)', 'గ్రూప్ 2 స్క్రీనింగ్ టెస్ట్ — విభాగం: భారతీయ సమాజం (30 ప్రశ్నలు)'),
           'coverage': {'en': 'pk/free/soc-syllabus-coverage-en.pdf', 'te': 'pk/free/soc-syllabus-coverage-te.pdf'}, 'vols': [], 'tests': [], 'soon': [], 'status': {}}
    pack['subjects'].append(soc)
soc['vols'] = [v for v in soc['vols'] if v['n'] != 2]
v = {'n': 2, 'title': B('Volume 2 — Social Issues and Welfare Mechanism', 'సంపుటి 2 — సామాజిక సమస్యలు, సంక్షేమ యంత్రాంగం'),
 'desc': B('Casteism, communalism, regionalism, crime against women, child abuse and child labour, youth unrest; public policies and welfare programmes (incl. AP schemes); constitutional and statutory provisions for SCs/STs, minorities/BCs, women, the disabled and children · NCRB 2024, PLFS 2025, BNS sections, AP case studies · 10 chapters, mini-MCQs', 'కులతత్వం, మతతత్వం, ప్రాంతీయతత్వం, మహిళలపై నేరాలు, బాలలపై వేధింపులు, బాల కార్మికులు, యువత అసంతృప్తి; ప్రభుత్వ విధానాలు, సంక్షేమ పథకాలు (ఏపీ పథకాలతో); SC/ST, మైనారిటీ/BC, మహిళలు, దివ్యాంగులు, బాలలకు రాజ్యాంగ, చట్టబద్ధ నిబంధనలు · NCRB 2024, PLFS 2025, BNS సెక్షన్లు, ఏపీ కేస్ స్టడీలు · 10 అధ్యాయాలు'),
 'free': False, 'pages': {'en': len(PdfReader(pe).pages), 'te': len(PdfReader(pt).pages)}, 'sample': {}}
for m, s in (('en', pe), ('te', pt)):
    dst = f'pk/sample/soc-vol2-{m}-sample.pdf'; sample(s, dst); v['sample'][m] = dst
v['enc'] = {'en': locked_file(pe, 'soc-vol2-en'), 'te': locked_file(pt, 'soc-vol2-te')}
soc['vols'].append(v); soc['vols'].sort(key=lambda x: x['n'])
qs = json.load(open(os.path.join(SRC, 'smt2.json'), encoding='utf-8')); assert len(qs) == 50
soc['tests'] = [t for t in soc['tests'] if t['id'] != 'soc-mt2']
soc['tests'].append({'id': 'soc-mt2', 'title': B('Indian Society Mock Test 2 — Social Issues and Welfare Mechanism', 'భారతీయ సమాజం మాక్ టెస్ట్ 2 — సామాజిక సమస్యలు, సంక్షేమ యంత్రాంగం'), 'n': 50, 'free_all': False, 'enc': locked_file(os.path.join(SRC, 'APPSC_Indian_Society_MockTest2_ExamPattern_Bilingual.pdf'), 'soc-mt2')})
pack['tests']['soc-mt2'] = qs[:pack['free_q']]; locked['tests']['soc-mt2'] = qs[pack['free_q']:]
soc['status'] = B('Both volumes ready · all 18 topics covered', 'రెండు సంపుటాలూ సిద్ధం · 18 అంశాలూ కవర్')
soc['soon'] = []; soc['done'] = True
for m, nm in (('en', 'English'), ('te', 'Telugu')):
    shutil.copy(os.path.join(SRC, f'APPSC_Indian_Society_Syllabus_Coverage_{nm}.pdf'), os.path.join(R, f'pk/free/soc-syllabus-coverage-{m}.pdf'))
pack['enc'] = b64(enc(json.dumps(locked, ensure_ascii=False).encode()))
json.dump(pack, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok; subjects', [s['id'] for s in pack['subjects']], 'vols', [x['n'] for x in soc['vols']], 'tests', [t['id'] for t in soc['tests']])
