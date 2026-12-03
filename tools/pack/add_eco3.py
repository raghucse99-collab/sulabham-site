# Incrementally add Economy Vol 3 + Mock Test 3 to the existing pack WITHOUT changing the code or salt.
# usage: PACK_CODE=G12-XXXXXX python3 add_eco3.py <repo root> <dir with source PDFs + emt3.json>   (code is never stored in the repo)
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
pe, pt = os.path.join(SRC, 'APPSC_Economy_Vol3_Agriculture_Industry_Services.pdf'), os.path.join(SRC, 'APPSC_Economy_Vol3_Agriculture_Industry_Services_Telugu.pdf')
soc = next((s for s in pack['subjects'] if s['id'] == 'eco'), None)
if soc is None:
    soc = {'id': 'eco', 'name': B('Indian & AP Economy', 'భారత & ఏపీ ఆర్థిక వ్యవస్థ'), 'icon': '💹', 'color': '#2e7d32', 'done': False,
           'marks': B('Group 2 Mains Paper II Section A (75 marks); Group 1 Prelims Paper I Part C — Indian and AP Economy and Planning', 'గ్రూప్ 2 మెయిన్స్ పేపర్ II సెక్షన్ A (75 మార్కులు); గ్రూప్ 1 ప్రిలిమ్స్ పేపర్ I పార్ట్ C — భారత, ఏపీ ఆర్థిక వ్యవస్థ, ప్రణాళిక'),
           'coverage': {'en': 'pk/free/eco-syllabus-coverage-en.pdf', 'te': 'pk/free/eco-syllabus-coverage-te.pdf'}, 'vols': [], 'tests': [], 'soon': [], 'status': {}}
    pack['subjects'].append(soc)
soc['vols'] = [v for v in soc['vols'] if v['n'] != 3]
v = {'n': 3, 'title': B('Volume 3 — Agriculture, Industry and Services', 'సంపుటి 3 — వ్యవసాయం, పరిశ్రమ, సేవలు'),
 'desc': B('Cropping pattern, production and productivity (2025-26 final estimates), agricultural finance (KCC, PMFBY, NABARD) and marketing (APMC, e-NAM, FPOs), MSP (kharif 2026-27, rabi 2027-28), procurement, PDS and NFSA, industrial development and MSMEs, New Industrial Policy 1991, disinvestment, Ease of Doing Business, industrial sickness and IBC, services and IT — with Andhra Pradesh links · picture-led, 7 chapters, mini-MCQs', 'పంటల సరళి, ఉత్పత్తి, ఉత్పాదకత (2025-26 తుది అంచనాలు), వ్యవసాయ రుణం (KCC, PMFBY, NABARD), మార్కెటింగ్ (APMC, e-NAM, FPOలు), MSP (ఖరీఫ్ 2026-27, రబీ 2027-28), సేకరణ, PDS, NFSA, పారిశ్రామికాభివృద్ధి, MSMEలు, నూతన పారిశ్రామిక విధానం 1991, ఉపసంహరణ, వ్యాపార సౌలభ్యం, పారిశ్రామిక రుగ్మత, IBC, సేవలు, IT — ఆంధ్రప్రదేశ్ లింకులతో · చిత్రాలతో, 7 అధ్యాయాలు'),
 'free': False, 'pages': {'en': len(PdfReader(pe).pages), 'te': len(PdfReader(pt).pages)}, 'sample': {}}
for m, s in (('en', pe), ('te', pt)):
    dst = f'pk/sample/eco-vol3-{m}-sample.pdf'; sample(s, dst); v['sample'][m] = dst
v['enc'] = {'en': locked_file(pe, 'eco-vol3-en'), 'te': locked_file(pt, 'eco-vol3-te')}
soc['vols'].append(v); soc['vols'].sort(key=lambda x: x['n'])
qs = json.load(open(os.path.join(SRC, 'emt3.json'), encoding='utf-8')); assert len(qs) == 50
soc['tests'] = [t for t in soc['tests'] if t['id'] != 'eco-mt3']
soc['tests'].append({'id': 'eco-mt3', 'title': B('Economy Mock Test 3 — Agriculture, Industry and Services', 'ఆర్థిక మాక్ టెస్ట్ 3 — వ్యవసాయం, పరిశ్రమ, సేవలు'), 'n': 50, 'free_all': False, 'enc': locked_file(os.path.join(SRC, 'APPSC_Economy_MockTest3_ExamPattern_Bilingual.pdf'), 'eco-mt3')})
pack['tests']['eco-mt3'] = qs[:pack['free_q']]; locked['tests']['eco-mt3'] = qs[pack['free_q']:]
soc['status'] = B('Volumes 1–3 ready · Volume 4 coming', 'సంపుటాలు 1–3 సిద్ధం · సంపుటి 4 త్వరలో')
soc['soon'] = [B('Vol 4 — Andhra Pradesh Economy', 'సంపుటి 4 — ఆంధ్రప్రదేశ్ ఆర్థిక వ్యవస్థ')]
for m, nm in (('en', 'English'), ('te', 'Telugu')):
    shutil.copy(os.path.join(SRC, f'APPSC_Economy_Syllabus_Coverage_{nm}.pdf'), os.path.join(R, f'pk/free/eco-syllabus-coverage-{m}.pdf'))
pack['enc'] = b64(enc(json.dumps(locked, ensure_ascii=False).encode()))
json.dump(pack, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok; subjects', [s['id'] for s in pack['subjects']], 'vols', [x['n'] for x in soc['vols']], 'tests', [t['id'] for t in soc['tests']])
