"""Download freely licensed images from Wikimedia Commons for study books.
list.txt lines: key|query   (query 'File:Name.jpg' = exact file; otherwise a Commons search)"""
import json, os, re, sys, time, urllib.parse, urllib.request
D=os.path.dirname(os.path.abspath(__file__)); IMG=os.path.join(D,'img'); os.makedirs(IMG,exist_ok=True)
UA={'User-Agent':'SulabhamStudyBot/1.0 (https://sulabham.in; education)'}
CR=os.path.join(D,'credits.json'); cred=json.load(open(CR)) if os.path.exists(CR) else {}
def get(url):
    for k in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60).read()
        except Exception as e:
            print('retry',k,url[:90],e); time.sleep(3+k*4)
    return None
API='https://commons.wikimedia.org/w/api.php?'
def info(q):
    p={'action':'query','format':'json','prop':'imageinfo','iiprop':'url|mime|extmetadata','iiurlwidth':'1000'}
    if q.startswith('File:'): p['titles']=q
    else: p.update({'generator':'search','gsrsearch':'filetype:bitmap '+q,'gsrnamespace':'6','gsrlimit':'6'})
    r=get(API+urllib.parse.urlencode(p))
    if not r: return None
    pages=list(json.loads(r).get('query',{}).get('pages',{}).values())
    pages.sort(key=lambda x:x.get('index',0))
    for pg in pages:
        ii=(pg.get('imageinfo') or [{}])[0]
        if ii.get('mime') in ('image/jpeg','image/png') and ii.get('thumburl'):
            m=ii.get('extmetadata',{})
            g=lambda k: re.sub('<[^>]+>','',m.get(k,{}).get('value',''))[:160]
            return pg['title'],ii['thumburl'],{'title':pg['title'],'artist':g('Artist'),'license':g('LicenseShortName'),'url':ii.get('descriptionurl','')}
    return None
for line in open(os.path.join(D,'list.txt'),encoding='utf-8'):
    line=line.strip()
    if not line or line.startswith('#') or '|' not in line: continue
    key,q=[x.strip() for x in line.split('|',1)]
    out=os.path.join(IMG,key+'.jpg')
    if os.path.exists(out): continue
    r=info(q)
    if not r and q.startswith('File:'): r=info(q[5:].rsplit('.',1)[0])
    if not r: print('NOT FOUND',key,q); continue
    t,u,c=r; b=get(u)
    if not b: print('FAILED',key); continue
    open(out,'wb').write(b); cred[key]=c; print('ok',key,t)
    time.sleep(0.4)
json.dump(cred,open(CR,'w'),ensure_ascii=False,indent=1)
