# Incrementally add Polity Vol 5 + Mock Test 5 to the existing pack WITHOUT changing the code or salt.
# usage: PACK_CODE=G12-XXXXXX python3 add_pol5.py <repo root> <dir with source PDFs + pmt5.json>   (code is never stored in the repo)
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
pe, pt = os.path.join(SRC, 'APPSC_Polity_Vol5_Cases_Laws_Current_Polity.pdf'), os.path.join(SRC, 'APPSC_Polity_Vol5_Cases_Laws_Current_Polity_Telugu.pdf')
pol = next(s for s in pack['subjects'] if s['id'] == 'pol')
pol['vols'] = [v for v in pol['vols'] if v['n'] != 5]
v = {'n': 5, 'title': B('Volume 5 — Cases, Laws, Current Polity and International Relations', 'సంపుటి 5 — కేసులు, చట్టాలు, తాజా పాలిటీ, అంతర్జాతీయ సంబంధాలు'),
 'desc': B('Landmark judgments by theme; basic knowledge of laws (hierarchy of courts, order and decree, BNS/BNSS/BSA, Nirbhaya Act, four Labour Codes, IT Act and cyber crime, income/corporate tax and GST); policies, implementation and civil services; latest bills, Acts and judgments 2024–26; Andhra Pradesh and Telangana polity; India\'s foreign policy · picture-led, 11 chapters, mini-MCQs', 'అంశాల వారీగా ముఖ్య తీర్పులు; చట్టాల ప్రాథమిక జ్ఞానం (కోర్టుల అంచెలు, ఆర్డర్, డిక్రీ, BNS/BNSS/BSA, నిర్భయ చట్టం, నాలుగు కార్మిక కోడ్‌లు, IT చట్టం, సైబర్ నేరాలు, ఆదాయ/కార్పొరేట్ పన్ను, GST); విధానాలు, అమలు, సివిల్ సర్వీసులు; తాజా బిల్లులు, చట్టాలు, తీర్పులు 2024–26; ఆంధ్రప్రదేశ్, తెలంగాణ పాలిటీ; భారత విదేశాంగ విధానం · చిత్రాలతో, 11 అధ్యాయాలు'),
 'free': False, 'pages': {'en': len(PdfReader(pe).pages), 'te': len(PdfReader(pt).pages)}, 'sample': {}}
for m, s in (('en', pe), ('te', pt)):
    dst = f'pk/sample/pol-vol5-{m}-sample.pdf'; sample(s, dst); v['sample'][m] = dst
v['enc'] = {'en': locked_file(pe, 'pol-vol5-en'), 'te': locked_file(pt, 'pol-vol5-te')}
pol['vols'].append(v); pol['vols'].sort(key=lambda x: x['n'])
qs = json.load(open(os.path.join(SRC, 'pmt5.json'), encoding='utf-8')); assert len(qs) == 50
pol['tests'] = [t for t in pol['tests'] if t['id'] != 'pol-mt5']
pol['tests'].append({'id': 'pol-mt5', 'title': B('Polity Mock Test 5 — Cases, Laws, Current Polity and International Relations', 'పాలిటీ మాక్ టెస్ట్ 5 — కేసులు, చట్టాలు, తాజా పాలిటీ, అంతర్జాతీయ సంబంధాలు'), 'n': 50, 'free_all': False, 'enc': locked_file(os.path.join(SRC, 'APPSC_Polity_MockTest5_ExamPattern_Bilingual.pdf'), 'pol-mt5')})
pack['tests']['pol-mt5'] = qs[:pack['free_q']]; locked['tests']['pol-mt5'] = qs[pack['free_q']:]
pol['status'] = B('All 5 volumes ready · Ethics volume (Mains) coming', 'మొత్తం 5 సంపుటాలు సిద్ధం · నైతికత సంపుటి (మెయిన్స్) త్వరలో')
pol['soon'] = [B('Ethics volume — Mains Paper III items 11–14', 'నైతికత సంపుటి — మెయిన్స్ పేపర్ III అంశాలు 11–14')]
for m, nm in (('en', 'English'), ('te', 'Telugu')):
    shutil.copy(os.path.join(SRC, f'APPSC_Polity_Syllabus_Coverage_{nm}.pdf'), os.path.join(R, f'pk/free/pol-syllabus-coverage-{m}.pdf'))
pack['enc'] = b64(enc(json.dumps(locked, ensure_ascii=False).encode()))
json.dump(pack, open(pj, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('ok; vols', [x['n'] for x in pol['vols']], 'tests', [t['id'] for t in pol['tests']], 'soon', [s['en'][:5] for s in pol['soon']])
