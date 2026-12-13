"""Compare an independently reviewed reference CSV with current snapshot. No reference data stored."""
import argparse,csv,json,datetime as dt
from pathlib import Path
from collect import weekly,now,norm,eligible,normalize_rows,canonical_url
from urllib.parse import urlsplit,parse_qsl
from sources import cafe_identity

def urlkey(u):
 u=canonical_url(u)
 if not u:return None
 identity=cafe_identity(u)
 if identity:return ('naver-cafe-post',*identity)
 p=urlsplit(u);return ((p.hostname or '').removeprefix('www.'),p.path.rstrip('/'),tuple(parse_qsl(p.query,keep_blank_values=True)))
def audit(refs,payload,day):
 payload=payload if isinstance(payload,dict) else {}
 raw=list(normalize_rows((payload.get('raw') if isinstance(payload.get('raw'),list) else []),day).values())
 shown=[]
 # Rebuild from active raw records so an expired representative cannot hide valid related reports.
 for r in (payload.get('items') if isinstance(payload.get('items'),list) else []):
  if not isinstance(r,dict):continue
  # Mirror UI promotion without rebuilding groups from raw (which masks publication bugs).
  related=r.get('related',[])
  alive=[x for x in [r]+(related if isinstance(related,list) else []) if eligible(x,day) and all(isinstance(x.get(k),str) for k in ('url','title','source')) and urlkey(x['url'])]
  shown.extend(x for x in alive if x.get('status')!='excluded')
 result=[];seen=set();invalid=0;outside_window=0;valid_refs=[]
 for r in refs:
  if not isinstance(r,dict) or not all(isinstance(r.get(k),str) and r[k].strip() for k in ('date','url','title','source')) or not urlkey(r['url']):
   invalid+=1;continue
  try:
   if dt.date.fromisoformat(r['date']).isoformat()!=r['date']:raise ValueError('noncanonical date')
  except ValueError:
   invalid+=1;continue
  if not weekly(r['date'],day):
   outside_window+=1;continue
  key=(urlkey(r['url']),r['date'])
  if key in seen:continue
  seen.add(key);valid_refs.append(r)
 # A relay title is only useful when the association is unique on both sides.
 # Otherwise one opaque URL could inflate recall for several distinct originals.
 def signature(x):return (x['date'],x['source'],norm(x['title']))
 def is_relay(x):return urlsplit(canonical_url(x['url'])).hostname=='news.google.com'
 def identities(rows):
  index={}
  for x in rows:
   if cafe_identity(x['url']) or not norm(x['title']):continue
   index.setdefault((signature(x),is_relay(x)),set()).add(urlkey(x['url']))
  return index
 ref_index=identities(valid_refs);observed_index=identities(raw+shown)
 for r in valid_refs:
  sig=signature(r);relay=is_relay(r)
  unique_association=(len(ref_index.get((sig,relay),set()) | observed_index.get((sig,relay),set()))==1 and len(ref_index.get((sig,not relay),set()) | observed_index.get((sig,not relay),set()))==1)
  def match(x):
   if x.get('date')!=r['date']:return False
   if urlkey(x['url'])==urlkey(r['url']):return True
   # Title fallback is only for an opaque Google relay versus an original news URL.
   # Distinct original URLs or cafe posts must never count as the same reference.
   hosts={urlsplit(x['url']).hostname,urlsplit(r['url']).hostname}
   return unique_association and x.get('kind')=='news' and 'news.google.com' in hosts and len(hosts)==2 and not cafe_identity(r['url']) and bool(norm(r['title'])) and norm(x['title'])==norm(r['title']) and x['source']==r['source']
  found=[x for x in raw if match(x)]; displayed=[x for x in shown if match(x)];visible=bool(displayed)
  def basis(rows):
   return 'url' if any(urlkey(x['url'])==urlkey(r['url']) for x in rows) else 'title_relay' if rows else None
  # Distinguish exclusion from publication loss and same-URL date mismatch.
  same_url=[x for x in raw if urlkey(x['url'])==urlkey(r['url'])]
  reason='visible' if visible else 'filtered' if found and all(x.get('status')=='excluded' for x in found) else 'publication_missing' if found else 'date_mismatch' if same_url else 'not_found'
  result.append(dict(source=r['source'],title=r['title'],retrieved=bool(found),visible=visible,retrieved_basis=basis(found),visible_basis=basis(displayed),match_basis=basis(found+displayed),result='visible' if visible else reason if found else 'not_found',reason=reason))
 by_source={}
 for row in result:
  bucket=by_source.setdefault(row['source'],{'sample_size':0,'retrieved':0,'visible':0,'date_mismatch':0,'filtered':0,'publication_missing':0,'not_found':0})
  bucket['sample_size']+=1
  bucket['retrieved']+=row['retrieved']
  bucket['visible']+=row['result']=='visible'
  if row['reason']!='visible':bucket[row['reason']]+=1
 for row in result:
  bucket=by_source[row['source']]
  for basis in ('url','title_relay'):
   for metric in ('retrieved','visible'):
    key=basis+'_'+metric
    bucket[key]=bucket.get(key,0)+int(row[metric+'_basis']==basis)
 for bucket in by_source.values():
  bucket['sample_recall']=bucket['retrieved']/bucket['sample_size']
  bucket['sample_visible_rate']=bucket['visible']/bucket['sample_size']
 n=len(result);confidence={basis+'_'+metric:sum(b[basis+'_'+metric] for b in by_source.values()) for basis in ('url','title_relay') for metric in ('retrieved','visible')};return {**confidence,'invalid_references':invalid,'outside_window':outside_window,'by_source':by_source,'sample_size':n,'retrieved':sum(x['retrieved'] for x in result),'visible':sum(x['result']=='visible' for x in result),'sample_recall':sum(x['retrieved'] for x in result)/n if n else None,'sample_visible_rate':sum(x['result']=='visible' for x in result)/n if n else None,'filtered':sum(x['result']=='filtered' for x in result),'not_found':sum(x['result']=='not_found' for x in result),'publication_missing':sum(x['reason']=='publication_missing' for x in result),'date_mismatch':sum(x['reason']=='date_mismatch' for x in result),'relevance_excluded':sum(x['reason']=='filtered' for x in result),'visible_without_raw':sum(x['visible'] and not x['retrieved'] for x in result),'details':result}
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('reference_csv');p.add_argument('--snapshot',default='site/data.json');a=p.parse_args()
 with open(a.reference_csv,encoding='utf-8-sig') as f:refs=list(csv.DictReader(f))
 print(json.dumps(audit(refs,json.loads(Path(a.snapshot).read_text()),now().date()),ensure_ascii=False,indent=2))
