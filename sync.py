"""Read only seven public list pages; publish metadata, never site code or credentials."""
from html import unescape
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from pathlib import Path
from datetime import datetime, timezone
import json,re,time,hashlib,io
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS=20_000_000
PUBLISHED='https://fardouspcq.github.io/alquriyah-city-public-feed/'
PHOTOHOST='kzqctbwzyunseunotrvy.supabase.co'
PHOTO=re.compile(r'<img\b[^>]*\bsrc="([^"]+)"',re.I|re.S)
ROOT="https://alqurya.com"
PAGES={"martyrs":"/martyrs","events":"/events/category/events","battles":"/events/category/battles","demonstrations":"/events/category/demonstrations","history":"/city","media":"/media","services":"/services"}
LABELS={"doctors":"الأطباء","fuel":"المحروقات","hospitals":"المستشفيات","other":"خدمات أخرى","pharmacies":"الصيدليات","restaurants":"المطاعم","schools":"المدارس","shops":"المحلات","trades":"الحرف والمهن"}
HEAD=re.compile(r"<h[234]\b[^>]*>(.*?)</h[234]>",re.S|re.I)
LINK=re.compile(r'<a\b[^>]*href="(/(?:martyrs|events|archive|services|media)/[0-9a-f]{8}-[0-9a-f-]{27,})"[^>]*>(.*?)</a>',re.S|re.I)
RISK=re.compile(r"(?:[0-9٠-٩]+\s*(?:شهيد|قتيل|ضحية|مصاب|جرحى))|سلاح|صاروخ|قذيفة|دبابة|رشاش|عبوة|كمين|تفجير|هجوم|إطلاق نار|اشتباك|توقيت|ساعة|الدقيقة|مجزرة|قصف|اغتيال|اقتحام|مقتل|استهداف|استشهاد|(?:AK-?47|M16|AR-?15)",re.I)
def clean(s):return re.sub(r"\s+"," ",unescape(re.sub(r"<[^>]*>"," ",s))).strip()
def fetch(path):
    req=Request(ROOT+path,headers={"User-Agent":"Al-Quriyah City public archive index (hourly read-only)","Accept":"text/html"})
    with urlopen(req,timeout=22) as r:
        if r.status!=200 or urlparse(r.geturl()).hostname!="alqurya.com":raise RuntimeError("Unexpected response")
        raw=r.read(3_000_001)
        if len(raw)>3_000_000:raise RuntimeError("Response exceeds limit")
        return raw.decode("utf-8")
def thumbnail(card):
    match=PHOTO.search(card)
    if not match:return None
    raw=unescape(match[1])
    u=urlparse(raw)
    if u.scheme!='https' or u.hostname!=PHOTOHOST or not u.path.startswith('/storage/v1/object/sign/martyr-photos/'):return None
    if not re.search(r'\.(?:png|jpe?g|webp)$',u.path,re.I):return None
    # Keep only the thumbnail of a photo already shown on the public listing.
    # Do not publish temporary signed URLs or tokens.
    name='thumbs/'+hashlib.sha256(u.path.encode()).hexdigest()[:32]+'.jpg'
    target=Path('site')/name
    target.parent.mkdir(exist_ok=True)
    for url,host in [(PUBLISHED+name,'fardouspcq.github.io'),(raw,PHOTOHOST)]:
        try:
            req=Request(url,headers={'User-Agent':'Al-Quriyah City published portrait thumbnail','Accept':'image/*'})
            with urlopen(req,timeout=8) as r:
                if r.status!=200 or urlparse(r.geturl()).hostname!=host:continue
                data=r.read(3_000_001)
                if len(data)>3_000_000 or not r.headers.get('Content-Type','').startswith('image/'):continue
            with Image.open(io.BytesIO(data)) as original:
                if host=='fardouspcq.github.io' and original.format=='JPEG' and max(original.size)<=360:
                    target.write_bytes(data)
                    return PUBLISHED+name
                image=ImageOps.exif_transpose(original).convert('RGB')
                image.thumbnail((360,360))
                image.save(target,'JPEG',quality=78,optimize=True)
            return PUBLISHED+name
        except Exception:
            continue
    return None

def parse(html,key):
    result=[];seen=set()
    heads=list(HEAD.finditer(html))
    for a in LINK.finditer(html):
        href=a[1]
        if href in seen:continue
        h=HEAD.search(a[2])
        if h:title=clean(h[1])
        else:
            candidates=[v for v in heads if 0<a.start()-v.start()<10000]
            title=clean(candidates[-1][1]) if candidates else clean(a[2])
        if len(title)<8:title="عرض المادة الأصلية"
        if key!="martyrs" and RISK.search(title):title="مادة أرشيفية من الموقع"
        seen.add(href)
        item={"title":title[:200],"url":ROOT+href}
        # Only safe descriptive text already visible on the public listing; no extra detail requests.
        snippets=[]
        for p in re.findall(r"<p\\b[^>]*>(.*?)</p>",a[2],re.S|re.I):
            value=clean(p)
            if value and value!=title and not RISK.search(value) and len(value)<=320 and not re.search(r"\\d{3,}|@|https?://",value):
                snippets.append(value)
        if snippets:item["detail"]="\n".join(dict.fromkeys(snippets))[:480]
        if key=="martyrs":
            image=thumbnail(a[2])
            if image:item["image"]=image
        result.append(item)
    if key=="services":
        for href in sorted(set(re.findall(r'href="(/services/category/[a-z_]+)"',html))):
            slug=href.rsplit("/",1)[-1]
            if slug in LABELS:result.append({"title":LABELS[slug],"url":ROOT+href})
    if key=="media" and not result:
        result.append({"title":"معرض الصور والفيديوهات المنشور","url":ROOT+"/media"})
    return result
def main():
    data={}
    for key,path in PAGES.items():
        data[key]=parse(fetch(path),key)
        if not data[key]:raise RuntimeError("Empty result for "+key+"; keeping existing published archive")
        print(key,len(data[key]),flush=True)
        time.sleep(0.35)
    target=Path("site/archive-snapshot.json")
    target.parent.mkdir(exist_ok=True)
    obj={"source":ROOT,"updatedAt":datetime.now(timezone.utc).isoformat(),"sections":data}
    target.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
if __name__=="__main__":main()
