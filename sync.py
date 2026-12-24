"""Read only seven public list pages; publish metadata, never site code or credentials."""
from html import unescape
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from pathlib import Path
from datetime import datetime, timezone
import json,re,time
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
        result.append({"title":title[:200],"url":ROOT+href})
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
