"""Conservative publication metadata extraction; no content or author persistence."""
import datetime as dt,json,re
from html.parser import HTMLParser
from urllib.parse import urlsplit
KST=dt.timezone(dt.timedelta(hours=9))
class Metadata(HTMLParser):
 def __init__(self):super().__init__();self.dates=[];self.canonical='';self.ld=False;self.blocks=[];self.buf=''
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='meta' and (a.get('property') or a.get('name')) in ('article:published_time','datePublished'):self.dates.append(a.get('content',''))
  if tag=='link' and a.get('rel')=='canonical':self.canonical=a.get('href','')
  if tag=='script' and a.get('type')=='application/ld+json':self.ld=True;self.buf=''
 def handle_data(self,data):
  if self.ld:self.buf+=data
 def handle_endtag(self,tag):
  if tag=='script' and self.ld:self.blocks.append(self.buf);self.ld=False

def iso_day(s):
 try:
  if re.fullmatch(r'\d{4}-\d{2}-\d{2}',s):return dt.date.fromisoformat(s).isoformat()
  d=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
  return d.astimezone(KST).date().isoformat() if d.tzinfo else ''
 except (ValueError,TypeError,AttributeError):return ''

def cafe_identity(url):
 try:
  u=urlsplit(url)
  if u.scheme!='https' or u.hostname not in ('cafe.naver.com','m.cafe.naver.com') or u.username or u.password or u.port not in (None,443):return None
 except (ValueError,TypeError):return None
 m=re.fullmatch(r'/(?:ca-fe/cafes/)?([A-Za-z0-9_-]+)/(?:articles/)?(\d+)/?',u.path)
 return m.groups() if m else None

def cafe_date(page,url):
 identity=cafe_identity(url)
 if not identity:return ''
 p=Metadata();p.feed(page)
 if cafe_identity(p.canonical)!=identity:return ''
 dates=list(p.dates)
 def visit(o):
  if isinstance(o,list):
   for x in o:visit(x)
  elif isinstance(o,dict):
   types=o.get('@type',[]);types=[types] if isinstance(types,str) else types
   if isinstance(types,list) and any(t in ('Article','DiscussionForumPosting','BlogPosting') for t in types):
    u=o.get('url') or o.get('mainEntityOfPage')
    if isinstance(u,dict):u=u.get('@id')
    if isinstance(u,str) and cafe_identity(u)==identity and 'datePublished' in o:dates.append(o['datePublished'])
   if '@graph' in o:visit(o['@graph'])
 for b in p.blocks:
  try:visit(json.loads(b))
  except (ValueError,TypeError,RecursionError):continue
 valid={iso_day(d) for d in dates}
 return next(iter(valid)) if len(valid)==1 and '' not in valid else ''


def article_identity(url):
 # Only known publisher domains are eligible for opt-in metadata verification.
 from urllib.parse import parse_qsl
 try:
  u=urlsplit(url)
  host=(u.hostname or '').removeprefix('www.')
  if u.scheme!='https' or u.username or u.password or u.port not in (None,443):return None
  if not u.path or u.path=='/':return None
  return host,u.path.rstrip('/'),tuple(sorted((k,v) for k,v in parse_qsl(u.query) if not k.startswith('utm_') and k not in ('fbclid','gclid')))
 except ValueError:return None

def article_date(page,url):
 identity=article_identity(url)
 if not identity:return ''
 p=Metadata();p.feed(page)
 if article_identity(p.canonical)!=identity:return ''
 dates=list(p.dates)
 def visit(o):
  if isinstance(o,list):
   for x in o:visit(x)
  elif isinstance(o,dict):
   types=o.get('@type',[]);types=[types] if isinstance(types,str) else types
   if isinstance(types,list) and any(t in ('NewsArticle','Article','ReportageNewsArticle') for t in types):
    u=o.get('url') or o.get('mainEntityOfPage')
    if isinstance(u,dict):u=u.get('@id')
    if isinstance(u,str) and article_identity(u)==identity and 'datePublished' in o:dates.append(o['datePublished'])
   if '@graph' in o:visit(o['@graph'])
 for block in p.blocks:
  try:visit(json.loads(block))
  except (ValueError,TypeError,RecursionError):continue
 valid={iso_day(d) for d in dates}
 return next(iter(valid)) if len(valid)==1 and '' not in valid else ''


def article_location_text(page,url):
 # Only identity-matched structured article fields. No menus, unrelated stories or raw HTML.
 identity=article_identity(url)
 if not identity:return ''
 p=Metadata();p.feed(page)
 if article_identity(p.canonical)!=identity:return ''
 texts=[]
 def visit(o):
  if isinstance(o,list):
   for x in o:visit(x)
  elif isinstance(o,dict):
   types=o.get('@type',[]);types=[types] if isinstance(types,str) else types
   u=o.get('url') or o.get('mainEntityOfPage')
   if isinstance(u,dict):u=u.get('@id')
   if isinstance(types,list) and any(t in ('NewsArticle','Article','ReportageNewsArticle') for t in types) and isinstance(u,str) and article_identity(u)==identity:
    for k in ('description','alternativeHeadline','articleBody'):
     if isinstance(o.get(k),str):texts.append(o[k][:20000])
   if '@graph' in o:visit(o['@graph'])
 for block in p.blocks:
  try:visit(json.loads(block))
  except (ValueError,TypeError,RecursionError):continue
 return '\n'.join(texts)[:20000]
