# Incrementally add Indian Society Vol 1 + Mock Test 1 (new subject "soc") to the existing pack WITHOUT changing the code or salt.
# usage: PACK_CODE=G12-XXXXXX python3 add_soc1.py <repo root> <dir with source PDFs + smt1.json>   (code is never stored in the repo)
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
pe, pt = os.path.join(SRC, 'APPSC_Indian_Society_Vol1_Structure.pdf'), os.path.join(SRC, 'APPSC_Indian_Society_Vol1_Structure_Telugu.pdf')
soc = next((s for s in pack['subjects'] if s['id'] == 'soc'), None)
if soc is None:
    soc = {'id': 'soc', 'name': B('Indian Society', 'భారతీయ సమాజం'), 'icon': '👥', 'color': '#00796b', 'done': False,
           'marks': B('Group 2 Screening Test — Section: Indian Society (30 questions)', 'గ్రూప్ 2 స్క్రీనింగ్ టెస్ట్ — విభాగం: భారతీయ సమాజం (30 ప్రశ్నలు)'),
           'coverage': {'en': 'pk/free/soc-syllabus-coverage-en.pdf', 'te': 'pk/free/soc-syllabus-coverage-te.pdf'}, 'vols': [], 'tests': [], 'soon': [], 'status': {}}
    pack['subjects'].append(soc)
soc['vols'] = [v for v in soc['vols'] if v['n'] != 1]
v = {'n': 1, 'title': B('Volume 1 — Structure of Indian Society', 'సంపుటి 1 — భారతీయ సమాజ నిర్మాణం'),
 'desc': B('Family, marriage, kinship, caste, tribe, ethnicity, religion and women — thinkers and their books, Census figures, laws, PVTGs, secularism, women\'s status and empowerment, with Andhra Pradesh examples from every region · picture-led, 8 chapters, mini-MCQs', 'కుటుంబం, వివాహం, బంధుత్వం, కులం, తెగ, జాతీయత, మతం, మహిళలు — ఆలోచనాపరులు, గ్రంథాలు, జనాభా లెక్కల సంఖ్యలు, చట్టాలు, PVTGలు, లౌకికవాదం, మహిళల స్థితి, సాధికారత; ప్రతి ప్రాంతం నుంచి ఆంధ్రప్రదేశ్ ఉదాహరణలు · చిత్రాలతో, 8 అధ్యాయాలు'),
 'free': False, 'pages': {'en': len(PdfReader(pe).pages), 'te': len(PdfReader(pt).pages)}, 'sample': {}}
for m, s in (('en', pe), ('te', pt)):
    dst = f'pk/sample/soc-vol1-{m}-sample.pdf'; sample(s, dst); v['sample'][m] = dst
v['enc'] = {'en': locked_file(pe, 'soc-vol1-en'), 'te': locked_file(pt, 'soc-vol1-te')}
soc['vols'].append(v); soc['vols'].sort(key=lambda x: x['n'])
qs = json.load(open(os.path.join(SRC, 'smt1.json'), encoding='utf-8')); assert len(qs) == 50
soc['tests'] = [t for t in soc['tests'] if t['id'] != 'soc-mt1']
soc['tests'].append({'id': 'soc-mt1', 'title': B('Indian Society Mock Test 1 — Structure of Indian Society', 'భారతీయ సమాజం మాక్ టెస్ట్ 1 — భారతీయ సమాజ నిర్మాణం'), 'n': 50, 'free_all': False, 'enc': locked_file(os.path.join(SRC, 'APPSC_Indian_Society_MockTest1_ExamPattern_Bilingual.pdf'), 'soc-mt1')})
pack['tests']['soc-mt1'] = qs[:pack['free_q']]; locked['tests']['soc-mt1'] = qs[pack['free_q']:]
soc['status'] = B('Volume 1 ready · Volume 2 coming', 'సంపుటి 1 సిద్ధం · సంపుటి 2 త్వరలో')
soc['soon'] = [B('Vol 2 — Social Issues and Welfare Mechanism', 'సంపుటి 2 — సామాజిక సమస్యలు, సంక్షేమ యంత్రాంగం')]
for m, nm in (('en', 'English'), ('te', 'Telugu')):
    shutil.copy(os.path.join(SRC, f'APPSC_Indian_Society_Syllabus_Coverage_{nm}.pdf'), os.path.join(R, f'pk/free/soc-syllabus-coverage-{m}.pdf'))
pack['enc'] = b64(enc(json.dumps(locked, ensure_ascii=False).encode()))
json.dump(pack, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok; subjects', [s['id'] for s in pack['subjects']], 'vols', [x['n'] for x in soc['vols']], 'tests', [t['id'] for t in soc['tests']])
