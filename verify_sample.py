"""Evaluate independently supplied references without saving article data."""
import csv,sys,json
from collect import classify,branches,weekly,now

def evaluate(rows,day):
 out=[]
 for r in rows:
  if not weekly(r['date'],day):continue
  status=classify(r['title'],r.get('description',''))
  out.append({'status':status,'expected':r['expected'],'branch_ok':r['branch'] in branches(r['title']+' '+r.get('description',''))})
 return {'sample_size':len(out),'retained':sum(r['status']!='excluded' for r in out),'news':sum(r['status']=='news' for r in out),'branch_correct':sum(r['branch_ok'] for r in out),'details':out}
if __name__=='__main__':
 with open(sys.argv[1],encoding='utf-8-sig') as f: print(json.dumps(evaluate(list(csv.DictReader(f)),now().date()),ensure_ascii=False,indent=2))
