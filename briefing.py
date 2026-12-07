"""Local-first briefing template. Model and delivery integrations are opt-in."""
from __future__ import annotations
import argparse
from datetime import date
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import re
import sys
from urllib.parse import urlparse

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
    def handle_data(self,data):
        self.parts.append(data)

def plain(text):
    p=Text();p.feed(str(text or ""));return " ".join(" ".join(p.parts).split())

def safe_link(value):
    try:
        u=urlparse(str(value))
        return str(value) if u.scheme=="https" and u.hostname and not u.username and not u.password else ""
    except ValueError:
        return ""

def parse_feed(data):
    if len(data)>5_000_000:raise ValueError("Feed exceeds size limit")
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)",data,re.I):raise ValueError("DTD and entities not permitted")
    root=ET.fromstring(data)
    items=[]
    ns="{http://www.w3.org/2005/Atom}"
    for node in root.findall("./channel/item")+root.findall(ns+"entry"):
        title=plain(node.findtext("title") or node.findtext(ns+"title"))
        link=node.findtext("link")
        if not link:
            atom=next((n for n in node.findall(ns+"link") if n.get("rel","alternate")=="alternate"),None)
            link=atom.get("href","") if atom is not None else ""
        link=safe_link(link)
        body=plain(node.findtext("description") or node.findtext(ns+"summary") or node.findtext(ns+"content"))
        if not title:continue
        ident=hashlib.sha256((link or title).encode()).hexdigest()[:16]
        items.append({"id":ident,"title":title[:300],"link":link,"summary":body[:3000]})
    seen=set();unique=[]
    for item in items:
        if item["id"] not in seen:unique.append(item);seen.add(item["id"])
    return unique

def read_pdf(path):
    try:from pypdf import PdfReader
    except ImportError:raise RuntimeError("Install optional pypdf to process your local PDFs") from None
    path=Path(path)
    if path.stat().st_size>20_000_000:raise ValueError("PDF exceeds size limit")
    reader=PdfReader(path)
    return "\n".join((p.extract_text() or "") for p in reader.pages[:30])[:30000]

def extract_json(text):
    # Generalized from an existing briefing response parser; never echo raw responses in errors.
    decoder=json.JSONDecoder()
    for i,ch in enumerate(text):
        if ch not in "{[":continue
        try:
            value,_=decoder.raw_decode(text[i:])
            if isinstance(value,(dict,list)):return value
        except ValueError:continue
    raise ValueError("No valid JSON response")

def choose_concept(concepts,history,today,cooldown=21):
    if cooldown<0:raise ValueError("negative cooldown")
    for c in concepts:
        prev=history.get(c["id"])
        if prev is None or (today-date.fromisoformat(prev)).days>=cooldown:return c
    return None

def local_analysis(items,pdfs):
    return [{"id":i["id"],"analysis":i["summary"] or i["title"]} for i in items]

def build_brief(items,pdfs,analyzer=None):
    # External adapters are supplied explicitly by the caller; nothing calls a model by default.
    raw=(analyzer or local_analysis)(items,pdfs)
    rows=extract_json(raw) if isinstance(raw,str) else raw
    if not isinstance(rows,list):raise ValueError("Expected analysis array")
    index={i["id"]:i for i in items}
    output=[];seen=set()
    for r in rows:
        if not isinstance(r,dict) or r.get("id") not in index or not isinstance(r.get("analysis"),str):raise ValueError("Invalid analysis item or unknown evidence ID")
        if r["id"] in seen:raise ValueError("Duplicate evidence ID")
        seen.add(r["id"]);output.append({**index[r["id"]],"analysis":r["analysis"][:3000]})
    return output

def render(items,concept=None):
    from jinja2 import Environment,FileSystemLoader,select_autoescape
    env=Environment(loader=FileSystemLoader(Path(__file__).parent/"templates"),autoescape=select_autoescape(["html","xml"]))
    return env.get_template("brief.html").render(items=items,concept=concept)

def deliver(path,adapter=None,*,execute=False):
    if not execute:return {"status":"local_only","remote_called":False}
    if adapter is None:raise ValueError("Explicit delivery adapter required")
    adapter(Path(path))
    return {"status":"delivered_by_adapter","remote_called":True}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rss",action="append",default=[])
    p.add_argument("--pdf",action="append",default=[])
    p.add_argument("--concepts")
    p.add_argument("--history")
    p.add_argument("--date",required=True)
    p.add_argument("--output",required=True)
    args=p.parse_args(argv)
    try:
        today=date.fromisoformat(args.date)
        items=[];seen=set()
        for f in args.rss:
            for item in parse_feed(Path(f).read_bytes()):
                if item["id"] not in seen:items.append(item);seen.add(item["id"])
        pdfs=[read_pdf(f) for f in args.pdf]
        concepts=json.loads(Path(args.concepts).read_text(encoding="utf-8")) if args.concepts else []
        history=json.loads(Path(args.history).read_text(encoding="utf-8")) if args.history else {}
        concept=choose_concept(concepts,history,today)
        # Dry-run local analyzer deliberately does not interpret PDF text.
        out=Path(args.output)
        with out.open("x",encoding="utf-8") as f:f.write(render(build_brief(items,pdfs),concept))
        print(json.dumps({"items":len(items),"pdfs_read":len(pdfs),"analysis":"local_excerpt_only","delivery":"disabled","concept_id":concept["id"] if concept else None}))
        return 0
    except (ValueError,OSError,RuntimeError,ET.ParseError,ImportError,TypeError,KeyError) as exc:
        print("Briefing failed: "+type(exc).__name__,file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
