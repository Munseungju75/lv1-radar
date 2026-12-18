import os,json,re,html,hashlib,time,sys,datetime as dt,xml.etree.ElementTree as ET
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import Request,urlopen,build_opener,HTTPRedirectHandler
from functools import lru_cache, wraps
from threading import Lock, local, Event
from collections import deque
_context=local()
CAFE_LIMIT=200
_cafe_count=0
_cafe_lock=Lock()
from sources import cafe_identity,cafe_date,article_identity,article_date,article_location_text
from urllib.parse import urlencode,urlsplit,urlunsplit,parse_qsl
from email.utils import parsedate_to_datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
KST=dt.timezone(dt.timedelta(hours=9)); ROOT=Path(__file__).parent; OUT=ROOT/'site'/'data.json'
DISTRICTS={'부산남부':['부산 중구','부산 서구','부산 사하구','부산 강서구'],'부산중부':['부산 영도구','부산 동구','부산 북구','부산 사상구','부산진구','부산 남구'],'부산동부':['부산 동래구','부산 금정구','부산 연제구','부산 해운대구','부산 수영구'],'기장':['기장군'],'울산':['울산 중구','울산 남구','울산 동구','울산 북구','울주군']}
ALIASES={'부산남부':['명지','대저','녹산','에코델타','가덕도','가덕신공항','다대포','사하구','강서구','신호동','미음','지사동','장림','신평','하단','괴정','송도','아미동'],'부산중부':['북항','범천','초량','덕천','영도구','사상구','부산진구','문현','우암','감만','만덕','화명','전포','부전'],'부산동부':['센텀','해운대','동래구','금정구','연제구','수영구','반여','반송','재송','좌동','우동','망미','연산','구서','장전'],'기장':['부산 기장','기장군','정관읍','일광읍','장안읍','정관','일광','오시리아','동부산관광단지'],'울산':['울산','울주','온산','언양','호계','북울산','강동관광단지','미포산단','다운지구','태화강','삼산동','미포','매곡','천상','범서','웅촌','서생','온양','삼남','삼동','두동','두서','상북']}
MEDIA={'busan.com':'부산일보','kookje.co.kr':'국제신문','ksilbo.co.kr':'경상일보','iusm.co.kr':'울산매일','ulsanpress.net':'울산신문','ujeil.com':'울산제일일보'}
FEED_SOURCES=MEDIA
# Multi-word Google RSS terms are quoted to reduce generic word matches.
TOPIC_GROUPS=[['재개발','재건축','도시개발사업','택지개발','정비구역','가로주택정비','도시재생 사업'],['산업단지 조성','산단 확장','공장 신축','물류단지 조성','공장 증설','데이터센터 건립'],['도로 신설','도로 확장','철도 건설','항만 매립','신공항 건설','하천 정비사업'],['토지보상','용지매입','부지 확보','도로 실시설계','공장 착공','지적측량'],['공공청사 건립','공동주택 건설','학교 신축','병원 건립','변전소 건설','저류지 조성'],['부지 조성','도시개발 계획','산업단지 후보지','도로 건설 계획','관광단지 조성','택지 조성']]
TOPICS=[' OR '.join('"'+t+'"' if ' ' in t else t for t in group) for group in TOPIC_GROUPS]
def now(): return dt.datetime.now(KST)
def clean(s): return html.unescape(re.sub('<[^>]+>',' ',s or '')).strip()
def date(s):
 try:
  d=parsedate_to_datetime(s)
  return d.astimezone(KST).date().isoformat() if d.tzinfo else ''
 except Exception: return ''
def feed_date(value):
 # RSS RFC 822 or ISO publication date; never use updated or generic dc:date.
 from sources import iso_day
 return date(value) or iso_day(value)

def feed_entries(content):
 if re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b',content.encode() if isinstance(content,str) else content.replace(b'\x00',b''),re.I):raise ValueError('DTD and entities are not allowed')
 root=ET.fromstring(content)
 channel=root.find('channel')
 if root.tag=='rss' and channel is not None:
  if not len(channel):raise ValueError('empty RSS channel without metadata')
  return [(e.findtext('title',''),e.findtext('link',''),e.findtext('pubDate',''),e.findtext('source','언론보도'),e.findtext('description','')) for e in channel.findall('item')]
 ns='{http://www.w3.org/2005/Atom}'
 if root.tag==ns+'feed':
  if not len(root):raise ValueError('empty Atom feed')
  return [(e.findtext(ns+'title',''),next((l.get('href','') for l in e.findall(ns+'link') if l.get('rel','alternate')=='alternate' and l.get('href')), ''),e.findtext(ns+'published',''), '언론보도',e.findtext(ns+'summary','')) for e in root.findall(ns+'entry')]
 raise ValueError('RSS channel missing or unsupported feed')

def weekly(s,day):
 try: return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",s)) and 0 <= (day-dt.date.fromisoformat(s)).days < 7
 except Exception: return False
def branches(t):
 # Do not treat ordinary words (우동, 연산, 명지, 일광 etc.) as locations without context.
 t=re.sub(r'(부산|울산)광역시',r'\1',t)
 t=re.sub(r'울산\s*(중구|남구|동구|북구)','울산',t)
 ambiguous={'명지','미음','하단','송도','문현','우암','감만','부전','반여','반송','재송','좌동','우동','망미','연산','구서','장전','정관','일광','천상','삼남','삼동','두동','두서','상북','미포','매곡','호계'}
 compact=re.sub(r'\s','',t)
 found=[]
 if re.search(r'부산(?:시)?\s*영도(?:구)?|영도\s*(?:중리산|옛\s*예비군훈련장)|중리산\s*(?:체류형\s*)?관광단지|중리산\s*옛\s*예비군훈련장',t):found.append('부산중부')
 for b,ds in DISTRICTS.items():
  for k in ds+ALIASES[b]:
   if re.sub(r'\s','',k) not in compact:continue
   if k in ambiguous and not re.search(re.escape(k)+r'(?:동|읍|면|리|지구|역세권|산단|신도시)',t):continue
   if b!='울산' and '울산' in t and '부산' not in t and k in ('강서구','송도','좌동','우동','연산','정관','일광'):continue
   if b not in found:found.append(b)
   break
 return found
NOISE=r'돌진|인도\s*침범|교통사고|추돌|택시.*충격|여객.*이용|노선\s*이용|항공권|음주운전|검거|구속|맛집|주가|채용|인사발령|집값|매매가'
# Completion/operations are intentionally conservative hard exclusions, even when
# the headline also contains a project word. Future milestones in mixed-stage
# headlines go to exclusion too; they must not contaminate the sales list.
COMPLETED=r'준공|완공|정비사업.{0,12}완료|사업\s*완료|조성\s*완료|공사\s*(?:완료|마무리|종료)|개소|개관|개장|개업|개원|개교|오픈|(?<!천)가동|생산\s*개시|양산\s*(?:시작|개시)|개통|개항|운행\s*개시|입주\s*(?:시작|완료|개시)|운영\s*(?:개시|본격|실적|시작)|운영에\s*들어|분소\s*개설|사무소\s*개설|센터\s*개설|문\s*열(?:어|었|다|고)|문을\s*열'
DISTRACTION=r'미래화\s*사업|겨울\s*경관|주민\s*(?:의견|의견을)\s*(?:청취|수렴|최대한\s*수렴)|경관\s*조성|안전망\s*강화|문화\s*조성|안전관리\s*실태|현장\s*점검|멘탈케어|워크숍|백미\s*기탁|성금\s*기탁|정책\s*개선|정책\s*일원화|전략국\s*신설|사업단\s*신설|전면\s*새\s*단장|새\s*단장|미래학교\s*설계|교원\s*확보|참여폭\s*확대|신속\s*착공\s*촉구|주요\s*성과|생태계\s*조성|마라톤|도로\s*정체|콘텐츠\s*개발|성과\s*발표|합동\s*훈련|산불\s*진화|침수|침몰|살해|살인|폭발|농가\s*지원|AX\s*성과|교통\s*통제|시설\s*운영|유지\s*보수|생산기술|기술\s*개발|소프트웨어\s*개발|프로그램\s*개발|입주기업\s*지원|운영\s*지원|운영비\s*지원|인력\s*양성|교육\s*과정|축제|체육대회|문화행사|정비례|주민\s*갈등|조합원\s*갈등'
# A facility noun needs a physical action; generic words such as development,
# project, plan, expansion of a service or designation alone are insufficient.
PROJECT=r'돔구장|재개발|재건축|도시개발|택지|토지개발|산업단지|산단|물류단지|관광단지|정비구역|가로주택정비|도시재생|복합개발|공동주택|공공주택|주택단지|토지보상|토지매입|용지|부지|지적측량|지목변경|토지거래허가구역|도시계획시설|도로구역|공익사업|신공항|신항|역세권\s*개발|지구단위계획'
FACILITY=r'아레나|공장|데이터센터|청사|학교|병원|도로|철도|항만|공항|교량|터널|하천|공원|변전소|체험관|센터|건축물|저류지|체육관|공공시설|주차장|배수시설|방재시설|댐'
PHYSICAL_ACTION=r'조성|신축|증축|증설|건립|건설|착공|설계|보상|편입|수용|매입|확보|신설|도로\s*개설|확장|짓는다|짓기로|짓고|들어선다|들어설|인허가|건축\s*허가|매립|간척|공사\s*발주'
PLANNING=r'개발계획|기본계획|실시계획|정비계획|타당성|공모|투자협약|인가|추진|구상|후보지|선정|제안|사업계획|심의|승인|발주|유치|결정\s*고시|계획\s*고시|열람공고'
EXPLICIT_MEASURE=r'토지\s*보상|용지\s*매입|토지\s*매입|토지\s*편입|지적\s*측량|지목\s*변경'
# Standalone restrictions are not a confirmed development step.
RESTRICTION=r'토지거래허가구역\s*(?:재지정|연장|해제|지정)'
EXTRA_NOISE=r"착공\s*촉구|경진대회|전기요금|수학여행|취득세|세수효과|세원\s*발굴|우수기관|장려상|제품화|산업생태계\s*연계|투자\s*종목|\[서치\s*e종목\]"
DISTRACTION += "|" + EXTRA_NOISE
ADVOCACY=r"촉구|추진\s*요구|반영\s*요구|유치\s*주장|개발계획에\s*담아야|계획에\s*담아야|시민단체.{0,60}(?:요구|주장|건의|제안|해야|담아야|성명)|정치권\s*건의"
# Safety/quality support and agreements are not new cadastral-survey opportunities.
# Do not mistake a project name, a future construction reference, or an agency
# name (e.g. 국토안전관리원) for an actual physical project milestone.
SAFETY_QUALITY_EVENT=r"안전\s*[·ㆍ・/·,ㆍ및과와\s-]*품질|품질\s*[·ㆍ・/·,및과와\s-]*안전|안전\s*(?:관리|확보|강화|점검|지원|진단|검사|대책|교육|컨설팅|협력|기술|전문기관|체계)|품질\s*(?:관리|확보|강화|점검|지원|검사|향상|보증|평가|컨설팅|전문기관|체계)|안전한\s*(?:공항|철도|도로|항만|건설|시공|공사|현장)|국토\s*안전\s*관리원"
AGREEMENT_EVENT=r"협약|MOU|mou|양해각서|업무\s*협력|협력체계|상호\s*협력|맞손"
# A separate, concrete land/project milestone can still be relevant. Mere
# intentions or references to construction in an agreement are not enough.
INDEPENDENT_LAND_STEP=r"(?:토지|용지|부지)\s*(?:보상|매입|수용|편입)\s*(?:착수|개시|확정|공고|계약\s*체결)|(?:부지|용지|택지|산업단지|산단)\s*조성\s*(?:공사\s*)?(?:발주|착공|수의계약\s*체결|계약\s*체결)|(?:실시계획|사업계획|건축)\s*(?:인가|승인|허가)\s*(?:확정|고시|취득)|(?:지적|경계|분할|현황)\s*측량\s*(?:발주|착수|계약\s*체결|입찰)"
NON_DEVELOPMENT_HEADLINE=r'비상임\s*이사|상임\s*이사.{0,12}(?:모집|공모|임명|선임)|임원\s*(?:모집|공모|채용|선임)|(?:감리|감리업체|감리자|감리용역).{0,25}(?:업체\s*)?(?:선정|입찰|공고|모집|계약)|(?:정비업체|정비사업전문관리업체).{0,20}(?:선정|논란)|(?:직원|임직원).{0,20}(?:포상|채용)|업체.{0,12}선정\s*(?:정황|논란)|(?:시민|주민).{0,25}서명|서명\s*운동|공사비.{0,20}(?:절감|절약)|설계\s*용역.{0,35}(?:계약금액|계약\s*금액).{0,15}(?:정정|변경)|인력난|공동\s*통근버스|(?:사업자\s*부담|주택\s*건설비율).{0,30}완화|\[(?:사설|칼럼|기고|오피니언)\]|(?:의원|시의원).{0,80}(?:개방하자|제안했다|완화\s*추진)'
SAFETY_QUALITY_EVENT += r'|안전(?!\s*(?:체험관|센터\s*(?:신축|건립)|교육관|시설\s*(?:신축|건립)))|품질|위험\s*요인\s*점검|위험성\s*점검'
AGREEMENT_EVENT += r'|협력\s*과제|협력\s*체계|거버넌스\s*(?:재편|개편)|과제.{0,10}(?:재편|축소)'
def non_sales_event(t):
 if re.search(NON_DEVELOPMENT_HEADLINE,t):return True
 pattern=SAFETY_QUALITY_EVENT+'|'+AGREEMENT_EVENT
 if not re.search(pattern,t,flags=re.I):return False
 # Only allow an independently stated concrete milestone, not the safety or
 # cooperation clause itself. Commas are not sufficient to establish a new event.
 clauses=re.split(r'…+|\.{2,}|[;；。]|[!?]|[\n]',t)
 return not any(not re.search(pattern,part,flags=re.I) and re.search(INDEPENDENT_LAND_STEP,part) for part in clauses)

def headline_gate(t):
 # Reject stale target years, not the publication year.
 if any(int(y)<now().year for y in re.findall(r"(20\d{2})년\s*(?:말|상반기|하반기)?\s*까지",t)):return "excluded"
 if non_sales_event(t) or re.search(COMPLETED,t) or re.search(NOISE+'|'+DISTRACTION+'|'+ADVOCACY,t):return 'excluded'
 if re.search(RESTRICTION,t) and not re.search(r'신규\s*조성|개발계획|실시계획|토지보상|착공|사업\s*추진',t):return 'review'
 if re.search(EXPLICIT_MEASURE,t):return 'news'
 if re.search(PROJECT,t) and re.search(PHYSICAL_ACTION+'|'+PLANNING,t):return 'news'
 if re.search(FACILITY,t) and re.search(PHYSICAL_ACTION,t):
  if re.search(r'확보|설계|신설',t) and not re.search(r'부지|용지|토지|신축|증축|증설|건립|건설|착공|실시설계|기본설계|도로\s*신설|철도\s*신설|조성|확장|매립|짓고|짓는다|짓기로',t):return 'review'
  return 'news'
 return 'review' if re.search(PROJECT,t) else 'excluded'
def classify(t,desc=''):
 status=headline_gate(t)
 if non_sales_event(t) or re.search(COMPLETED+'|'+NOISE+'|'+DISTRACTION+'|'+ADVOCACY,t):return 'excluded'
 if status=='news':return status
 if status=='review' or (desc and headline_gate(desc)!='excluded'):return 'review'
 return 'excluded'
def norm(t):return re.sub(r'[^가-힣a-z0-9]','',re.sub(r'\[[^]]*\]','',t.lower()))
def notice_numbers(title):
 # Inspect the unmodified title: bracketed notice identifiers must not disappear in norm().
 return frozenset((year,int(number)) for year,number in re.findall(
  r'(?:고시|공고)(?:\s*번호)?\s*[:：]?\s*제?\s*(20\d{2})\s*[-–—－]\s*(\d+)\s*호?',title))

def legacy_similar(a,b):
 na,nb=notice_numbers(a['title']),notice_numbers(b['title'])
 if na or nb:
  # Official numbers are not globally unique; preserve separate issuer/source records.
  if na!=nb or a['source']!=b['source']:return False

 x,y=norm(a['title']),norm(b['title'])
 if not x or not y:return False
 if not a['date'] or not b['date']:return False
 if abs((dt.date.fromisoformat(a['date'])-dt.date.fromisoformat(b['date'])).days)>3:return False
 if a['branches'] and b['branches'] and not set(a['branches'])&set(b['branches']):return False
 p=r'착공|준공|보상|인가|공모|협약|설계|지정|계약|개통|매입|수용|편입|심의|승인|취소|철회|중단|재개|연기|변경|확정|예산|타당성|주민설명회|후보지|구상|검토|선정|제안|유치|재지정|개항|고시|공고|열람'
 if set(re.findall(p,x))!=set(re.findall(p,y)):return False
 nx,ny=re.findall(r'\d+',x),re.findall(r'\d+',y)
 if nx!=ny:return False
 if x==y:return bool(set(a['branches'])&set(b['branches']))
 if a['source']==b['source']:return False
 if not a['branches'] or not b['branches']:return False
 g,h=set(zip(x,x[1:])),set(zip(y,y[1:]));return min(len(g),len(h))>=8 and 2*len(g&h)/(len(g)+len(h))>=.72

# Named project identity and concrete milestone; do not combine unrelated projects
# merely because they share three generic words such as 지역/사업/추진.
def project_identity(t):
 compact=norm(t)
 if '북항' in compact and '아레나' in compact:return '부산북항돔아레나'
 if '울산' in compact and '데이터센터' in compact:return '울산AI데이터센터'
 return ''

def milestone(t):
 patterns=[('후보선정',r'후보지\s*선정'),('후보검토',r'후보지\s*검토'),('보상',r'토지\s*보상|용지\s*매입|토지\s*매입|편입토지'),('착공',r'착공'),('계약',r'수의계약|공사\s*수주|공사\s*계약|시공사\s*선정'),('인허가',r'인허가|건축\s*허가|실시계획\s*인가|입주규제'),('설계',r'실시설계|기본설계'),('예산',r'국비|예산\s*확보'),('중단변경',r'취소|철회|중단|연기|변경'),('계획확정',r'계획\s*확정|계획\s*승인')]
 return frozenset(k for k,p in patterns if re.search(p,t)) or frozenset({'계획논의'})

def quality_similar(a,b):
 x,y=a['title'],b['title']; ix,iy=project_identity(x),project_identity(y)
 if ix==iy=='울산AI데이터센터':
  sites=r'미포산단|미포국가산단|온산산단|온산국가산단|다운지구|울주군|울산\s*북구|울산\s*중구'
  site=lambda t:{re.sub(r'국가|\s','',v) for v in re.findall(sites,t)}
  sx,sy=site(x),site(y)
  if sx and sy and sx.isdisjoint(sy):return False
 if legacy_similar(a,b):return True
 if notice_numbers(a['title']) or notice_numbers(b['title']):return False
 if not a['date'] or not b['date'] or abs((dt.date.fromisoformat(a['date'])-dt.date.fromisoformat(b['date'])).days)>3:return False
 if not set(a['branches'])&set(b['branches']):return False
 if milestone(a['title'])!=milestone(b['title']):return False
 x,y=a['title'],b['title']; ix,iy=project_identity(x),project_identity(y)
 # Amounts and regional totals often differ across reports of the same named project.
 if re.findall(r'\d+\s*(?:단계|차|구역|지구)',x)!=re.findall(r'\d+\s*(?:단계|차|구역|지구)',y):return False
 if ix and ix==iy:return True
 if a['source']==b['source']:return False
 stage_terms=r'착공|보상|인가|공모|협약|설계|지정|계약|매입|수용|편입|심의|승인|취소|철회|중단|재개|연기|변경|확정|타당성|후보지|구상|선정'
 if set(re.findall(stage_terms,x))!=set(re.findall(stage_terms,y)):return False
 stop={'부산','울산','사업','추진','건립','조성','개발','건설','본격','계획','확보','공사','신규','관련','논의','검토','산업단지','일반산업단지','공동주택'}
 def words(t):return {w for w in re.findall(r'[가-힣A-Za-z0-9]+',t) if len(w)>=2 and w not in stop and not w.isdigit()}
 wx,wy=words(x),words(y)
 return len(wx&wy)>=3 and len(wx&wy)/max(1,min(len(wx),len(wy)))>=.6

def previous_similar(a,b):
 x,y=a['title'],b['title']
 if notice_numbers(x) or notice_numbers(y):return quality_similar(a,b)
 if not a['date'] or not b['date'] or not set(a['branches'])&set(b['branches']):return False
 if abs((dt.date.fromisoformat(a['date'])-dt.date.fromisoformat(b['date'])).days)>6:return False
 # Explicit different subprojects and sites remain separate.
 if re.findall(r'\d+\s*(?:단계|차|구역|지구)',x)!=re.findall(r'\d+\s*(?:단계|차|구역|지구)',y):return False
 def identity(t):
  v=norm(t)
  if '월봉사' in v and '전통문화체험관' in v:return '월봉사체험관'
  if '북항' in v and ('아레나' in v or '돔구장' in v):return '북항돔'
  if '국민체육센터' in v and '부산중구' in v:return '부산중구체육센터'
  return project_identity(t)
 def stage(t):
  # A future target is a plan, not a completed groundbreaking.
  t=re.sub(r'착공\s*(?:목표|예정|계획|추진)', '계획',t)
  t=re.sub(r'(?:내년|올해|20\d{2}년)\s*착공','계획',t)
  return milestone(t.replace('국시비','국비'))
 ix,iy=identity(x),identity(y)
 if ix and ix==iy and ix!='울산AI데이터센터':
  if ix=='부산중구체육센터' and stage(x)==stage(y):return True
  if stage(x)==stage(y):return True
 if quality_similar(a,b):return True
 if stage(x)!=stage(y):return False
 if ix and iy and ix!=iy:return False
 if ix==iy=='울산AI데이터센터':
  sites=r'미포(?:국가)?산단|온산(?:국가)?산단|다운지구|울주군|울산\s*북구|울산\s*중구'
  sx,sy=({re.sub(r'국가|\s','',v) for v in re.findall(sites,t)} for t in (x,y))
  if sx and sy and sx.isdisjoint(sy):return False
  return True
 stop={'부산','울산','부산시','울산시','사업','추진','건립','조성','개발','건설','본격','계획','확보','공사','신규','관련','논의','검토','착공','예정','산업단지','일반산업단지','공동주택','공장','도로','센터','내년','올해'}
 def words(t):return {re.sub(r'(?:에서|에는|으로|까지|에|의|을|를|은|는)$','',w) for w in re.findall(r'[가-힣A-Za-z0-9]+',t) if len(w)>=2 and w not in stop and not w.isdigit()}-stop
 return len(words(x)&words(y))>=3

# Normalize funding expressions before classifying actual project milestones.
@lru_cache(maxsize=8192)
def comparison_stage(t):
 t=re.sub(r'국\s*[·ㆍ·/・]?\s*시비|국\s*[·ㆍ/・]?\s*도비','국비',t)
 t=re.sub(r'착공\s*(?:목표|예정|계획|추진)','계획',t)
 t=re.sub(r'(?:내년|올해|20\d{2}년)\s*착공','계획',t)
 if re.search(r'(?:국비|시비|예산|사업비|\d+\s*억(?:\s*원)?)',t) and re.search(r'확보|공모\s*선정|지원\s*확정',t):
  return frozenset((milestone(t)-{'계획논의'})|{'예산'})
 return frozenset(milestone(t))

@lru_cache(maxsize=8192)
def comparison_words(t):
 t=re.sub(r'국\s*[·ㆍ/・]?\s*시비|국\s*[·ㆍ/・]?\s*도비','국비',t)
 t=re.sub(r'(\d+)\s*억\s*원',r'\1억',t)
 stop={'부산','울산','부산시','울산시','사업','추진','건립','조성','개발','건설','본격','본격화','계획','확보','공사','신규','관련','논의','검토','착공','예정','산업단지','일반산업단지','공동주택','공장','도로','센터','내년','올해','국비','시비','예산','사업비','공모','선정'}
 words={re.sub(r'(?:에서|에는|으로|까지|에|의|을|를|은|는)$','',w) for w in re.findall(r'[가-힣A-Za-z0-9]+',t)}
 return frozenset(w for w in words-stop if len(w)>=2 and not re.fullmatch(r'[0-9]+(?:억|만|천|년|원)?',w))

@lru_cache(maxsize=8192)
def explicit_districts(title):
 # District names are stronger evidence than branch membership. In particular,
 # the Ulsan branch covers five distinct jurisdictions and must not merge them.
 t=re.sub(r'(부산|울산)광역시',r'\1',title)
 found=set()
 for city,district in re.findall(r'(부산|울산)\s*(중구|서구|동구|남구|북구|강서구|사하구|영도구|사상구|부산진구|동래구|금정구|연제구|해운대구|수영구|기장군|울주군)',t):
  key=city+' '+district
  if any(key in ds for ds in DISTRICTS.values()) or (city=='부산' and district=='기장군') or (city=='울산' and district=='울주군'):found.add(key)
 for district in ('강서구','사하구','영도구','사상구','부산진구','동래구','금정구','연제구','해운대구','수영구','기장군','울주군'):
  if district in t:found.add(('울산 ' if district=='울주군' else '부산 ')+district)
 return frozenset(found)

def district_conflict(a,b):
 x,y=explicit_districts(a['title']),explicit_districts(b['title'])
 return bool(x and y and x.isdisjoint(y))

@lru_cache(maxsize=8192)
def named_development(t):
 # Explicit project names and common headline abbreviations; not a generic city.
 v=norm(t)
 if re.search(r'가덕(?:도)?신공항',v) and not re.search(r'도심공항터미널|연계철도|접근철도|접근도로|배후(?:도시|단지)|제2활주로',v):return '부산:가덕도신공항'
 if '대저' in v and re.search(r'공공택지|공공주택|주택지구|택지지구|자족신도시',v):return '부산:대저공공주택지구'
 if ('중리산' in v or ('영도' in v and '예비군훈련장' in v)) and re.search(r'관광단지|체류형|국유지개발',v):return '부산:영도중리산관광단지'
 if '울산' in v and re.search(r'친환경(?:미래)?(?:자동차|차)|미래차|전기차부품(?:협력사)?',v) and re.search(r'산업단지|산단',v):return '울산:친환경자동차일반산단'
 return ''

@lru_cache(maxsize=8192)
def city_keys(t):
 if named_development(t):return frozenset({named_development(t).split(':')[0]})
 return frozenset(re.findall(r'부산|울산',t)) | frozenset(v.split()[0] for v in explicit_districts(t))

@lru_cache(maxsize=8192)
def parcel_keys(t):
 # Use complete addresses only, not broad city/district names or titles.
 t=unicodedata.normalize('NFKC',t)
 city=r'(?:부산|울산)(?:광역시)?'
 district=r'(?:부산진구|해운대구|기장군|울주군|영도구|동래구|사하구|금정구|강서구|연제구|수영구|사상구|중구|서구|동구|남구|북구)'
 address=rf'{city}\s*{district}\s+[가-힣0-9·]+(?:로|길|동|리|가)\s*(?:산\s*)?\d+(?:-\d+)?(?:\s*번지)?(?![\d,-]|\s*(?:억|만|천|원|년|개월|명|건|m2|ha|헥타르|제곱미터|평|%))'
 return frozenset(norm(re.sub(r'광역시|번지','',m.group())) for m in re.finditer(address,t))

@lru_cache(maxsize=8192)
def land_areas(t):
 # Normalize 51만㎡ / 510,000 m² / 51ha / 51헥타르, not budget or household counts.
 t=unicodedata.normalize('NFKC',t).lower()
 areas=set()
 for m in re.finditer(r'(\d[\d,]*(?:\.\d+)?)\s*(만|천)?\s*(m2|제곱미터|ha|헥타르|평)(?![a-z0-9])',t):
  if re.search(r'연면적|건축면적|전용면적|공급면적',t[max(0,m.start()-12):m.start()]):continue
  try:
   n=Decimal(m[1].replace(',',''))*{None:1,'만':10000,'천':1000}[m[2]]*{'m2':1,'제곱미터':1,'ha':10000,'헥타르':10000,'평':Decimal('3.305785')}[m[3]]
   if n>0:areas.add(n.quantize(Decimal(1)))
  except (InvalidOperation,KeyError):continue
 return frozenset(areas)

@lru_cache(maxsize=8192)
def development_type(t):
 patterns={'산단':r'산업단지|산단','주택지구':r'공공주택|주택지구|택지|도시개발','관광단지':r'관광단지','공장':r'공장','공항':r'신공항','재건축':r'재건축','재개발':r'재개발','물류':r'물류단지','도로':r'도로|터널','철도':r'철도','데이터센터':r'데이터센터','학교':r'학교','청사':r'청사','체육':r'체육센터|체육관','병원':r'병원'}
 return frozenset(k for k,v in patterns.items() if re.search(v,t))

@lru_cache(maxsize=8192)
def locality_keys(t):
 # A district or a proper neighborhood is needed for area matching; city alone is not enough.
 t=re.sub(r'부산광역시|울산광역시','부산' if '부산' in t else '울산',t)
 result=set(explicit_districts(t))
 cities=city_keys(t)
 if len(cities)==1:
  city=next(iter(cities))
  for name in re.findall(r'(?<![가-힣])([가-힣]{2,8}(?:동|읍|면|리))(?=\s|[에의,·]|$)',t):
   if name not in ('공동','운동','활동','일동','일면','전면','관련','정리','관리','협리'):
    result.add(city+' '+name)
  for name in ('대저','명지','중리산','가덕도','북항','미포','온산','정관','일광','오시리아'):
   if name in t:result.add(city+' '+name)
 return frozenset(result)

def specific_locations(row):
 t=row['title']
 return parcel_keys(t)|frozenset(norm(v) for v in clean_locations(row.get('locations',[])))

@lru_cache(maxsize=8192)
def detailed_localities(t):
 # Explicit neighborhood names, not inferred from a branch or city.
 district=r'(?:부산진구|해운대구|기장군|울주군|영도구|동래구|사하구|금정구|강서구|연제구|수영구|사상구|중구|서구|동구|남구|북구)'
 out=set(re.findall(district+r'\s+([가-힣]{2,8}(?:읍|면|동|리))(?=\s|[에의,·]|$)',t))
 if out:return frozenset(out)
 # Explicit bare place names in a local headline also distinguish different sites.
 if len(city_keys(t))==1:
  for name in ('대저','명지','중리산','가덕도','북항','미포','온산','정관','일광','오시리아'):
   if re.search(r'(?<![가-힣])'+name+r'(?=\s|[에의,·]|$)',t):out.add(name)
 for names in ALIASES.values():
  for name in names:
   m=re.search(r'(?<![가-힣])'+re.escape(name)+r'(?:읍|면|동|리)(?=\s|[에의,·]|$)',t)
   if m:out.add(m.group())
 return frozenset(out)

def project_conflict(a,b):
 x,y=a['title'],b['title']
 if district_conflict(a,b):return True
 cx,cy=city_keys(x),city_keys(y)
 if cx and cy and cx.isdisjoint(cy):return True
 if a['branches'] and b['branches'] and not set(a['branches'])&set(b['branches']):return True
 if re.findall(r'(\d+)\s*(단계|차|구역|지구)',x)!=re.findall(r'(\d+)\s*(단계|차|구역|지구)',y):return True
 kx,ky=named_development(x),named_development(y)
 if kx and ky and kx!=ky:return True
 px,py=parcel_keys(x),parcel_keys(y)
 if px and py and px.isdisjoint(py):return True
 dx,dy=detailed_localities(x),detailed_localities(y)
 if dx and dy and dx.isdisjoint(dy):return True
 # Do not allow a named data center at another explicitly identified site to bridge groups.
 if project_identity(x)==project_identity(y)=='울산AI데이터센터':
  sites=r'미포(?:국가)?산단|온산(?:국가)?산단|다운지구|울주군|울산\s*북구|울산\s*중구'
  sx,sy=({re.sub(r'국가|\s','',v) for v in re.findall(sites,t)} for t in (x,y))
  if sx and sy and sx.isdisjoint(sy):return True
 tx,ty=development_type(x),development_type(y)
 if tx and ty and tx.isdisjoint(ty) and not (kx and kx==ky):return True
 return False

def strong_same_project(a,b):
 x,y=a['title'],b['title']
 cx,cy=city_keys(x),city_keys(y)
 # Exact local headline works even for unassigned/common branch articles.
 if norm(x)==norm(y) and cx&cy:return True
 kx,ky=named_development(x),named_development(y)
 if kx and kx==ky:return True
 lx,ly=specific_locations(a),specific_locations(b)
 tx,ty=development_type(x),development_type(y)
 if lx and lx==ly and (tx&ty or parcel_keys(x)&parcel_keys(y)):return True
 ax,ay=land_areas(x),land_areas(y)
 if ax and ay and ax&ay and locality_keys(x)&locality_keys(y) and tx&ty:return True
 return False

def similar(a,b):
 x,y=a['title'],b['title']
 if project_conflict(a,b):return False
 if notice_numbers(x) or notice_numbers(y):return legacy_similar(a,b)
 if not a['date'] or not b['date'] or abs((dt.date.fromisoformat(a['date'])-dt.date.fromisoformat(b['date'])).days)>6:return False
 if strong_same_project(a,b):return True
 if previous_similar(a,b):return True
 if not (set(a['branches'])&set(b['branches']) or city_keys(x)&city_keys(y)):return False
 if any(project_identity(t) for t in (x,y)):return False
 if comparison_stage(x)==comparison_stage(y) and all('부산중구' in norm(t) and '국민체육센터' in norm(t) for t in (x,y)):return True
 words=comparison_words(x)&comparison_words(y)
 if len(words)<3:return False
 # A genuinely new change/cancellation or explicitly different milestone remains visible absent a strong project ID.
 if comparison_stage(x)!=comparison_stage(y) and (comparison_stage(x)|comparison_stage(y))&{'중단변경','후보선정','후보검토'}:return False
 return True

def publisher_priority(x):
 # Domain corroboration outranks source labels; Google relay labels are not original verification.
 host=urlsplit(x['url']).hostname or ''
 domain=host.removeprefix('www.')
 if domain in MEDIA:return 3 if x['source']==MEDIA[domain] else 0
 if x['source'] in MEDIA.values():return 2 if host=='news.google.com' else 1
 return 0

def previous_group(items, matcher=None):
 matcher=matcher or previous_similar
 out=[]; candidates=[]
 for a in sorted(items,key=lambda x:(publisher_priority(x),x['date'],x['url']),reverse=True):
  is_candidate=a['kind']=='news' and a['status']=='news'
  match=next((b for b in candidates if matcher(a,dict(b,branches=b['member_branches'])) and not any(district_conflict(a,r) for r in b['related'])),None) if is_candidate else None
  if match:
   match['related'].append(a);match['branches']=sorted(set(match['branches']+a['branches']))
   match['common']=match['common'] or a['common'] or len(match['branches'])>1
  else:
   entry=dict(a,related=[],member_branches=list(a['branches']),member_common=a['common'])
   out.append(entry)
   if is_candidate:candidates.append(entry)
 return sorted(out,key=lambda x:(max([x['date']]+[r['date'] for r in x['related']]),x['date'],x['url']),reverse=True)
def project_report_score(t):
 if re.search(INDEPENDENT_LAND_STEP,t):return 4
 if re.search(r'부지\s*조성|실시설계|토지\s*보상|정부\s*(?:최종\s*)?승인|(?:내년|올해|\d+일|\d+월).{0,18}착공(?!식)|착공\s*(?:추진|예정)',t):return 3
 if re.search(r'착공식|대통령\s*참석',t):return 1
 if re.search(r'착공|승인|발주|인가|확정|조성',t):return 2
 return 0

def group(items, matcher=None):
 if matcher is not None:return previous_group(items,matcher)
 # Group original rows, never borrow the representative's aggregated branch.
 # Retain all underlying articles, including the latest milestone.
 rows=sorted(items,key=lambda x:(publisher_priority(x),x['date'],x['url']),reverse=True)
 clusters=[]
 def eligible_news(r):return r['kind']=='news' and r['status']=='news'
 def compatible(aa,bb):
  if not all(eligible_news(r) for r in aa+bb):return False
  if any(project_conflict(x,y) for x in aa for y in bb):return False
  if all(similar(x,y) for x in aa for y in bb):return True
  all_rows=aa+bb
  keys={named_development(r['title']) for r in all_rows}
  if len(keys)==1 and '' not in keys:return True
  # Conservative bridge for paraphrases: all rows must retain common geographic
  # scope and two informative anchors plus the same milestone.
  if any(notice_numbers(r['title']) or project_identity(r['title']) for r in all_rows):return False
  if len({comparison_stage(r['title']) for r in all_rows})!=1:return False
  if not (set.intersection(*(set(r['branches']) for r in all_rows)) or set.intersection(*(set(city_keys(r['title'])) for r in all_rows))):return False
  if len(frozenset.intersection(*(comparison_words(r['title']) for r in all_rows)))<2:return False
  return any(similar(x,y) for x in aa for y in bb)
 for r in rows:
  if not eligible_news(r):clusters.append([r]);continue
  match=next((g for g in clusters if compatible(g,[r])),None)
  if match is None:clusters.append([r])
  else:match.append(r)
 i=0
 while i<len(clusters):
  j=i+1
  if not eligible_news(clusters[i][0]):i+=1;continue
  while j<len(clusters):
   if compatible(clusters[i],clusters[j]):
    clusters[i].extend(clusters.pop(j));j=i+1
   else:j+=1
  i+=1
 out=[]
 for members in clusters:
  members.sort(key=lambda r:(publisher_priority(r),r['date'],r['url']),reverse=True)
  # A named project may now have multiple milestones. Show the freshest
  # meaningful article, preferably a concrete new land or construction step.
  if len(members)>1 and all(named_development(r['title']) and named_development(r['title'])==named_development(members[0]['title']) for r in members):
   members.sort(key=lambda r:(r['date'],project_report_score(r['title']),publisher_priority(r),r['url']),reverse=True)
  a=members[0];bs=sorted(set().union(*(set(r['branches']) for r in members)))
  out.append(dict(a,related=members[1:],member_branches=list(a['branches']),member_common=a['common'],branches=bs,common=any(r['common'] for r in members) or len(bs)>1))
 return sorted(out,key=lambda x:(max([x['date']]+[r['date'] for r in x['related']]),x['date'],x['url']),reverse=True)

def plan(config_errors=None, *, publication=False):
 jobs=[]
 for b,ds in DISTRICTS.items():
  for d in ds:
   for t in TOPICS:
    area='("'+d+'" OR "'+d.replace(" ","")+'")' if " " in d else '"'+d+'"'
    jobs.append(('rss',d,f'{area} ({t}) when:8d'))
  for t in TOPICS:jobs.append(('rss',b,'('+ ' OR '.join('"'+x+'"' for x in ds+ALIASES[b])+') ('+t+') when:8d'))
 for r in ['부산','울산']:
  for t in TOPICS:jobs.append(('rss',r,f'{r} ({t}) when:8d'))
 for domain,m in MEDIA.items():
  for t in TOPICS:jobs.append(('rss',m,f'site:{domain} ({t}) when:8d'))
 # Recent searches are independent of the 8-day recall pass, so newer
 # results need not compete with a full week of ranked search results.
 if publication:
  recent=[(k,scope,q.replace('when:8d','when:2d')) for k,scope,q in jobs if k=='rss' and ((scope in ('부산','울산') and q.startswith(scope+' (')) or scope in MEDIA.values())]
  jobs=recent+jobs
 if not publication and os.getenv('NAVER_CLIENT_ID') and os.getenv('NAVER_CLIENT_SECRET'):
  for ds in DISTRICTS.values():
   for d in ds:
    for t in ['도시개발사업','재개발 재건축','산업단지 조성','도로 신설 확장','토지보상','공공시설 건립','부지 조성']:
     for k in ['news','cafe']:jobs.append((k,d,d+' '+t))
 # No direct feed is enabled by default. Configure only a feed with documented reuse permission.
 try:
  feeds=json.loads(os.getenv('RADAR_AUTHORIZED_FEEDS','{}'))
  if not isinstance(feeds,dict):raise ValueError('invalid feed configuration')
 except (ValueError,TypeError):
  if config_errors is None:raise ValueError('Invalid authorized feed configuration') from None
  config_errors.append(('direct','설정','InvalidFeedConfig'));feeds={}
 for domain,feed in feeds.items():
  try:
   if not isinstance(feed,str):raise ValueError('invalid feed')
   u=urlsplit(feed)
   if domain not in FEED_SOURCES or u.scheme!='https' or u.hostname not in (domain,'www.'+domain) or u.username or u.password or u.port not in (None,443):raise ValueError('Invalid authorized feed')
   jobs.append(('direct',FEED_SOURCES[domain],feed))
  except (ValueError,TypeError):
   if config_errors is None:raise ValueError('Invalid authorized feed') from None
   config_errors.append(('direct',FEED_SOURCES.get(domain,'설정'),'InvalidFeedConfig'))
 return jobs

def budget_remaining():
 return max(0.0,getattr(_context,'deadline',float('inf'))-time.monotonic())

def budget_expired():
 return budget_remaining()<=0

def request_timeout(limit):
 remaining=budget_remaining()
 if remaining<=0:raise TimeoutError('collection budget exhausted')
 return min(limit,remaining)

def fair_jobs(jobs):
 # Give every source family and district a turn before repeating its searches.
 buckets={}
 for j in jobs:buckets.setdefault((j[0],j[1]),deque()).append(j)
 keys=sorted(buckets,key=lambda k:(0 if k[0]=='direct' else 1 if k[1] in MEDIA.values() else 2 if k[1] in ('부산','울산') else 3,k[1],k[0]))
 while any(buckets.values()):
  for k in keys:
   if buckets[k]:yield buckets[k].popleft()

def error_label(error):
 from urllib.error import HTTPError, URLError
 import socket, ssl
 if isinstance(error,HTTPError):return f'HTTP {error.code}'
 reason=error.reason if isinstance(error,URLError) else error
 if isinstance(reason,socket.gaierror):return 'DNS temporary' if reason.errno==socket.EAI_AGAIN else 'DNS failure'
 if isinstance(reason,ssl.SSLCertVerificationError):return 'TLS certificate failure'
 if isinstance(reason,ssl.SSLError):return 'TLS failure'
 if isinstance(reason,TimeoutError):return 'TimeoutError'
 if isinstance(reason,ConnectionError):return type(reason).__name__
 return type(error).__name__

def replayable_partial(kind,label):
 # Replay only transient failures in paginated Naver searches.
 return kind in ('news','cafe') and isinstance(label,str) and label.startswith('partial pages: ') and (retryable(label.removeprefix('partial pages: ')) or label=='partial pages: ProviderCooldown')

def retryable(label):
 return label in ('TimeoutError','URLError','DNS temporary','ConnectionResetError','ConnectionRefusedError','ConnectionAbortedError','BrokenPipeError','ConnectionError','RemoteDisconnected','HTTP 408','HTTP 429','HTTP 500','HTTP 502','HTTP 503','HTTP 504')

# Shared provider cooldown: news and cafe requests use the same API host.
# Do not keep a worker asleep for a long server-directed pause.
_cooldowns={}
_cooldown_lock=Lock()
class ProviderCooldown(Exception):pass

def retry_after_seconds(value):
 if not isinstance(value,str):return None
 value=value.strip()
 if re.fullmatch(r'[0-9]{1,12}',value):return float(value)
 try:
  parsed=parsedate_to_datetime(value)
  if parsed.tzinfo is None:return None
  return max(0.,(parsed-dt.datetime.now(dt.timezone.utc)).total_seconds())
 except (ValueError,TypeError,OverflowError):return None

def set_provider_cooldown(host,seconds):
 with _cooldown_lock:
  _cooldowns[host]=max(_cooldowns.get(host,0),time.monotonic()+seconds)

def await_provider(host):
 while True:
  with _cooldown_lock:
   remaining=_cooldowns.get(host,0)-time.monotonic()
   if remaining<=0:
    _cooldowns.pop(host,None);return
  if remaining>15 or remaining>=budget_remaining():raise ProviderCooldown('provider cooldown active')
  time.sleep(remaining)

def get(url,headers):
 host=urlsplit(url).hostname
 for n in range(2):
  if budget_expired():raise TimeoutError('collection budget exhausted')
  await_provider(host)
  try:
   with (build_opener(NoRedirect()).open if 'X-NCP-APIGW-API-KEY' in headers else urlopen)(Request(url,headers=headers),timeout=request_timeout(15)) as r: data=r.read(4_000_001)
   if len(data)>4_000_000:raise ValueError('response too large')
   return data
  except Exception as e:
   from urllib.error import HTTPError
   if isinstance(e,HTTPError) and e.code in (429,503):
    delay=retry_after_seconds(e.headers.get('Retry-After') if e.headers else None)
    if delay is None and e.code==429:delay=2.
    if delay is not None:
     set_provider_cooldown(host,delay)
     if delay>15 or delay>=budget_remaining():raise ProviderCooldown('provider cooldown active') from e
   if n or not retryable(error_label(e)):raise
   time.sleep(min(.6,budget_remaining()))
class NoRedirect(HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None

def singleflight_cache(fn):
 # Share a single in-flight verification per URL without serializing unrelated URLs.
 cached=lru_cache(maxsize=4096)(fn)
 lock=Lock(); inflight={}
 @wraps(fn)
 def call(url):
  with lock:
   event=inflight.get(url)
   leader=event is None
   if leader: event=inflight[url]=Event()
  if not leader:
   remaining=budget_remaining()
   if remaining<=0 or not event.wait(timeout=None if remaining==float('inf') else remaining):return ''
   if budget_expired():return ''
   return cached(url)
  try:return cached(url)
  finally:
   with lock:
    inflight.pop(url,None);event.set()
 call.cache_clear=cached.cache_clear
 return call

@singleflight_cache
def verify_cafe(url):
 # Explicit opt-in only after provider terms are reviewed. No login, redirects or bypass.
 if budget_expired() or os.getenv('RADAR_VERIFY_PUBLIC_CAFE')!='1' or not cafe_identity(url):return ''
 global _cafe_count
 with _cafe_lock:
  if _cafe_count>=CAFE_LIMIT:return ''
  _cafe_count+=1
 try:
  with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'LX-Radar/97'}),timeout=request_timeout(8)) as r:
   data=r.read(1_000_001)
   if len(data)>1_000_000:return ''
   return cafe_date(data.decode('utf-8',errors='replace'),url)
 except Exception:return ''

@singleflight_cache
def verify_news(url):
 # Explicit publisher-specific permission, no redirect, login or access bypass.
 identity=article_identity(url)
 allowed=set(os.getenv('RADAR_VERIFY_NEWS_DOMAINS','').split(',')) & set(MEDIA)
 if budget_expired() or not identity or identity[0] not in allowed:return ''
 global _news_count
 with _cafe_lock:
  if _news_count>=200:return ''
  _news_count+=1
 try:
  with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'LX-Radar/97'}),timeout=request_timeout(8)) as r:
   data=r.read(1_000_001)
   if len(data)>1_000_000:return ''
   page=data.decode('utf-8',errors='replace')
   verified=article_date(page,url)
   if verified:
    with _cafe_lock:_news_locations[url]=extract_locations('울산',article_location_text(page,url))
   return verified
 except Exception:return ''
_news_count=0
_news_locations={}

def canonical_url(url):
 # Keep article identifiers; remove only known tracking parameters.
 if not isinstance(url,str) or not url:return ''
 try:
  u=urlsplit(url); port=u.port
 except ValueError:return ''
 if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or port not in (None,80 if u.scheme=='http' else 443) or '\\' in url or re.search(r'[\x00-\x20\x7f]',url):return ''
 try:
  url.encode('utf-8')
  q=urlencode(sorted((k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('gclid','fbclid')))
 except UnicodeError:return ''
 host=u.hostname.lower()
 if ':' in host:
  import ipaddress
  try:ipaddress.IPv6Address(host)
  except ValueError:return ''
 else:
  try:host=host.rstrip('.').encode('idna').decode('ascii')
  except UnicodeError:return ''
  if not host or len(host)>253 or not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in host.split('.')):return ''
 netloc='['+host+']' if ':' in host else host
 return urlunsplit((u.scheme,netloc,u.path or '/',q,''))
def rss_description(value,source):
 # Google RSS descriptions frequently contain a list of OTHER articles and publishers.
 # Plain text summaries remain usable; linked clusters are not article evidence.
 if re.search(r'<(?:a|ol|ul|li)\b',value or '',re.I):return ''
 return clean(value)

OUTSIDE=r'당진|서울|인천|대전|(?<!해운)대구|광주광역시|세종|제주|경기도|강원도|충청남도|충청북도|전라남도|전라북도|경상북도|경상남도|창원|김해|양산|진주|함안|포항|수원|성남|용인|고양|천안|청주|전주|여수|순천|베트남|세르비아|미국|일본|중국|해외'
LOCAL=r'부산|울산|기장군|울주군|가덕도|가덕신공항|에코델타|오시리아|미포산단|강동관광단지|동부산관광단지|해운대구|부산진구|사하구|영도구|사상구|동래구|금정구|연제구|수영구|정관읍|일광읍|온산읍|언양읍|범서읍|다운지구'
def local_status(title,desc,bs,status):
 if status=='excluded':return status
 external=list(re.finditer(OUTSIDE,title));local=re.search(LOCAL,title)
 if external:
  # Distinguish an explicitly named non-local company's origin from the project site.
  if local and all(m.end()<local.start() and re.match(r'\s*(?:소재\s*)?(?:기업|업체|건설사|시행사|본사)',title[m.end():]) for m in external):return status
  if local and project_identity(title)=='울산AI데이터센터' and all(m.group()=='당진' for m in external):return status
  if local or re.search(LOCAL,desc):return 'review'
  return 'excluded'
 if not local:return 'review'
 return status

# Store only short, explicit location search terms, never article bodies.
LOCATION_NAMES={'태화강역':'울산 태화강역','신복교차로':'울산 신복교차로','월봉사':'울산 동구 월봉사'}
PROJECT_LOCATIONS={'부산:가덕도신공항':'부산 가덕도신공항','부산:대저공공주택지구':'부산 강서구 대저 공공주택지구','부산:영도중리산관광단지':'부산 영도구 중리산','울산:친환경자동차일반산단':'울산 친환경 자동차 일반산업단지'}
def clean_locations(values):
 if not isinstance(values,list):return []
 return sorted(set(v for v in values if isinstance(v,str) and v in set(LOCATION_NAMES.values())|set(PROJECT_LOCATIONS.values())))[:10]

def extract_locations(title, description=''):
 # Restricted gazetteer: names in candidate/site context only. No inferred coordinates.
 key=named_development(title)
 out=[PROJECT_LOCATIONS[key]] if key in PROJECT_LOCATIONS else []
 if not re.search(r'울산',title):return clean_locations(out)
 for text in (title,description):
  for sentence in re.split(r'[\n。!?]|(?<=다)\.\s',text[:20000]):
   if not re.search(r'후보|사업지|대상지|부지|건립|신축|조성|설치',sentence):continue
   if re.search(r'인근과 무관|후보지에서 제외|후보지 제외|참고 사례|비교 사례',sentence):continue
   for name,query in LOCATION_NAMES.items():
    if name in sentence:out.append(query)
 return clean_locations(out)

def add_original_locations(row):
 with _cafe_lock:extra=_news_locations.get(row['url'],[])
 locations=clean_locations(row.get('locations',[])+(extra if '울산' in row['title'] else []))
 if locations:row['locations']=locations

def record(title,source,url,d,kind,desc=''):
 try:url=canonical_url(url)
 except (ValueError,TypeError):return None
 if not isinstance(title,str) or not title.strip() or urlsplit(url).scheme not in ('http','https') or not urlsplit(url).hostname or urlsplit(url).username or urlsplit(url).password:return None
 subject=title
 bs=branches(subject+' '+desc); status=local_status(subject,desc,bs,classify(title,desc))
 if re.search(OUTSIDE,title) and status=='excluded' and not re.search(r'부산|울산|기장군|울주군',title):bs=[]
 if kind=='cafe' and status!='excluded':status='review'
 row=dict(id=hashlib.sha256((kind+'|'+url).encode()).hexdigest()[:24],title=title,source=source,url=url,date=d,kind=kind,status=status,branches=bs,common=len(bs)!=1,first_seen=now().date().isoformat())
 if kind=='news' and status!='excluded':
  locations=extract_locations(title,desc)
  if locations:row['locations']=locations
 return row
class PartialFetch(Exception):
 def __init__(self,rows,cause):self.rows=rows;self.cause=cause

def search_result_url(entry,kind):
 if not isinstance(entry,dict):return ''
 for candidate in (entry.get('originallink'),entry.get('link')):
  url=canonical_url(candidate)
  if url and (kind!='cafe' or cafe_identity(url)):return url
 return ''

def search_page_identity(entries,kind):
 identities=[]
 for entry in entries:
  url=search_result_url(entry,kind)
  if url:
   identity=cafe_identity(url) if kind=='cafe' else None
   identities.append(('cafe',*identity) if identity else ('url',url))
 # Ignore malformed rows and duplicate occurrences: neither adds a new article.
 return tuple(sorted(set(identities)))

def fetch(job,day,include_corrections=False):
 k,scope,q=job; rows=[]; cap=False; h={'User-Agent':'LX-Radar/97'}
 if k in ('rss','direct'):
  if k=='direct':
   if budget_expired():raise TimeoutError('collection budget exhausted')
   with build_opener(NoRedirect()).open(Request(q,headers=h),timeout=request_timeout(15)) as response: content=response.read(4_000_001)
   if len(content)>4_000_000:raise ValueError('response too large')
  else:content=get('https://news.google.com/rss/search?'+urlencode(dict(q=q,hl='ko',gl='KR',ceid='KR:ko')),h)
  entries=feed_entries(content); cap=len(entries)>=100
  for title,link,published,source,description in entries:
   if budget_expired():raise PartialFetch(rows,'budget exhausted during feed')
   if k=='direct':
    try:
     normalized_link=canonical_url(link)
     if not normalized_link or urlsplit(normalized_link).scheme!='https' or urlsplit(normalized_link).port not in (None,443):continue
     host=urlsplit(normalized_link).hostname or ''
     domain=next((d for d,m in FEED_SOURCES.items() if m==scope),'')
     if not domain or host not in (domain,'www.'+domain):continue
    except ValueError:continue
    source=scope
   source=clean(source) or '언론보도'
   title=title.removesuffix(' - '+source)
   row=record(clean(title),source,link,feed_date(published),'news',rss_description(description,source) if k=='rss' else clean(description))
   if row:
    row['date_basis']='publisher_feed' if k=='direct' else 'google_feed'
    # An explicitly permitted publisher URL may provide stronger original-date evidence.
    # Do not resolve Google redirect URLs or fetch unauthorized pages.
    if row['status']!='excluded' and article_identity(row['url']) and urlsplit(row['url']).hostname.removeprefix('www.') in MEDIA:
     verified=verify_news(row['url'])
     if verified:
      row.update(date=verified,date_basis='original_verified')
      add_original_locations(row)
    rows.append(row)
  if entries and not rows:raise ValueError('feed has no usable article identifiers')
  if len(rows)<len(entries):cap=True
 else:
  h.update({'X-NCP-APIGW-API-KEY-ID':os.environ['NAVER_CLIENT_ID'],'X-NCP-APIGW-API-KEY':os.environ['NAVER_CLIENT_SECRET']})
  seen_pages=set(); seen_identities=set()
  for start in range(1,902,100):
   try:
    if budget_expired():raise TimeoutError('collection budget exhausted')
    data=json.loads(get('https://naverapihub.apigw.ntruss.com/search/v1/'+('news' if k=='news' else 'cafearticle')+'?'+urlencode(dict(query=q,display=100,start=start,sort='date',format='json')),h)); entries=data['items']
    if not isinstance(entries,list):raise ValueError('invalid search result')
    fingerprint=search_page_identity(entries,k)
    if entries and fingerprint in seen_pages:raise ValueError('repeated search page')
    seen_pages.add(fingerprint)
    current_identities=set(fingerprint)
    # Overlapping pages reduce unique coverage even when the page fingerprint changes.
    if current_identities & seen_identities:cap=True
    if entries and current_identities and current_identities <= seen_identities:raise ValueError('search page has no new identifiers')
    if len(current_identities)<len(entries):cap=True
    seen_identities.update(current_identities)
   except Exception as e:
    if rows:raise PartialFetch([x for x in rows if x],error_label(e)) from e
    raise
   page_start=len(rows)
   for e in entries:
    if budget_expired():raise PartialFetch([x for x in rows if x], 'budget exhausted during page')
    if not isinstance(e,dict):continue
    if not isinstance(e.get('title'),str):continue
    e={**e,**{field:e.get(field) if isinstance(e.get(field),str) else '' for field in ('description','originallink','link','cafename','pubDate')}}
    url=search_result_url(e,k)
    if not url:continue
    host=urlsplit(url).hostname or ''
    source=(e.get('cafename') if k=='cafe' else '') or next((m for domain,m in MEDIA.items() if host==domain or host.endswith('.'+domain)),host)
    candidate=record(clean(e.get('title')),source,url,date(e.get('pubDate','')) if k=='news' else '',k,clean(e.get('description')))
    if candidate and k=='cafe' and candidate['status']!='excluded':
     candidate['date']=verify_cafe(url)
     if candidate['date']:
      candidate['date_basis']='original_verified'
      if local_status(candidate['title'],'',branches(candidate['title']),classify(candidate['title']))=='news':candidate['status']='news'
    if candidate and k=='news':
     candidate['date_basis']='naver_provided'
     verified=verify_news(url) if candidate['status']!='excluded' else ''
     candidate['date']=verified
     if verified:
      candidate['date_basis']='original_verified'
      add_original_locations(candidate)
     elif candidate['status']=='news':candidate['status']='review'
    if candidate:rows.append(candidate)
   if entries and len(rows)==page_start:
    if rows:raise PartialFetch(rows,'page has no usable article identifiers')
    raise ValueError('page has no usable article identifiers')
   if len(rows)-page_start<len(entries):cap=True
   total=data.get('total')
   if type(total) is not int or total<0:cap=True
   # A short page that contradicts the reported total is not proof of complete coverage.
   if len(entries)<100:
    if type(total) is int and total!=start-1+len(entries):cap=True
    if not entries and type(total) is int and total>start-1:
     if rows:raise PartialFetch(rows,'empty page before reported total')
     raise ValueError('empty page before reported total')
    break
   if type(total) is int and total>=start and start+99>=total:
    if total<start-1+len(entries):cap=True
    break
   if type(total) is int and total<start:cap=True
   # Do not stop on an apparently old page: search sort is not a guaranteed date ordering.
   if start==901:cap=True
 return filter_fetch_rows(rows,day,include_corrections),cap

def filter_fetch_rows(rows,day,include_corrections=False):
 return [x for x in rows if x and (not x['date'] or weekly(x['date'],day) or (include_corrections and x.get('date_basis')=='original_verified'))]

def retired_source(x):
 # Migration guard for old snapshots and search results from retired source integrations.
 try:host=(urlsplit(x.get('url','')).hostname or '').removeprefix('www.')
 except (ValueError,TypeError,AttributeError):host=''
 return host in ('busan.go.kr','ulsan.go.kr','eum.go.kr') or x.get('source') in ('부산광역시 고시','울산광역시 고시','토지이음 고시')

def eligible(x,day):
 if not isinstance(x,dict) or retired_source(x):return False
 # Undated items cannot be certified as belonging to the seven-day window.
 return (x.get('kind')!='cafe' or x.get('date_basis')=='original_verified') and x.get('date_basis') in (None,'original_verified','publisher_feed','google_feed') and weekly(x.get('date',''),day)
def enrich_from_undated(merged, candidates):
 # Only exact canonical URL and kind matches; never create a dated record from an undated candidate.
 # Evaluate all clues together: concurrent search completion order must not decide the branch.
 clues={}
 for x in candidates:
  current=merged.get(x['id'])
  if not current or current['kind']!='news' or x.get('kind')!='news' or x.get('status')=='excluded' or current['status']=='excluded':continue
  if x['branches']:clues.setdefault(x['id'],[]).append(set(x['branches']))
 for key,sets in clues.items():
  current=merged[key]
  if current['branches']:continue
  # A disjoint geographic clue is ambiguous; keep the article in common review.
  if any(a.isdisjoint(b) for i,a in enumerate(sets) for b in sets[i+1:]):continue
  extra=set.union(*sets)
  merged[key]=dict(current,branches=sorted(extra),common=len(extra)!=1)
 return merged

def merge_record(a,b):
 # Never let weaker date evidence or weaker relevance erase stronger evidence.
 rank={'original_verified':3,'publisher_feed':2,'google_feed':1}
 best=max((a,b),key=lambda x:(rank.get(x.get('date_basis'),0), -dt.date.fromisoformat(x['date']).toordinal(),x['title'],x['source']))
 out=dict(best)
 scope_rows=[x for x in (a,b) if x['status']!='excluded'] or [a,b]
 out['branches']=sorted({branch for x in scope_rows for branch in x['branches']})
 out['common']=any(x['common'] for x in scope_rows) or len(out['branches'])!=1
 out['first_seen']=min((v for v in (a['first_seen'],b['first_seen']) if v),default='')
 status_rank={'excluded':0,'review':1,'news':2}
 out['status']=max((a['status'],b['status']),key=lambda v:status_rank.get(v,0))
 locations=clean_locations(a.get('locations',[])+b.get('locations',[]))
 if locations:out['locations']=locations
 return out

def expired_verified(x,day):
 if not isinstance(x,dict) or x.get('date_basis')!='original_verified':return False
 try:d=dt.date.fromisoformat(x.get('date',''))
 except (TypeError,ValueError):return False
 return d.isoformat()==x['date'] and d<day-dt.timedelta(days=6)

def normalize_rows(rows,day):
 out={}
 rows=list(rows)
 expired_verified=set()
 for x in rows:
  if not isinstance(x,dict) or x.get('date_basis')!='original_verified' or x.get('kind') not in ('news','cafe'):continue
  try:d=dt.date.fromisoformat(x.get('date',''))
  except (TypeError,ValueError):continue
  if d.isoformat()!=x['date'] or d>=day-dt.timedelta(days=6):continue
  url=canonical_url(x.get('url'))
  if url:expired_verified.add((x['kind'],url))
 for x in rows:
  if not eligible(x,day):continue
  if not all(isinstance(x.get(k),str) and x[k] for k in ('title','source','url','kind')):continue
  if x['kind'] not in ('news','cafe') or x.get('status') not in ('news','review','excluded'):continue
  if not isinstance(x.get('branches'),list) or not all(isinstance(b,str) and b in DISTRICTS for b in x['branches']):continue
  if not isinstance(x.get('common'),bool):continue
  if x.get('date_basis') is not None and x.get('date_basis') not in ('original_verified','publisher_feed','google_feed'):continue
  first_seen=x.get('first_seen','')
  try:
   first=dt.date.fromisoformat(first_seen)
   if first.isoformat()!=first_seen or first>day:first_seen=''
  except (ValueError,TypeError):first_seen=''
  try:url=canonical_url(x['url'])
  except (ValueError,TypeError):continue
  if not url or (x['kind'],url) in expired_verified:continue
  key=hashlib.sha256((x['kind']+'|'+url).encode()).hexdigest()[:24]
  y={k:x[k] for k in ('title','source','date','kind','status','branches','common','date_basis') if k in x};y.update(id=key,url=url,first_seen=first_seen)
  locations=clean_locations(x.get('locations'))
  if locations:y['locations']=locations
  y['branches']=sorted(set(y['branches']))
  y['common']=y['common'] or len(y['branches'])!=1
  out[key]=merge_record(out[key],y) if key in out else y
 return out

def count_field(d,key):
 value=d.get(key,0)
 return value if type(value) is int and value>=0 else 0

def clean_diagnostics(rows):
 if not isinstance(rows,list):return []
 out=[]
 for d in rows:
  if not isinstance(d,dict) or not all(isinstance(d.get(k),str) for k in ('kind','scope','query')) or (d.get('error') is not None and not isinstance(d.get('error'),str)):continue
  if d['scope'].endswith(('공식고시 검색','토지이음 검색')) or d['scope'] in ('부산광역시 고시','울산광역시 고시','토지이음 고시'):continue
  row={k:d[k] for k in ('kind','scope','query','error','initial_error') if k in d and (d[k] is None or isinstance(d[k],str))}
  row.update({k:count_field(d,k) for k in ('count','accepted','undated','excluded','date_unverified')})
  row.update({k:d[k] for k in ('cap','retry_attempted','split_attempted') if type(d.get(k)) is bool})
  out.append(row)
 return out

def coverage_summary(diagnostics):
 out={}
 for d in diagnostics:
  if not isinstance(d,dict) or not isinstance(d.get('kind'),str) or not isinstance(d.get('scope'),str):continue
  k=d['kind'];scope=d['scope'];key=(k,scope)
  row=out.setdefault(key,dict(kind=k,scope=scope,planned=0,ok=0,failed=0,partial=0,skipped=0,cap=0,accepted=0,undated=0,excluded=0,empty=0,date_unverified=0,retried=0,recovered=0,complete=0))
  row['planned']+=1
  error=d.get('error') or ''
  if not isinstance(error,str):error='invalid diagnostic'
  state='skipped' if error=='budget exhausted' else 'partial' if error.startswith('partial') else 'failed' if error else 'ok'
  row['complete']+=int(state=='ok' and not d.get('cap') and not count_field(d,'date_unverified'));row['retried']+=int(bool(d.get('retry_attempted')));row['recovered']+=int(bool(d.get('retry_attempted')) and state=='ok');row[state]+=1;row['cap']+=int(bool(d.get('cap')));row['accepted']+=count_field(d,'accepted');row['undated']+=count_field(d,'undated');row['excluded']+=count_field(d,'excluded');row['empty']+=int(state=='ok' and not d.get('cap') and type(d.get('count',0)) is int and d.get('count',0)==0);row['date_unverified']+=count_field(d,'date_unverified')
 return [out[k] for k in sorted(out)]

def direct_configured():
 try:return any(j[0]=='direct' for j in plan([]))
 except (ValueError,TypeError):return False

SNAPSHOT_VERSION = 97

def valid_prior_partition(raw,items):
 # Historical grouping rules may differ. Trust only a lossless partition of
 # the independently validated raw rows, never historical grouping decisions.
 by_id={r['id']:r for r in raw}; seen=set()
 for g in items:
  if not isinstance(g,dict) or not isinstance(g.get('related'),list):return False
  if not isinstance(g.get('id'),str):return False
  r=by_id.get(g['id'])
  if r is None:return False
  related=g['related']; members=[r]+related
  for m in members:
   if not isinstance(m,dict) or not isinstance(m.get('id'),str) or m['id'] in seen or by_id.get(m['id'])!=m:return False
   seen.add(m['id'])
  if related and any(m['kind']!='news' or m['status']!='news' for m in members):return False
  bs=sorted(set().union(*(set(m['branches']) for m in members)))
  expected=dict(r,related=related,member_branches=r['branches'],member_common=r['common'],branches=bs,common=any(m['common'] for m in members) or len(bs)>1)
  if g!=expected:return False
 return seen==set(by_id)

def validate_snapshot(payload,day,*,allow_legacy_group=False):
 # Validate publication as a whole before replacing the last good snapshot.
 if not isinstance(payload,dict) or payload.get('version')!=SNAPSHOT_VERSION or payload.get('retention_date')!=day.isoformat():raise ValueError('invalid retention date')
 raw=payload.get('raw');items=payload.get('items')
 if not isinstance(raw,list) or not isinstance(items,list):raise ValueError('invalid snapshot arrays')
 normalized=normalize_rows(raw,day)
 if len(normalized)!=len(raw) or any(not isinstance(x,dict) or normalized.get(x.get('id'))!=x for x in raw):raise ValueError('invalid or duplicate raw records')
 if group(raw)!=items and not (allow_legacy_group and valid_prior_partition(raw,items)):raise ValueError('publication grouping mismatch')
 diagnostics=payload.get('diagnostics')
 if isinstance(diagnostics,list) and any(isinstance(d,dict) and d.get('kind')=='direct' and d.get('query')!='authorized feed (URL omitted)' for d in diagnostics):raise ValueError('private feed URL in publication')
 if not isinstance(diagnostics,list) or clean_diagnostics(diagnostics)!=diagnostics or coverage_summary(diagnostics)!=payload.get('coverage'):raise ValueError('invalid diagnostics')
 return True

def apply_precision(x):
 # Title-only evidence is deliberate: old RSS descriptions are not persisted and
 # can contain related articles rather than the actual project. Never promote an
 # old exclusion. Review candidates stay review unless a verified cafe or a
 # title alone independently satisfies the new gate and original date rules.
 x=dict(x); title=x['title']; bs=branches(title)
 status=local_status(title,'',bs,classify(title))
 if x['status']=='excluded' or status=='excluded':x['status']='excluded'
 elif status!='news':x['status']='review'
 elif x['status']=='review' and x['kind']!='cafe':x['status']='review'
 elif x['kind']=='cafe' and x.get('date_basis')!='original_verified':x['status']='review'
 else:x['status']='news'
 if re.search(OUTSIDE,title) and x['status']=='excluded' and not re.search(LOCAL,title):bs=[]
 x['branches']=sorted(set(bs));x['common']=len(bs)!=1
 if x['kind']=='news' and x['status']!='excluded':
  locations=clean_locations(x.get('locations',[])+extract_locations(title))
  if locations:x['locations']=locations
 return x

def publish(old,merged,diagnostics,attempt,last_success,naver,day):
 raw=[apply_precision(x) for x in normalize_rows(merged.values(),day).values()]
 diagnostics=clean_diagnostics(diagnostics)
 for d in diagnostics:
  if d['kind']=='direct':d['query']='authorized feed (URL omitted)'
 payload=dict(version=SNAPSHOT_VERSION,filter_revision='2026-12-18-project-v1',attempt=attempt,last_success=last_success,naver=naver,verification=dict(news=bool(os.getenv('RADAR_VERIFY_NEWS_DOMAINS')),cafe=os.getenv('RADAR_VERIFY_PUBLIC_CAFE')=='1',direct=direct_configured()),diagnostics=diagnostics,coverage=coverage_summary(diagnostics),raw=raw,items=group(raw),retention_date=day.isoformat())
 validate_snapshot(payload,day)
 blob=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode('utf-8')
 if len(blob)>30_000_000:raise ValueError('publication exceeds snapshot read limit')
 tmp=OUT.with_suffix('.tmp')
 try:
  tmp.write_bytes(blob)
  validate_snapshot(json.loads(tmp.read_bytes()),day)
  tmp.replace(OUT)
 finally:
  tmp.unlink(missing_ok=True)
 return payload
def check_prior(old, *, remote=False):
 # Local and remote current snapshots have the same integrity requirements.
 if not isinstance(old,dict) or not isinstance(old.get('raw'),list):raise ValueError('previous snapshot format')
 if remote and old.get('version') not in range(40,SNAPSHOT_VERSION+1):raise ValueError('previous snapshot version')
 if old.get('version')==SNAPSHOT_VERSION:
  if 'retention_date' in old:
   retained=dt.date.fromisoformat(old['retention_date'])
   if retained>now().date():raise ValueError('future previous snapshot')
   validate_snapshot(old,retained,allow_legacy_group=True)
  elif old['raw'] or old.get('items') or old.get('attempt') or old.get('last_success'):
   raise ValueError('incomplete current snapshot')
 return old

def read_local_prior():
 with OUT.open('rb') as f:blob=f.read(30_000_001)
 if len(blob)>30_000_000:raise ValueError('previous snapshot too large')
 return check_prior(json.loads(blob))

def prior():
 url=os.getenv('RADAR_PREVIOUS_URL','')
 if url:
  try:
   from urllib.error import HTTPError
   try:
    with urlopen(Request(url+'?t='+str(int(time.time())),headers={'Cache-Control':'no-cache','User-Agent':'LX-Radar/97'}),timeout=20) as response:
     blob=response.read(30_000_001)
     if len(blob)>30_000_000:raise ValueError("previous snapshot too large")
     old=json.loads(blob)
   except HTTPError as e:
    if e.code==404 and os.getenv('RADAR_ALLOW_BOOTSTRAP')=='1':return {}
    raise
   return check_prior(old,remote=True)
  except Exception as e:raise RuntimeError('Previous snapshot unavailable; refusing to overwrite it') from e
 if not OUT.exists():return {}
 return read_local_prior()
def publication_prior(old):
 # Legacy snapshots lack per-record API provenance. If Naver was enabled,
 # rebuild from permitted sources rather than republish mixed derivative data.
 if old.get('naver') or any(isinstance(d,dict) and d.get('kind') in ('news','cafe') for d in old.get('diagnostics',[])):
  return dict(old,raw=[],items=[],diagnostics=[],coverage=[],naver=False,last_success=None)
 return old

def purge(local_only=False):
 old=publication_prior(read_local_prior() if local_only else prior());day=now().date()
 if not isinstance(old,dict) or not isinstance(old.get('raw'),list):raise ValueError('invalid local snapshot; refusing overwrite')
 return publish(old,normalize_rows(old.get('raw',[]),day),old.get('diagnostics',[]),old.get('attempt'),old.get('last_success'),old.get('naver',False),day)
def run():
 global _news_count,_cafe_count
 _news_count=_cafe_count=0
 _news_locations.clear()
 comparison_stage.cache_clear();comparison_words.cache_clear();explicit_districts.cache_clear()
 verify_news.cache_clear();verify_cafe.cache_clear()
 day=now().date();old=publication_prior(prior());merged=normalize_rows(old.get('raw',[]),day);diagnostics=[]
 deadline=time.monotonic()+float(os.getenv('RADAR_COLLECTION_BUDGET_SECONDS','2400'))
 def worker(job):
  _context.deadline=deadline
  if time.monotonic()>=deadline:return job,[],False,'budget exhausted'
  try:
   r,c=fetch(job,day,include_corrections=True)
   return job,r,c,None
  except PartialFetch as e:return job,filter_fetch_rows(e.rows,day,True),True,'partial pages: '+e.cause
  except Exception as e:return job,[],False,error_label(e)
 config_errors=[]
 jobs=plan(config_errors, publication=True)
 for kind,scope,error in config_errors:
  diagnostics.append(dict(kind=kind,scope=scope,query="authorized feed (URL omitted)",count=0,error=error,cap=False))
 # Start with diverse sources and regions, not all searches for a single district.
 jobs=list(fair_jobs(jobs))
 invalidated=set(); undated_candidates=[]
 def consume(job,rows,cap,error):
  diagnostics.append(dict(kind=job[0],scope=job[1],query=job[2],count=len(rows),error=error,cap=cap,undated=sum(not x.get('date') for x in rows),excluded=sum(x.get('status')=='excluded' for x in rows),accepted=sum(eligible(x,day) and x.get('status')!='excluded' for x in rows),date_unverified=sum(not x.get('date') and x.get('status')!='excluded' for x in rows)))
  for x in rows:
   if expired_verified(x,day):
    merged.pop(x['id'],None)
    invalidated.add(x['id'])
    continue
   if x['id'] in invalidated:continue
   if not eligible(x,day):
    if not x.get('date') and x.get('date_basis')=='naver_provided':undated_candidates.append(x)
    continue
   merged[x['id']]=merge_record(merged[x['id']],x) if x['id'] in merged else x
 def split_worker(job):
  _context.deadline=deadline
  rows=[]; failures=[]; unresolved=False
  for offset in range(3 if re.search(r'when:2d\b',job[2]) else 7):
   if budget_expired():failures.append('budget exhausted');unresolved=True;break
   d=day-dt.timedelta(days=offset)
   q=re.sub(r'when:\d+d','',job[2])+f' after:{d-dt.timedelta(days=1)} before:{d+dt.timedelta(days=1)}'
   try:
    more,hit=fetch((job[0],job[1],q),day,include_corrections=True);rows.extend(more);unresolved|=hit
    if any(not x.get('date') and x.get('status')!='excluded' for x in more):
     unresolved=True;failures.append('undated split candidates')
   except PartialFetch as e:
    rows.extend(filter_fetch_rows(e.rows,day,True));failures.append('partial pages: '+e.cause);unresolved=True
   except Exception as e:failures.append(error_label(e));unresolved=True
  return job,rows,unresolved,('partial split: '+','.join(failures)) if failures else None
 pending=[]; retry=[]
 with ThreadPoolExecutor(max_workers=6) as pool:
  futures=[pool.submit(worker,j) for j in jobs]
  for future in as_completed(futures):
   job,rows,cap,error=future.result()
   consume(job,rows,cap,error)
   if job[0]=='rss' and cap and (not error or error.startswith('partial pages:')):pending.append(job)
   if retryable(error) or error=='ProviderCooldown' or replayable_partial(job[0],error):retry.append(job)
  # One bounded second pass, only after all base searches have had a chance.
  # Permanent HTTP/auth failures are not repeated. Partial Naver pages with transient errors get one replay.
  # Cooldown-blocked queries get one later chance; get() still enforces Retry-After.
  initial={(d['kind'],d['scope'],d['query']):d for d in diagnostics}
  if time.monotonic()<deadline:
   for future in as_completed([pool.submit(worker,j) for j in fair_jobs(retry)]):
    job,rows,cap,error=future.result()
    base=initial[job]; first_error=base['error']
    if error=='budget exhausted':continue
    consume(job,rows,cap,error);extra=diagnostics.pop()
    if replayable_partial(job[0],first_error) and error:
     # Preserve first-pass evidence on unsuccessful replay; do not double count overlapping pages.
     for field in ('count','undated','excluded','accepted','date_unverified'):base[field]=max(base[field],extra[field])
     base['cap']=True
     base['error']='partial pages: '+(error.removeprefix('partial pages: '))
    else:base.update(extra)
    base['retry_attempted']=True;base['initial_error']=first_error
    if job[0]=='rss' and cap and (not error or error.startswith('partial pages:')):pending.append(job)
  index={(d['kind'],d['scope'],d['query']):d for d in diagnostics}
  for future in as_completed([pool.submit(split_worker,j) for j in fair_jobs(dict.fromkeys(pending))]):
   job,rows,cap,error=future.result()
   base=index[job]
   consume(job,rows,cap,error)
   extra=diagnostics.pop()
   for field in ('count','undated','excluded','accepted','date_unverified'):base[field]+=extra[field]
   usable_split=any(eligible(x,day) and x.get('status')!='excluded' for x in rows)
   base_error=base['error']
   base['cap']=cap or (not usable_split and (base['count']>0 or bool(base_error)));base['error']=error;base['split_attempted']=True
   if base_error and base['cap'] and not error:base['error']=base_error
   if not usable_split and base['count'] and not error:base['error']='partial split: no usable dated results'
 enrich_from_undated(merged,undated_candidates)
 success=sum(not d['error'] for d in diagnostics)
 usable=sum(not d['error'] or (str(d['error']).startswith('partial') and d['accepted']>0) for d in diagnostics)
 diagnostics.sort(key=lambda d:(d['kind'],d['scope'],d['query']))
 payload=publish(old,merged,diagnostics,now().isoformat(),now().isoformat() if usable else old.get('last_success'),any(j[0]=='cafe' for j in jobs),now().date())
 print(f"{success}/{len(diagnostics)} successful; {sum(x['status']=='news' for x in payload['raw'])} selected records; {len(payload['raw'])} retained candidates")
def prepare_deployment():
 # A collection may finish just before midnight. Revalidate the original
 # snapshot against its own date before rolling forward locally.
 with OUT.open('rb') as f:blob=f.read(30_000_001)
 if len(blob)>30_000_000:raise ValueError('publication exceeds snapshot read limit')
 payload=json.loads(blob)
 retained=dt.date.fromisoformat(payload['retention_date'])
 validate_snapshot(payload,retained)
 today=now().date()
 if retained>today:raise ValueError('future retention date')
 if retained<today:purge(local_only=True)
 return validate_file()

def validate_file():
 # Independent deployment gate: reject stale, oversized or malformed output.
 with OUT.open('rb') as f:blob=f.read(30_000_001)
 if len(blob)>30_000_000:raise ValueError('publication exceeds snapshot read limit')
 return validate_snapshot(json.loads(blob),now().date())

if __name__=='__main__':
 if '--prepare-deployment' in sys.argv:prepare_deployment();print('Deployment preparation: PASS')
 elif '--validate' in sys.argv:validate_file();print('Publication validation: PASS')
 elif '--purge' in sys.argv:purge()
 else:run()
