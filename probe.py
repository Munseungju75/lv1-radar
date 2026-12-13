"""Bounded live source smoke checks; prints aggregate counts only, never credentials or articles."""
import json, os, time
from concurrent.futures import ThreadPoolExecutor
import collect as c

def probe(job, seconds=12):
    c._context.deadline=time.monotonic()+seconds
    start=time.monotonic();partial_cause=None
    day=c.now().date()
    try:
        rows,cap=c.fetch(job,day)
        error=None
    except c.PartialFetch as e:
        rows=c.filter_fetch_rows(e.rows,day);cap=True;error='partial';partial_cause=e.cause
    except Exception as e:
        rows=[];cap=False;error=c.error_label(e)
    finally:
        del c._context.deadline
    # A provider timestamp is not verified publication evidence for Naver or cafe.
    undated=sum(x.get('status')!='excluded' and (not x.get('date') or x.get('date_basis')=='naver_provided' or (x.get('kind')=='cafe' and x.get('date_basis')!='original_verified')) for x in rows)
    unique=c.normalize_rows(rows,day)
    return dict(excluded=sum(x.get('status')=='excluded' for x in unique.values()),returned_candidates=len(rows),kind=job[0],scope=job[1],response_ok=error is None,error=error,partial_cause=partial_cause,cap=cap,complete=error is None and not cap and not undated,undated=undated,dated=sum(c.apply_precision(x)['status']=='news' for x in unique.values()),seconds=round(time.monotonic()-start,2))

def select_jobs(jobs):
    # Exercise every newspaper topic, not just the first topic per publisher.
    selected=[j for j in jobs if j[0]=='rss' and j[1] in c.MEDIA.values()]
    selected.extend(j for j in jobs if j[0]=='direct')
    # One query per branch and provider, so cafe/news checks cover both cities.
    for kind in ('news','cafe'):
        for districts in c.DISTRICTS.values():
            match=next((j for j in jobs if j[0]==kind and j[1] in districts),None)
            if match:selected.append(match)
    return list(c.fair_jobs(selected))

def summarize(results):
    groups={}
    for r in results:
        key=(r['kind'],r['scope'])
        g=groups.setdefault(key,dict(kind=key[0],scope=key[1],attempted=0,responded=0,partial=0,failed=0,complete=0,empty=0))
        g['attempted']+=1
        g['responded']+=int(r['response_ok'])
        g['partial']+=int(r['error']=='partial')
        g['failed']+=int(not r['response_ok'] and r['error']!='partial')
        g['complete']+=int(r['complete'])
        g['empty']+=int(r['response_ok'] and r['returned_candidates']==0)
    return list(groups.values())

def error_counts(results):
    counts={}
    for row in results:
        label=row.get('error')
        if label:
            if label=='partial':label='partial: '+(row.get('partial_cause') or 'unknown')
            counts[label]=counts.get(label,0)+1
    return counts

def run_report():
    errors=[]; jobs=c.plan(errors)
    selected=select_jobs(jobs)
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(probe,selected))
    return dict(results=results,by_scope=summarize(results),error_counts=error_counts(results),configuration_errors=len(errors),naver_configured=any(j[0]=='cafe' for j in selected),naver_status={k:('attempted' if any(j[0]==k for j in selected) else 'not_configured') for k in ('news','cafe')},note='Smoke checks only; counts per query may overlap; not recall or complete coverage.')

def main():
    print(json.dumps(run_report(),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
