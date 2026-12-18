import unittest,datetime as dt,json
from unittest.mock import patch
import collect as c
class Radar(unittest.TestCase):
 def test_plan(self):
  self.assertEqual(sum(map(len,c.DISTRICTS.values())),21)
  with patch.dict('os.environ',{},clear=True):self.assertEqual(len(c.plan()),204)
 def test_dates(self):
  day=dt.date(2026,12,12)
  for d,result in [('2026-12-06',True),('2026-12-05',False),('2026-12-13',False),('',False)]:self.assertEqual(c.weekly(d,day),result)
 def test_noise(self):
  for t in ['김해공항 입구서 관광버스 인도 침범…신호기 넘어져 택시 2대 충격','김해공항 국제선 여객 10명중 6명 일본·대만 노선 이용','김해공항 관광버스 인도 침범…택시 덮쳐','김해국제공항서 인도 돌진한 관광버스']:self.assertEqual(c.classify(t),'excluded')
  for t in ['김해공항 터미널 확장','울산 산업단지 착공','부산 북항 재개발 기본계획','기장군 공공청사 건립']:self.assertEqual(c.classify(t),'news')
 def test_group(self):
  def r(t,s,u):return c.record(t,s,'https://example.com/'+u,'2026-12-12','news')
  rows=c.group([r('울산 산업단지 조성 착공','연합뉴스','1'),r('울산 산업단지 조성 착공','경상일보','2'),r('울산 산업단지 조성 준공','경상일보','3')]);self.assertEqual(len(rows),2);self.assertEqual(next(x for x in rows if x['related'])['source'],'경상일보')
 def test_cafe(self):
  a=c.record('울산 산단 조성','카페','https://cafe.naver.com/test/1','','cafe');self.assertEqual(a['status'],'review');self.assertFalse(a['date'])
 def test_rss(self):
  xml='<rss><channel>'+''.join(f'<item><title>울산 산업단지 조성 {i}</title><source>경상일보</source><link>https://example.com/{i}</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate></item>' for i in range(15))+'</channel></rss>'
  with patch.object(c,'get',return_value=xml.encode()):rows,cap=c.fetch(('rss','울산','test'),dt.date(2026,12,12));self.assertEqual(len(rows),15);self.assertFalse(cap)
 def test_common(self):self.assertEqual(set(c.branches('부산 북항과 울산 산업단지')),{'부산중부','울산'})

class Retention(unittest.TestCase):
 def test_purge_nested_and_undated(self):
  import tempfile,json
  from pathlib import Path
  day=dt.date(2026,12,12)
  def row(d,n):return c.record('울산 산업단지 착공 '+n,'경상일보','https://example.com/'+n,d,'news')
  good=row('2026-12-06','1');expired=row('2026-12-05','2');unknown=row('','3');future=row('2026-12-13','4')
  good['related']=[expired]
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)):
   c.OUT.write_text(json.dumps(dict(raw=[good,expired,unknown,future],items=[good],attempt='old',last_success='old')))
   out=c.purge();self.assertEqual([x['id'] for x in out['raw']],[good['id']]);self.assertEqual(out['items'][0]['related'],[]);self.assertEqual(out['attempt'],'old');self.assertNotIn(expired['id'],c.OUT.read_text())
 def test_failure_retention(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','test','test')]),patch.object(c,'fetch',side_effect=OSError):
   r=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news');c.OUT.write_text(json.dumps(dict(raw=[r],last_success='old')));c.run();out=json.loads(c.OUT.read_text());self.assertEqual(len(out['raw']),1);self.assertEqual(out['last_success'],'old');self.assertEqual(out['diagnostics'][0]['error'],'OSError')
 def test_kst_boundary(self):
  self.assertEqual(c.date('Fri, 11 Dec 2026 15:00:00 GMT'),'2026-12-12')
 def test_cap_split(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','test','test when:8d')]),patch.object(c,'fetch',side_effect=[([],True)]+[([],False)]*7) as f:
   c.run();self.assertEqual(f.call_count,8);self.assertFalse(json.loads(c.OUT.read_text())['diagnostics'][0]['cap'])


class V42(unittest.TestCase):
 def test_new_terms(self):
  for title in ['울산 월봉사에 전통문화체험관 짓는다','부산 데이터센터 인허가 빨라진다','울산 신항 배후부지 확보']:
   self.assertEqual(c.classify(title),'news')
 def test_generic_action(self):
  self.assertEqual(c.classify('부산시 복지사업 추진'),'excluded')
 def test_aliases(self):
  self.assertIn('기장',c.branches('오시리아 관광시설 조성'))
  self.assertIn('부산동부',c.branches('반여동 도시재생 추진'))
 def test_same_title_distinct_dates(self):
  a=c.record('산업단지 착공','신문','https://example.com/1','2026-12-06','news')
  b=c.record('산업단지 착공','신문','https://example.com/2','2026-12-12','news')
  self.assertFalse(c.similar(a,b))
 def test_rss_description(self):
  xml=b'<rss><channel><item><title>test</title><source>news</source><link>https://example.com/a</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate><description>'+ '울산 산업단지 착공'.encode()+b'</description></item></channel></rss>'
  with patch.object(c,'get',return_value=xml):
   rows,_=c.fetch(('rss','test','test'),dt.date(2026,12,12));self.assertEqual(rows[0]['status'],'review');self.assertIn('울산',rows[0]['branches'])

class V43(unittest.TestCase):
 def test_cafe_metadata(self):
  from sources import cafe_date
  u='https://cafe.naver.com/test/123'
  p=f'<link rel="canonical" href="{u}"><meta property="article:published_time" content="2026-12-11T15:00:00Z">'
  self.assertEqual(cafe_date(p,u),'2026-12-12')
  self.assertEqual(cafe_date(p,u.replace('123','456')),'')
  self.assertEqual(cafe_date(p+'<meta property="article:published_time" content="2026-12-10">',u),'')
 def test_cafe_disabled(self):
  with patch.dict('os.environ',{},clear=True):
   c.verify_cafe.cache_clear();self.assertEqual(c.verify_cafe('https://cafe.naver.com/test/123'),'')
 def test_audit(self):
  from audit import audit
  a=c.record('울산 산업단지 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,title='울산 산업단지 준공',url='https://example.com/b')
  r=audit([a,b],{'raw':[a],'items':[a]},dt.date(2026,12,12));self.assertEqual(r['sample_recall'],.5)
 def test_authorized_feed(self):
  with patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'{"busan.com":"https://www.busan.com/approved.xml"}'},clear=True):
   self.assertEqual(c.plan()[-1],('direct','부산일보','https://www.busan.com/approved.xml'))
  with patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'{"busan.com":"https://example.com/feed"}'},clear=True):
   with self.assertRaises(ValueError):c.plan()

class V44(unittest.TestCase):
 def test_actual_headline_patterns(self):
  for t in ['자동차 일반산단 건설공사 가시화','가덕신공항 건설 기본계획 확정','울산시 강동관광단지 개발계획 변경','미포산단 정비 내년 초 착공 차질']:
   self.assertEqual(c.classify(t),'news')
 def test_bad_url(self):
  for u in ['https:///a','https://user:pass@example.com/a']:
   self.assertIsNone(c.record('울산 개발','신문',u,'2026-12-12','news'))
 def test_naver_date_provenance(self):
  import json
  data={'total':1,'items':[{'title':'울산 산업단지 착공','originallink':'https://example.com/a','pubDate':'Sat, 12 Dec 2026 00:00:00 GMT'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()):
   rows,_=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(rows[0]['date_basis'],'naver_provided');self.assertEqual(rows[0]['status'],'review')
 def test_cafe_budget_noise(self):
  import json
  data={'total':1,'items':[{'title':'울산 맛집','link':'https://cafe.naver.com/test/123'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_cafe') as v:
   c.fetch(('cafe','울산','test'),dt.date(2026,12,12));v.assert_not_called()

class V45(unittest.TestCase):
 def test_original_date(self):
  from sources import article_date
  u='https://www.busan.com/article?id=1'
  page=f'<link rel="canonical" href="{u}"><meta property="article:published_time" content="2026-12-11T15:00:00Z">'
  self.assertEqual(article_date(page,u),'2026-12-12')
  self.assertEqual(article_date(page,u.replace('id=1','id=2')),'')
  self.assertEqual(article_date(page+'<meta property="article:published_time" content="2026-12-10">',u),'')
 def test_jsonld_graph(self):
  from sources import article_date
  import json
  u='https://www.busan.com/article?id=1'
  page=f'<link rel="canonical" href="{u}"><script type="application/ld+json">'+json.dumps({'@graph':[{'@type':['NewsArticle'],'url':u,'datePublished':'2026-12-11','dateModified':'2026-12-12'}]})+'</script>'
  self.assertEqual(article_date(page,u),'2026-12-11')
 def test_unverified_no_retention(self):
  day=dt.date(2026,12,12)
  self.assertFalse(c.eligible({'date':'2026-12-12','date_basis':'naver_provided'},day))
 def test_verification_disabled(self):
  with patch.dict('os.environ',{},clear=True),patch.object(c,'build_opener') as op:
   c.verify_news.cache_clear();self.assertEqual(c.verify_news('https://www.busan.com/article?id=1'),'');op.assert_not_called()
 def test_naver_original_date(self):
  import json
  data={'total':1,'items':[{'title':'부산 산업단지 착공','originallink':'https://www.busan.com/article?id=1','pubDate':'Sat, 12 Dec 2026 00:00:00 GMT'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-04'):
   rows,_=c.fetch(('news','부산','test'),dt.date(2026,12,12));self.assertEqual(rows,[])
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-10'):
   rows,_=c.fetch(('news','부산','test'),dt.date(2026,12,12));self.assertEqual(rows[0]['date'],'2026-12-10');self.assertEqual(rows[0]['date_basis'],'original_verified')
 def test_audit_expired_related(self):
  from audit import audit
  a=c.record('울산 산업단지 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,date='2026-12-12',date_basis='naver_provided',url='https://example.com/b',title='울산 산업단지 준공')
  result=audit([b],{'raw':[b],'items':[dict(a,related=[b])]},dt.date(2026,12,12))
  self.assertEqual(result['sample_recall'],0);self.assertEqual(result['sample_visible_rate'],0)
class V46(unittest.TestCase):
 def test_expired_correction_overrides_feed(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  expired=dict(a,date='2026-12-04',date_basis='original_verified')
  for order in ([expired,a],[a,expired]):
   with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','test','test')]),patch.object(c,'fetch',return_value=(order,False)):
    c.OUT.write_text(json.dumps({'raw':[a]}));c.run();self.assertEqual(json.loads(c.OUT.read_text())['raw'],[])
 def test_distinct_urls_preserved(self):
  import tempfile
  from pathlib import Path
  a=c.record('울산 산업단지 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=c.record(a['title'],a['source'],'https://example.com/b',a['date'],'news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'):
   out=c.publish({}, {a['id']:a,b['id']:b},[],None,None,False,dt.date(2026,12,12))
   self.assertEqual(len(out['raw']),2);self.assertEqual(len(out['items']),1);self.assertEqual(len(out['items'][0]['related']),1)
 def test_unknown_branches_not_fuzzy_merged(self):
  a=c.record('산업단지 조성 기본계획 발표','신문','https://example.com/a','2026-12-12','news')
  b=c.record('산업단지 조성 기본계획 발표 예정','신문','https://example.com/b','2026-12-12','news')
  self.assertFalse(c.similar(a,b))
 def test_diagnostics_accepted(self):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산업단지 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,id='undated',date='')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','test','test')]),patch.object(c,'fetch',return_value=([a,b],False)):
   c.run();d=json.loads(c.OUT.read_text())['diagnostics'][0];self.assertEqual(d['accepted'],1);self.assertEqual(d['undated'],1)
 def test_direct_nonstandard_port(self):
  with patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'{"busan.com":"https://www.busan.com:8443/feed"}'},clear=True):
   with self.assertRaises(ValueError):c.plan()
 def test_cafe_port(self):
  from sources import cafe_identity
  self.assertIsNone(cafe_identity('https://cafe.naver.com:8443/test/123'))
 def test_audit_tracking_and_duplicates(self):
  from audit import audit
  a=c.record('울산 산단 착공','경상일보','https://www.example.com/a?id=1&utm_source=x','2026-12-12','news')
  b=dict(a,url='https://example.com/a?id=1',title='다른 제목')
  result=audit([b,b],{'raw':[a],'items':[a]},dt.date(2026,12,12))
  self.assertEqual(result['sample_size'],1);self.assertEqual(result['sample_recall'],1)
class V47(unittest.TestCase):
 def test_tracking_dedup_and_evidence(self):
  a=c.record('울산 산단 착공','경상일보','https://example.com/a?idx=1&utm_source=x','2026-12-10','news')
  b=c.record('울산 산단 착공','경상일보','https://example.com/a?idx=1#top','2026-12-12','news')
  a['date_basis']='original_verified';b['date_basis']='google_feed';b['status']='excluded'
  result=c.normalize_rows([a,b],dt.date(2026,12,12))
  self.assertEqual(len(result),1);r=next(iter(result.values()));self.assertEqual(r['date'],'2026-12-10');self.assertEqual(r['status'],'news')
  self.assertNotEqual(c.canonical_url(a['url']),c.canonical_url('https://example.com/a?idx=2'))
 def test_legacy_tracking_ids(self):
  a=c.record('울산 산단 조성','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,id='legacy',url=a['url']+'?utm_medium=search',first_seen='2026-12-10',branches=['기장'])
  r=list(c.normalize_rows([a,b],dt.date(2026,12,12)).values())[0]
  self.assertEqual(r['first_seen'],'2026-12-10');self.assertEqual(set(r['branches']),{'울산','기장'})
 def test_partial_naver_pages(self):
  import json,tempfile
  from pathlib import Path
  data={'total':200,'items':[{'title':'울산 산업단지 착공','originallink':f'https://www.busan.com/article?id={i}'} for i in range(100)]}
  with tempfile.TemporaryDirectory() as td,patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('news','울산','test')]),patch.object(c,'get',side_effect=[json.dumps(data).encode(),OSError()]),patch.object(c,'verify_news') as v:
   v.return_value='2026-12-12';c.run();out=json.loads(c.OUT.read_text());self.assertEqual(len(out['raw']),100);self.assertIn('partial pages',out['diagnostics'][0]['error'])
 def test_bad_url_port(self):
  self.assertIsNone(c.record('울산 개발','신문','https://[bad/a','2026-12-12','news'))
class V48(unittest.TestCase):
 def test_ambiguous_place(self):
  self.assertEqual(c.branches('연산 성능 개선과 우동 판매'),[])
  self.assertIn('부산동부',c.branches('연산동 공공청사 건립'))
 def test_routine_operations(self):
  self.assertEqual(c.classify('울산 공원 시설 운영 계획'), 'excluded')
  self.assertEqual(c.classify('울산 공원 시설 확장 및 운영 계획'), 'news')
 def test_equal_evidence_deterministic(self):
  a=c.record('울산 산단 조성','경상일보','https://example.com/1','2026-12-12','news')
  b=dict(a,date='2026-12-11')
  self.assertEqual(c.merge_record(a,b),c.merge_record(b,a))
  self.assertEqual(c.merge_record(a,b)['date'],'2026-12-11')
 def test_budget_exhaustion(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','test','q')]),patch.dict('os.environ',{'RADAR_COLLECTION_BUDGET_SECONDS':'0'},clear=True),patch.object(c,'fetch') as f:
   c.run();f.assert_not_called();self.assertEqual(json.loads(c.OUT.read_text())['diagnostics'][0]['error'],'budget exhausted')

class V49(unittest.TestCase):
 def test_fair_jobs(self):
  jobs=[('rss','부산',str(i)) for i in range(20)]+[('rss','울산','1'),('cafe','울주군','1'),('news','울주군','1')]
  out=list(c.fair_jobs(jobs));self.assertCountEqual(out,jobs)
  self.assertEqual(len({(j[0],j[1]) for j in out[:4]}),4)
 def test_coverage(self):
  rows=[dict(kind='rss',scope='부산',error=e,cap=False,accepted=1) for e in [None,'budget exhausted','partial split: TimeoutError','OSError']]
  r=c.coverage_summary(rows)[0];self.assertEqual((r['planned'],r['ok'],r['skipped'],r['partial'],r['failed']),(4,1,1,1,1))
 def test_audit_actual_publication(self):
  from audit import audit
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  r=audit([a],{'raw':[a],'items':[]},dt.date(2026,12,12));self.assertEqual(r['sample_recall'],1);self.assertEqual(r['sample_visible_rate'],0)
 def test_split_preserves_date_evidence(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-10','news');a['date_basis']='original_verified'
  b=dict(a,date='2026-12-12',date_basis='google_feed')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','test','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True)]+[([b],False)]*7):
   c.run();self.assertEqual(json.loads(c.OUT.read_text())['raw'][0]['date'],'2026-12-10')
 def test_budget_during_naver_paging(self):
  import json
  data={'total':200,'items':[{'title':'울산 산업단지 착공','originallink':'https://example.com/a'}]*100}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()) as g,patch.object(c,'verify_news',return_value='2026-12-12'),patch.object(c,'budget_expired',side_effect=[False]*101+[True]):
   with self.assertRaises(c.PartialFetch) as ctx:c.fetch(('news','울산','test'),dt.date(2026,12,12))
   self.assertEqual(len(ctx.exception.rows),100);self.assertEqual(g.call_count,1)

class V50(unittest.TestCase):
 def test_base_queries_before_splits(self):
  import tempfile,json
  from pathlib import Path
  calls=[]
  def fetch(job,day,include_corrections=False):
   calls.append(job[2]);return [],job[2]=='a when:8d'
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','부산','a when:8d'),('rss','울산','b when:8d')]),patch.object(c,'fetch',side_effect=fetch):
   c.run();self.assertCountEqual(calls[:2],['a when:8d','b when:8d']);self.assertEqual(len(calls),9)
 def test_unknown_same_source_not_collapsed(self):
  a=c.record('산업단지 조성 착공','신문','https://example.com/a','2026-12-12','news')
  b=c.record(a['title'],'신문','https://example.com/b','2026-12-12','news')
  self.assertFalse(c.similar(a,b))
 def test_group_scope_preserved(self):
  a=c.record('부산 북항 산업단지 조성 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b',source='신문',branches=['부산중부','울산'],common=True)
  r=c.group([a,b])[0];self.assertEqual(r['member_branches'],['부산중부']);self.assertEqual(set(r['branches']),{'부산중부','울산'});self.assertFalse(r['member_common'])
 def test_ordinary_words_with_city(self):
  self.assertNotIn('부산동부',c.branches('부산 음식점 우동 판매와 연산 기술'))
  self.assertIn('부산동부',c.branches('부산 연산동 공공청사 건립'))
 def test_partial_success_timestamp(self):
  import tempfile,json
  from pathlib import Path
  d=c.now().date().isoformat();a=c.record('울산 산업단지 착공','신문','https://example.com/a',d,'news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('news','울산','a')]),patch.object(c,'fetch',side_effect=c.PartialFetch([a],'timeout')):
   c.run();r=json.loads(c.OUT.read_text());self.assertTrue(r['last_success']);self.assertEqual(len(r['raw']),1)


class V51(unittest.TestCase):
 def test_google_related_links_not_article_evidence(self):
  xml='''<rss><channel><item><title>전국 행사 개최 - 부산일보</title><source>부산일보</source><link>https://example.com/x</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate><description>&lt;ol&gt;&lt;li&gt;&lt;a&gt;울산 산업단지 착공&lt;/a&gt;&lt;/li&gt;&lt;/ol&gt;</description></item></channel></rss>'''
  with patch.object(c,'get',return_value=xml.encode()):
   rows,_=c.fetch(('rss','부산','test'),dt.date(2026,12,12))
  self.assertEqual(rows[0]['status'],'excluded');self.assertEqual(rows[0]['branches'],[])
 def test_external_geography(self):
  for title in ['서울 강서구 재개발 추진','대구 동구 산업단지 착공','인천 송도동 부지 조성']:
   r=c.record(title,'부산일보','https://example.com/x','2026-12-12','news');self.assertEqual(r['status'],'excluded');self.assertEqual(r['branches'],[])
 def test_cross_region_and_unknown(self):
  for title,status in [('서울 기업 울산 공장 증설','news'),('김해공항 터미널 확장','excluded'),('대규모 산업단지 조성 추진','review')]:
   self.assertEqual(c.record(title,'신문','https://example.com/x','2026-12-12','news')['status'],status)
 def test_strict_dates(self):
  for date in ['20261212','2026-W50-6','2026-02-30',None]:self.assertFalse(c.weekly(date,dt.date(2026,12,12)))
 def test_agreement_only_not_rescued_by_local_summary(self):
  self.assertEqual(c.record('서울 기업 투자협약','신문','https://example.com/x','2026-12-12','news','울산 공장 신설')['status'],'excluded')
 def test_local_city_full_name_and_substring(self):
  for title,branch in [('부산광역시 중구 청사 건립','부산남부'),('부산광역시 북구 도로 개설','부산중부'),('해운대구 공공시설 건립','부산동부')]:
   r=c.record(title,'신문','https://example.com/a','2026-12-12','news');self.assertEqual(r['status'],'news');self.assertIn(branch,r['branches'])
 def test_naver_optional_fields_and_missing_total(self):
  import json
  page={'items':[{'title':'울산 공장 증설','originallink':None,'link':'https://example.com/a','description':None}]*100}
  next_page={'items':[{'title':'울산 도로 개설','link':'https://example.com/b'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',side_effect=[json.dumps(page).encode(),json.dumps(next_page).encode()]) as g,patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12))
  self.assertEqual(len(rows),101);self.assertEqual(g.call_count,2);self.assertTrue(cap)

class V52(unittest.TestCase):
 def test_district_query_variants(self):
  with patch.dict('os.environ',{},clear=True):
   jobs=c.plan()
  self.assertEqual(len(jobs),204)
  self.assertTrue(all('"부산 강서구" OR "부산강서구"' in q for k,s,q in jobs if s=='부산 강서구'))
 def test_excluded_scope_not_merged(self):
  a=c.record('울산 공장 증설','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,status='excluded',branches=['기장'],common=True)
  self.assertEqual(c.merge_record(a,b)['branches'],['울산'])
  self.assertFalse(c.merge_record(a,b)['common'])
 def test_invalid_ports_and_control_chars(self):
  for u in ['https://example.com:99999/a','https://example.com:8080/a','https://example.com/a\nb','https://example.com/a b']:
   self.assertIsNone(c.record('울산 공장 증설','신문',u,'2026-12-12','news'))
 def test_cafe_verified_date_basis(self):
  import json
  page={'items':[{'title':'울산 산업단지 조성','link':'https://cafe.naver.com/test/123'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(page).encode()),patch.object(c,'verify_cafe',return_value='2026-12-12'):
   rows,_=c.fetch(('cafe','울산','test'),dt.date(2026,12,12))
  self.assertEqual(rows[0]['date_basis'],'original_verified')
 def test_direct_publisher_identity(self):
  from unittest.mock import MagicMock
  xml='<rss><channel>'+''.join(f'<item><title>울산 산업단지 조성</title><link>{u}</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate></item>' for u in ['https://www.ksilbo.co.kr/a','https://example.com/a'])+'</channel></rss>'
  opener=MagicMock();opener.open.return_value.__enter__.return_value.read.return_value=xml.encode()
  with patch.object(c,'build_opener',return_value=opener):rows,_=c.fetch(('direct','경상일보','https://www.ksilbo.co.kr/rss'),dt.date(2026,12,12))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['source'],'경상일보')

class V53(unittest.TestCase):
 def test_cafe_requires_verified_date(self):
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 조성','카페','https://cafe.naver.com/test/123','2026-12-12','cafe')
  self.assertFalse(c.eligible(a,day))
  self.assertTrue(c.eligible(dict(a,date_basis='original_verified'),day))
  self.assertFalse(c.eligible(dict(a,date_basis='original_verified',date='2026-12-05'),day))
 def test_invalid_original_link_fallback(self):
  import json
  page={'items':[{'title':'울산 공장 증설','originallink':'https://example.com:99999/a','link':'https://example.com/b'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(page).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,_=c.fetch(('news','울산','test'),dt.date(2026,12,12))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['url'],'https://example.com/b')
 def test_distinct_milestones(self):
  a=c.record('울산 자동차 산업단지 조성사업 추진 계획 확정','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,title='울산 자동차 산업단지 조성사업 추진 계획 변경',url='https://example.com/b')
  self.assertFalse(c.similar(a,b))
 def test_group_does_not_borrow_scope(self):
  base=c.record('산업단지 조성 착공','경상일보','https://example.com/z','2026-12-12','news')
  a=dict(base,status='news',branches=['울산'],common=False)
  b=dict(base,status='news',source='연합뉴스',url='https://example.com/y',branches=['울산','기장'],common=True)
  d=dict(base,status='news',source='연합뉴스',url='https://example.com/x',branches=['기장'],common=False)
  groups=c.group([a,b,d]);self.assertEqual(len(groups),2)
 def test_search_expansion(self):
  with patch.dict('os.environ',{},clear=True):jobs=c.plan()
  self.assertEqual(len(jobs),204)
  for term in ('도시재생','관광단지','데이터센터','저류지','변전소','산업단지 후보지'):
   self.assertTrue(any(term in q for k,s,q in jobs if s=='울주군'))

class V54(unittest.TestCase):
 def test_distinct_numeric_project(self):
  a=c.record('울산 산업단지 조성공사 2단계 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,title='울산 산업단지 조성공사 착공',source='울산신문',url='https://example.com/b')
  self.assertFalse(c.similar(a,b))
 def test_same_source_similar_not_merged(self):
  a=c.record('울산 자동차 일반산업단지 조성공사 착공 추진','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,title='울산 자동차 일반산업단지 조성공사 착공 예정',url='https://example.com/b')
  self.assertFalse(c.similar(a,b))
 def test_cafe_nonarticle_fallback(self):
  import json
  page={'items':[{'title':'울산 산업단지 조성','originallink':'https://cafe.naver.com/test','link':'https://cafe.naver.com/test/123'},{'title':'울산 공장 증설','link':'https://cafe.naver.com/test'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(page).encode()),patch.object(c,'verify_cafe',return_value='2026-12-12') as verify:
   rows,_=c.fetch(('cafe','울산','test'),dt.date(2026,12,12))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['url'],'https://cafe.naver.com/test/123');verify.assert_called_once_with(rows[0]['url'])
 def test_empty_rss_channel(self):
  with patch.object(c,'get',return_value=b'<rss><channel/></rss>'):
   with self.assertRaises(ValueError):c.fetch(('rss','울산','test'),dt.date(2026,12,12))
  with patch.object(c,'get',return_value=b'<rss><channel><title>search</title></channel></rss>'):
   self.assertEqual(c.fetch(('rss','울산','test'),dt.date(2026,12,12)),([],False))
 def test_split_empty_retains_warning(self):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산업단지 착공','경상일보','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True)]+[([],False)]*7):
   c.run();out=json.loads(c.OUT.read_text());self.assertTrue(out['diagnostics'][0]['cap']);self.assertTrue(out['diagnostics'][0]['error'].startswith('partial'));self.assertEqual(len(out['raw']),1)
 def test_coverage_empty_and_excluded(self):
  ds=[dict(kind='rss',scope='울산',count=0),dict(kind='rss',scope='울산',count=3,excluded=2),dict(kind='rss',scope='울산',count=0,error='TimeoutError')]
  r=c.coverage_summary(ds)[0];self.assertEqual((r['empty'],r['excluded'],r['failed']),(1,2,1))


class V55FeedTests(unittest.TestCase):
 def test_atom_published_only(self):
  xml='''<feed xmlns="http://www.w3.org/2005/Atom"><title>Test</title><entry><title>울산 산업단지 착공</title><link rel="self" href="https://example.com/feed"/><link href="https://example.com/article"/><published>2026-12-11T16:00:00Z</published><updated>2026-12-13T00:00:00Z</updated></entry><entry><title>울산 산업단지 준공</title><link href="https://example.com/other"/><updated>2026-12-12T00:00:00Z</updated></entry></feed>'''
  with patch.object(c,'get',return_value=xml.encode()):rows,_=c.fetch(('rss','울산','test'),dt.date(2026,12,12))
  self.assertEqual(len(rows),2);self.assertEqual(rows[0]['date'],'2026-12-12');self.assertEqual(rows[0]['url'],'https://example.com/article');self.assertFalse(rows[1]['date'])
 def test_dc_date_not_publication_evidence(self):
  xml='<rss xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><item><title>울산 산업단지 착공</title><link>https://example.com/a</link><dc:date>2026-12-12</dc:date></item></channel></rss>'
  with patch.object(c,'get',return_value=xml.encode()):rows,_=c.fetch(('rss','울산','test'),dt.date(2026,12,12))
  self.assertFalse(rows[0]['date'])
 def test_invalid_feed(self):
  for xml in ('<html/>','<feed xmlns="http://www.w3.org/2005/Atom"/>'):
   with self.assertRaises(ValueError):c.feed_entries(xml)
 def test_permanent_http_not_retried(self):
  from urllib.error import HTTPError
  with patch.object(c,'urlopen',side_effect=HTTPError('https://example.com',403,'Forbidden',{},None)) as f:
   with self.assertRaises(HTTPError):c.get('https://example.com',{})
   self.assertEqual(f.call_count,1)

class V56Tests(unittest.TestCase):
 def test_graph_cafe_dates(self):
  import json
  from sources import cafe_date
  u='https://cafe.naver.com/test/123'
  page=f'<link rel="canonical" href="{u}"><script type="application/ld+json">'+json.dumps({'@graph':[{'@type':['Thing','DiscussionForumPosting'],'mainEntityOfPage':{'@id':u},'datePublished':'2026-12-11T16:00:00Z'},{'@type':'Article','url':'https://cafe.naver.com/test/456','datePublished':'2026-12-01'}]})+'</script>'
  self.assertEqual(cafe_date(page,u),'2026-12-12')
  self.assertEqual(cafe_date(page+'<meta property="article:published_time" content="2026-12-10">',u),'')
 def test_news_bad_type(self):
  from sources import article_date
  u='https://www.busan.com/news/123'
  page=f'<link rel="canonical" href="{u}"><meta property="article:published_time" content="2026-12-12"><script type="application/ld+json">'+ '{"@type":null}'+'</script>'
  self.assertEqual(article_date(page,u),'2026-12-12')
 def test_dtd_blocked(self):
  xml='<!DOCTYPE rss [<!ENTITY a "example">]><rss><channel><title>&a;</title></channel></rss>'
  for x in (xml,xml.encode(),xml.encode('utf-16')):
   with self.assertRaises(ValueError):c.feed_entries(x)
 @patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST))
 def test_invalid_snapshot_rows(self,_clock):
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  rows=[None,[],dict(a,branches=None),dict(a,source=None),dict(a,kind='unknown'),dict(a,date='2026-12-01'),a]
  self.assertEqual(list(c.normalize_rows(rows,dt.date(2026,12,12)).values()),[a])
 def test_date_unverified_diagnostic(self):
  r=c.coverage_summary([dict(kind='cafe',scope='울산',date_unverified=2),dict(kind='cafe',scope='울산',date_unverified=3)])[0]
  self.assertEqual(r['date_unverified'],5)
 @patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST))
 def test_purge_corrupt_snapshot(self,_clock):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)):
   c.OUT.write_text(json.dumps({'raw':[None,dict(a,branches=None),a]}));out=c.purge();self.assertEqual(out['raw'],[a]);self.assertEqual(out['version'],c.SNAPSHOT_VERSION)

class V57Tests(unittest.TestCase):
 def test_retry_recovers(self):
  import tempfile,json
  from pathlib import Path
  from urllib.error import URLError
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=[URLError('temporary'),([a],False)]) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(len(out['raw']),1);self.assertEqual(out['coverage'][0]['recovered'],1);self.assertEqual(out['coverage'][0]['planned'],1)
 def test_retry_exhausted(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=TimeoutError) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(out['coverage'][0]['failed'],1);self.assertEqual(out['coverage'][0]['retried'],1)
 def test_bad_snapshot_preserved(self):
  import tempfile
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'):
   c.OUT.write_text('[]')
   with self.assertRaises(ValueError):c.purge()
   self.assertEqual(c.OUT.read_text(),'[]')

class V58Tests(unittest.TestCase):
 def test_http_retry_policy(self):
  from urllib.error import HTTPError
  for code in (408,429,500,502,503,504):self.assertTrue(c.retryable(c.error_label(HTTPError('https://example.com',code,'error',{},None))))
  for code in (400,401,403,404):self.assertFalse(c.retryable(c.error_label(HTTPError('https://example.com',code,'error',{},None))))
 def test_http_recovery(self):
  import tempfile,json
  from pathlib import Path
  from urllib.error import HTTPError
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=[HTTPError('https://example.com',503,'error',{},None),([],False)]) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(out['diagnostics'][0]['initial_error'],'HTTP 503');self.assertEqual(out['coverage'][0]['recovered'],1)
 def test_http_forbidden_not_retried(self):
  import tempfile,json
  from pathlib import Path
  from urllib.error import HTTPError
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=HTTPError('https://example.com',403,'error',{},None)) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,1);self.assertEqual(out['diagnostics'][0]['error'],'HTTP 403')
 def test_coverage_complete(self):
  d=dict(kind='rss',scope='울산');r=c.coverage_summary([dict(d,cap=True),dict(d,cap=False),dict(d,error='HTTP 503')])[0];self.assertEqual(r['complete'],1);self.assertEqual(r['ok'],2)
 def test_invalid_first_seen(self):
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news');self.assertEqual(list(c.normalize_rows([dict(a,first_seen='2026-02-30')],dt.date(2026,12,12)).values()),[dict(a,first_seen='')])

class V59Tests(unittest.TestCase):
 def test_undated_corroboration(self):
  a=c.record('산단 조성 추진','신문','https://example.com/1','2026-12-12','news');a['date_basis']='google_feed'
  b=c.record('울산 산업단지 조성 추진','신문',a['url'],'','news');b['date_basis']='naver_provided'
  m={a['id']:a};c.enrich_from_undated(m,[b]);self.assertEqual(m[a['id']]['branches'],['울산']);self.assertEqual(m[a['id']]['date'],'2026-12-12');self.assertEqual(m[a['id']]['date_basis'],'google_feed')
  self.assertEqual(c.enrich_from_undated({},[b]),{})
 def test_conflicting_scope_unchanged(self):
  a=c.record('울산 산단 조성','신문','https://example.com/a','2026-12-12','news');b=c.record('기장군 산단 조성','신문',a['url'],'','news');m={a['id']:a};self.assertEqual(c.enrich_from_undated(m,[b])[a['id']]['branches'],['울산'])
 def test_corrupt_diagnostics_purge(self):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산단 조성','신문','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)):
   c.OUT.write_text(json.dumps({'raw':[a],'diagnostics':[None,{'kind':'rss','scope':'울산','query':'test','count':'bad','accepted':None}]}));out=c.purge();self.assertEqual(len(out['raw']),1);self.assertEqual(len(out['diagnostics']),1);self.assertEqual(out['coverage'][0]['accepted'],0)
 def test_future_first_seen(self):
  a=c.record('울산 산단 조성','신문','https://example.com/a','2026-12-12','news');a['first_seen']='2026-12-13';r=list(c.normalize_rows([a],dt.date(2026,12,12)).values())[0];self.assertEqual(r['first_seen'],'');self.assertEqual(r['date'],a['date'])

class V60Tests(unittest.TestCase):
 def test_conflicting_undated_clues_order_independent(self):
  a=c.record('산단 조성 추진','신문','https://example.com/1','2026-12-12','news')
  b=c.record('울산 산단 조성 추진','신문',a['url'],'','news')
  d=c.record('기장군 산단 조성 추진','신문',a['url'],'','news')
  for clues in ([b,d],[d,b]):
   self.assertEqual(c.enrich_from_undated({a['id']:a},clues)[a['id']]['branches'],[])
 def test_feed_original_date_correction(self):
  xml='<rss><channel><item><title>울산 산단 조성</title><source>경상일보</source><link>https://www.ksilbo.co.kr/news/a</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>'
  with patch.object(c,'get',return_value=xml.encode()),patch.object(c,'verify_news',return_value='2026-12-05'):
   rows,_=c.fetch(('rss','울산','test'),dt.date(2026,12,12),include_corrections=True)
   self.assertEqual(rows[0]['date_basis'],'original_verified');self.assertEqual(rows[0]['date'],'2026-12-05')
   self.assertFalse(c.eligible(rows[0],dt.date(2026,12,12)))
 def test_no_redirect_verification(self):
  xml='<rss><channel><item><title>울산 산단 조성</title><source>경상일보</source><link>https://news.google.com/rss/articles/example</link><pubDate>Sat, 12 Dec 2026 00:00:00 GMT</pubDate></item></channel></rss>'
  with patch.object(c,'get',return_value=xml.encode()),patch.object(c,'verify_news') as v:
   rows,_=c.fetch(('rss','울산','test'),dt.date(2026,12,12));v.assert_not_called();self.assertEqual(rows[0]['date_basis'],'google_feed')
 def test_short_page_inconsistent_total(self):
  import json
  data={'total':500,'items':[{'title':'울산 산업단지 조성','originallink':'https://example.com/a'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertTrue(cap);self.assertEqual(len(rows),1)
 @patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST))
 def test_snapshot_field_allowlist(self,_clock):
  a=c.record('울산 산단 조성','신문','https://example.com/a','2026-12-12','news')
  r=list(c.normalize_rows([dict(a,arbitrary={'date':'2026-11-01','title':'old article'})],dt.date(2026,12,12)).values())[0]
  self.assertEqual(r,a)
  d=c.clean_diagnostics([dict(kind='rss',scope='울산',query='test',cap='false',count=2,arbitrary={'title':'old article'})])[0]
  self.assertNotIn('arbitrary',d);self.assertNotIn('cap',d);self.assertEqual(d['count'],2)

class V61Tests(unittest.TestCase):
 def test_purge_bad_feed_config_and_secret(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'invalid'},clear=True),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)):
   a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-05','news')
   c.OUT.write_text(json.dumps({'raw':[a],'diagnostics':[{'kind':'direct','scope':'신문','query':'https://example.com/feed?key=secret'}]}))
   out=c.purge();self.assertEqual(out['raw'],[]);self.assertFalse(out['verification']['direct']);self.assertNotIn('secret',c.OUT.read_text())
 def test_undated_split_remains_capped(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news');b=dict(a,date='')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True)]+[([b],False)]*7):
   c.run();out=json.loads(c.OUT.read_text());self.assertTrue(out['diagnostics'][0]['cap']);self.assertEqual(len(out['raw']),1)
 def test_invalid_total_with_full_page(self):
  import json
  data={'total':0,'items':[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in range(100)]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',side_effect=[json.dumps(data).encode(),b'{"items":[]}']) as f,patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(f.call_count,2);self.assertEqual(len(rows),100);self.assertTrue(cap)
 def test_audit_reason(self):
  from audit import audit
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news');day=dt.date(2026,12,12)
  for row,reason in [(a,'publication_missing'),(dict(a,status='excluded'),'filtered'),(dict(a,date='2026-12-11'),'date_mismatch')]:
   self.assertEqual(audit([a],{'raw':[row],'items':[]},day)['details'][0]['reason'],reason)

class V62Tests(unittest.TestCase):
 def test_invalid_optional_feed_isolated(self):
  with patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'{"busan.com":"https://example.com/secret","ksilbo.co.kr":"https://www.ksilbo.co.kr/rss"}'},clear=True):
   errors=[];jobs=c.plan(errors);self.assertEqual(len(jobs),205);self.assertEqual(errors,[('direct','부산일보','InvalidFeedConfig')]);self.assertTrue(c.direct_configured())
 def test_invalid_config_still_runs(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':'[]'},clear=True),patch.object(c,'fetch',return_value=([],False)):
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(len(out['diagnostics']),253);self.assertFalse(out['verification']['direct']);self.assertEqual(sum(x['error']=='InvalidFeedConfig' for x in out['diagnostics']),1)
 @patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST))
 def test_invalid_nested_branch_does_not_abort(self,_clock):
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news');self.assertEqual(list(c.normalize_rows([dict(a,branches=[{}]),a],dt.date(2026,12,12)).values()),[a])
 def test_false_local_source_label(self):
  a=c.record('울산 산단 착공','경상일보 사칭','https://example.com/a','2026-12-12','news');b=c.record(a['title'],'경상일보','https://example.com/b','2026-12-11','news');self.assertEqual(c.group([a,b])[0]['source'],'경상일보')
 def test_malformed_feed_not_success(self):
  with patch.object(c,'get',return_value=b'<rss><channel><item><title>bad</title></item></channel></rss>'):
   with self.assertRaises(ValueError):c.fetch(('rss','울산','test'),dt.date(2026,12,12))

class V63Tests(unittest.TestCase):
 def test_repeated_page_preserves_first_page(self):
  import json
  data={'total':500,'items':[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in range(100)]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   with self.assertRaises(c.PartialFetch) as e:c.fetch(('news','울산','test'),dt.date(2026,12,12))
   self.assertEqual(len(e.exception.rows),100)
 def test_malformed_naver_page_not_success(self):
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=b'{"items":[null,{}]}'):
   with self.assertRaises(ValueError):c.fetch(('news','울산','test'),dt.date(2026,12,12))
 def test_wrong_xml_root(self):
  with self.assertRaises(ValueError):c.feed_entries(b'<fake><channel><title>bad</title></channel></fake>')
 def test_url_nonstring_and_backslash(self):
  self.assertEqual(c.canonical_url(None),'');self.assertEqual(c.canonical_url('https://example.com/a'+chr(92)+'b'),'')
 def test_mixed_split_undated_is_unresolved(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news');b=dict(a,date='')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True),([b],False)]+[([a],False)]*6):
   c.run();out=json.loads(c.OUT.read_text());self.assertTrue(out['diagnostics'][0]['cap']);self.assertEqual(len(out['raw']),1)

class V64Tests(unittest.TestCase):
 def test_bad_urls(self):
  for u in ('https://[broken','https://example.com:bad/a','https://example.com:99999/a'):
   self.assertEqual(c.canonical_url(u),'')
 def test_early_stage(self):
  self.assertEqual(c.classify('울산 복합개발 구상 검토'),'news')
  self.assertTrue(any('후보지' in t for t in c.TOPICS))
 def test_audit_invalid_rows(self):
  from audit import audit
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  r=audit([a,dict(a,url='https://[bad'),{}],{'raw':[None,a],'items':[None,dict(a,related=[None,{}])]},dt.date(2026,12,12))
  self.assertEqual(r['invalid_references'],2);self.assertEqual(r['sample_visible_rate'],1)

class V65Tests(unittest.TestCase):
 def test_domain_corroboration(self):
  a=c.record('울산 산단 착공','경상일보','https://www.ksilbo.co.kr/news/a','2026-12-10','news')
  b=dict(a,url='https://example.com/b',date='2026-12-12')
  self.assertEqual(c.group([b,a])[0]['url'],a['url'])
 def test_conflicting_known_publisher(self):
  a=c.record('울산 산단 착공','경상일보','https://busan.com/a','2026-12-12','news')
  self.assertEqual(c.publisher_priority(a),0)
 def test_latest_group_order(self):
  a=c.record('울산 산단 착공','경상일보','https://ksilbo.co.kr/a','2026-12-09','news')
  b=dict(a,source='신문',url='https://example.com/b',date='2026-12-12')
  d=dict(a,title='울산 산단 준공',url='https://example.com/d',date='2026-12-11')
  self.assertEqual(c.group([a,b,d])[0]['url'],a['url'])
 def test_expired_verified_blocks_weaker_date(self):
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  a['date_basis']='google_feed'; b=dict(a,date='2026-12-05',date_basis='original_verified')
  self.assertEqual(c.normalize_rows([a,b],day),{})
  self.assertEqual(c.normalize_rows([b,a],day),{})
 def test_early_milestone_separation(self):
  a=c.record('울산 자동차 산업단지 복합개발 후보지 검토','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,title='울산 자동차 산업단지 복합개발 후보지 선정',source='다른신문')
  self.assertFalse(c.similar(a,b))

class V66Tests(unittest.TestCase):
 def test_split_partial_preserves_rows(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,id='b',url='https://example.com/b',title='울산 산단 준공')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True),c.PartialFetch([b],'TimeoutError')]+[([],False)]*6):
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(len(out['raw']),2);self.assertTrue(out['diagnostics'][0]['cap'])
 def test_split_mixed_dated_and_undated(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,date='')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[([a],True),([a,b],False)]+[([],False)]*6):
   c.run();out=json.loads(c.OUT.read_text());self.assertTrue(out['diagnostics'][0]['cap']);self.assertEqual(len(out['raw']),1)
 def test_audit_invalid_date(self):
  from audit import audit
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  r=audit([dict(a,date='2026-02-30'),dict(a,date='2026-12-01'),a],{'raw':[a],'items':[a]},dt.date(2026,12,12))
  self.assertEqual(r['invalid_references'],1);self.assertEqual(r['sample_size'],1)
 def test_short_reported_total_full_page(self):
  import json
  data={'total':50,'items':[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in range(100)]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(len(rows),100);self.assertTrue(cap)

class V67Tests(unittest.TestCase):
 def test_default_port_identity(self):
  self.assertEqual(c.canonical_url('https://example.com:443/a'),c.canonical_url('https://example.com/a'))
  self.assertEqual(c.canonical_url('http://example.com:80'), 'http://example.com/')
 def test_undated_coverage(self):
  r=c.coverage_summary([dict(kind='rss',scope='울산',date_unverified=1)])[0]
  self.assertEqual(r['complete'],0);self.assertEqual(r['ok'],1)
 def test_audit_corrupt_container(self):
  from audit import audit
  self.assertEqual(audit([],{'raw':None,'items':{}},dt.date(2026,12,12))['sample_size'],0)
 def test_audit_excluded_head(self):
  from audit import audit
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b',status='excluded')
  self.assertEqual(audit([a],{'raw':[a,b],'items':[dict(b,related=[a])]},dt.date(2026,12,12))['visible'],1)
 def test_ambiguous_local_aliases(self):
  self.assertNotIn('울산',c.branches('매곡 관련 일반 안내'))
  self.assertIn('울산',c.branches('매곡동 산업단지 조성'))

class V68Tests(unittest.TestCase):
 def test_mixed_invalid_rss(self):
  blob=b'<rss><channel><title>feed</title><item><title>test</title><link>https://example.com/a</link></item><item><title>bad</title></item></channel></rss>'
  with patch.object(c,'get',return_value=blob):
   rows,cap=c.fetch(('rss','울산','test'),dt.date(2026,12,12));self.assertEqual(len(rows),1);self.assertTrue(cap)
 def test_mixed_invalid_naver(self):
  import json
  data={'total':2,'items':[{'title':'울산 산단 착공','originallink':'https://example.com/a'},None]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(len(rows),1);self.assertTrue(cap)
 def test_invalid_total(self):
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=b'{"total":-1,"items":[]}'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(rows,[]);self.assertTrue(cap)
 def test_common_scope_repair(self):
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  a.update(branches=[],common=False)
  self.assertTrue(next(iter(c.normalize_rows([a],dt.date(2026,12,12)).values()))['common'])

class V69Tests(unittest.TestCase):
 def test_short_page_underreported(self):
  import json
  data={'total':0,'items':[{'title':'울산 산단 착공','originallink':'https://example.com/a'}]}
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=json.dumps(data).encode()),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12));self.assertEqual(len(rows),1);self.assertTrue(cap)
 def test_invalid_date_basis(self):
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  self.assertEqual(c.normalize_rows([dict(a,date_basis=['invalid'])],dt.date(2026,12,12)),{})
  self.assertEqual(len(c.normalize_rows([dict(a,date_basis='google_feed')],dt.date(2026,12,12))),1)
 def test_host_validation(self):
  for u in ('https://bad%20host.com/a','https://-bad.com/a','https://foo..com/a'):
   self.assertEqual(c.canonical_url(u),'')
  self.assertEqual(c.canonical_url('https://example.com./a'),'https://example.com/a')
 def test_bad_diagnostic(self):
  row=c.coverage_summary([dict(kind='rss',scope='울산',error=42)])[0]
  self.assertEqual(row['failed'],1);self.assertEqual(row['complete'],0)

class V70Tests(unittest.TestCase):
 def test_empty_page_before_reported_total(self):
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',return_value=b'{"total":100,"items":[]}'):
   with self.assertRaisesRegex(ValueError,'empty page'):c.fetch(('news','울산','test'),dt.date(2026,12,12))
 def test_partial_filter_preserves_corrections(self):
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-01','news')
  b=dict(a,date_basis='original_verified')
  self.assertEqual(c.filter_fetch_rows([a,b],dt.date(2026,12,12),True),[b])
 def test_cap_is_not_normal_empty(self):
  r=c.coverage_summary([dict(kind='rss',scope='울산',count=0,cap=True)])[0]
  self.assertEqual(r['empty'],0)
 def test_eligibility_rejects_unknown_basis(self):
  self.assertFalse(c.eligible(dict(date='2026-12-12',kind='news',date_basis='unknown'),dt.date(2026,12,12)))

class V71Tests(unittest.TestCase):
 def test_invalid_unicode_url(self):
  self.assertEqual(c.canonical_url('https://example.com/\ud800'),'')
  self.assertEqual(c.canonical_url('https://example.com/?q=\ud800'),'')
 def test_audit_nonobject(self):
  from audit import audit
  self.assertEqual(audit([],None,dt.date(2026,12,12))['sample_size'],0)
 def test_publication_loss_label(self):
  from audit import audit
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  result=audit([a],{'raw':[a],'items':[]},dt.date(2026,12,12))
  self.assertEqual(result['details'][0]['result'],'publication_missing')
  self.assertEqual(result['retrieved'],1)
  self.assertEqual(result['filtered'],0)
 def test_reordered_page(self):
  import json
  entries=[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in range(100)]
  second=[dict(x,description='changed') for x in reversed(entries)]
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',side_effect=[json.dumps({'total':200,'items':entries}).encode(),json.dumps({'total':200,'items':second}).encode()]),patch.object(c,'verify_news',return_value='2026-12-12'):
   with self.assertRaises(c.PartialFetch) as err:c.fetch(('news','울산','test'),dt.date(2026,12,12))
   self.assertEqual(len(err.exception.rows),100)

class V72Tests(unittest.TestCase):
 def test_invalid_verified_dates_do_not_expire(self):
  day=dt.date(2026,12,12)
  for value in ('', '2026-02-30','2026-12-13',None,'20261201'):
   self.assertFalse(c.expired_verified(dict(date_basis='original_verified',date=value),day))
  self.assertTrue(c.expired_verified(dict(date_basis='original_verified',date='2026-12-05'),day))
 def test_partial_base_can_split(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  b=c.record('울산 산단 토지보상','신문','https://example.com/b','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[c.PartialFetch([a],'TimeoutError'),([b],False)]+[([],False)]*6) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,8);self.assertEqual(len(out['raw']),2);self.assertFalse(out['diagnostics'][0]['cap'])
 def test_partial_base_empty_split_not_recovered(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test when:8d')]),patch.object(c,'fetch',side_effect=[c.PartialFetch([],'TimeoutError')]+[([],False)]*7):
   c.run();out=json.loads(c.OUT.read_text());self.assertTrue(out['diagnostics'][0]['cap']);self.assertTrue(out['diagnostics'][0]['error']);self.assertIsNone(out['last_success'])
 def test_future_correction_preserves_article(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','울산','test')]),patch.object(c,'fetch',return_value=([dict(a,date='2026-12-13',date_basis='original_verified'),dict(a,date='',date_basis='original_verified')],False)):
   c.OUT.write_text(json.dumps(dict(raw=[a])));c.run();self.assertEqual(len(json.loads(c.OUT.read_text())['raw']),1)

class V73Tests(unittest.TestCase):
 def test_publication_guard(self):
  import tempfile,json
  from pathlib import Path
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'):
   payload=c.publish({}, {a['id']:a}, [], None,None,False,day)
   self.assertTrue(c.validate_snapshot(payload,day))
   previous=c.OUT.read_bytes()
   with patch.object(c,'validate_snapshot',side_effect=ValueError('bad publication')):
    with self.assertRaises(ValueError):c.publish({}, {}, [],None,None,False,day)
   self.assertEqual(c.OUT.read_bytes(),previous)
   for bad in (dict(payload,items=[]),dict(payload,raw=payload['raw']*2),dict(payload,retention_date='2026-12-11'),dict(payload,coverage=[{}])):
    with self.assertRaises(ValueError):c.validate_snapshot(bad,day)

class V74Tests(unittest.TestCase):
 def test_file_gate(self):
  import tempfile,json
  from pathlib import Path
  day=dt.datetime(2026,12,12,tzinfo=c.KST)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day):
   payload=c.publish({}, {}, [],None,None,False,day.date())
   self.assertTrue(c.validate_file())
   for bad in (dict(payload,version=73),dict(payload,retention_date='2026-12-11')):
    c.OUT.write_text(json.dumps(bad))
    with self.assertRaises(ValueError):c.validate_file()
 def test_direct_feed_privacy(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,12)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'):
   payload=c.publish({}, {}, [dict(kind='direct',scope='test',query='https://example.com/?token=secret')],None,None,False,day)
   self.assertNotIn('secret',c.OUT.read_text())
   payload['diagnostics'][0]['query']='https://example.com/?token=secret'
   with self.assertRaises(ValueError):c.validate_snapshot(payload,day)
 def test_serialized_validation_preserves_old(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,12)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'):
   c.publish({}, {}, [],None,None,False,day);previous=c.OUT.read_bytes()
   with patch.object(c,'validate_snapshot',side_effect=[True,ValueError('serialization check')]):
    with self.assertRaises(ValueError):c.publish({}, {}, [],None,None,False,day)
   self.assertEqual(c.OUT.read_bytes(),previous)
   self.assertFalse(c.OUT.with_suffix('.tmp').exists())

class V75Tests(unittest.TestCase):
 @patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST))
 def test_midnight_preparation_keeps_local_new_articles(self,_clock):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','신문','https://example.com/a','2026-12-06','news')
  b=c.record('울산 산단 준공','신문','https://example.com/b','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,13,tzinfo=c.KST)),patch.object(c,'prior',side_effect=AssertionError('must not refetch')):
   c.publish({}, {a['id']:a,b['id']:b}, [],None,None,False,day)
   self.assertTrue(c.prepare_deployment())
   self.assertEqual(json.loads(c.OUT.read_text())['raw'],[b])
 def test_preparation_rejects_corrupt_old_snapshot(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,12)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,13,tzinfo=c.KST)):
   payload=c.publish({}, {}, [],None,None,False,day)
   payload['coverage']=[{}];c.OUT.write_text(json.dumps(payload));before=c.OUT.read_bytes()
   with self.assertRaises(ValueError):c.prepare_deployment()
   self.assertEqual(c.OUT.read_bytes(),before)
 def test_preparation_rejects_future_snapshot(self):
  import tempfile
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)):
   c.publish({}, {}, [],None,None,False,dt.date(2026,12,13))
   with self.assertRaises(ValueError):c.prepare_deployment()

class V76Tests(unittest.TestCase):
 def test_singleflight_same_url(self):
  from concurrent.futures import ThreadPoolExecutor
  from threading import Barrier, Lock
  import time
  calls=[];lock=Lock();barrier=Barrier(6)
  @c.singleflight_cache
  def verify(url):
   with lock:calls.append(url)
   time.sleep(.03);return '2026-12-12'
  def worker(i):
   barrier.wait();return verify('https://example.com/a')
  with ThreadPoolExecutor(max_workers=6) as pool:
   self.assertEqual(list(pool.map(worker,range(6))),['2026-12-12']*6)
  self.assertEqual(len(calls),1)
  verify.cache_clear();verify('https://example.com/a');self.assertEqual(len(calls),2)
 def test_singleflight_distinct_urls(self):
  from concurrent.futures import ThreadPoolExecutor
  from threading import Barrier
  barrier=Barrier(2)
  @c.singleflight_cache
  def verify(url):barrier.wait(timeout=2);return url
  with ThreadPoolExecutor(max_workers=2) as pool:
   self.assertEqual(list(pool.map(verify,['a','b'])),['a','b'])

class V77Tests(unittest.TestCase):
 def test_waiter_deadline(self):
  from threading import Event
  from concurrent.futures import ThreadPoolExecutor
  import time
  entered=Event();release=Event()
  @c.singleflight_cache
  def verify(url):
   entered.set();release.wait(2);return 'verified'
  def follower():
   c._context.deadline=time.monotonic()+.03
   try:return verify('same')
   finally:del c._context.deadline
  with ThreadPoolExecutor(max_workers=2) as pool:
   leader=pool.submit(verify,'same')
   try:
    self.assertTrue(entered.wait(1))
    self.assertEqual(pool.submit(follower).result(timeout=1),'')
   finally:release.set()
   self.assertEqual(leader.result(timeout=1),'verified')
  self.assertEqual(verify('same'),'verified')
 def test_timeout_respects_remaining_budget(self):
  with patch.object(c,'budget_remaining',return_value=.25):
   self.assertEqual(c.request_timeout(15),.25)
  with patch.object(c,'budget_remaining',return_value=0):
   with self.assertRaises(TimeoutError):c.request_timeout(8)
 def test_get_uses_remaining_timeout(self):
  from unittest.mock import MagicMock
  response=MagicMock();response.__enter__.return_value.read.return_value=b'ok'
  with patch.object(c,'budget_remaining',return_value=.5),patch.object(c,'urlopen',return_value=response) as opener:
   self.assertEqual(c.get('https://example.com',{}),b'ok')
   self.assertEqual(opener.call_args.kwargs['timeout'],.5)

class V78Tests(unittest.TestCase):
 def test_direct_timeout(self):
  from unittest.mock import MagicMock
  response=MagicMock();response.__enter__.return_value.read.return_value=b'<rss><channel><title>test</title></channel></rss>'
  opener=MagicMock();opener.open.return_value=response
  with patch.object(c,'budget_remaining',return_value=.3),patch.object(c,'build_opener',return_value=opener):
   c.fetch(('direct','울산신문','https://www.ulsanpress.net/rss'),c.now().date())
   self.assertEqual(opener.open.call_args.kwargs['timeout'],.3)
 def test_feed_budget_partial(self):
  entries=[('부산 개발사업 착공','https://example.com/a','Sat, 12 Dec 2026 00:00:00 GMT','언론',''),('부산 개발사업','https://example.com/b','Sat, 12 Dec 2026 00:00:00 GMT','언론','')]
  with patch.object(c,'get',return_value=b''),patch.object(c,'feed_entries',return_value=entries),patch.object(c,'budget_expired',side_effect=[False,True]):
   with self.assertRaises(c.PartialFetch) as err:c.fetch(('rss','부산','개발'),c.now().date())
   self.assertEqual(len(err.exception.rows),1)

class V79Tests(unittest.TestCase):
 def test_probe_redacts_query(self):
  import probe
  with patch.object(c,'fetch',return_value=([],False)):
   result=probe.probe(('direct','울산신문','https://example.com/?secret=private'))
  self.assertTrue(result['response_ok']);self.assertNotIn('private',str(result))
 def test_probe_reports_failure(self):
  import probe
  with patch.object(c,'fetch',side_effect=TimeoutError('private')):
   result=probe.probe(('rss','부산','query'))
  self.assertFalse(result['response_ok']);self.assertEqual(result['error'],'TimeoutError')

class V80Tests(unittest.TestCase):
 def test_probe_distinguishes_undated(self):
  import probe
  with patch.object(c,'fetch',return_value=([{'date':'','status':'review'}],False)):
   result=probe.probe(('rss','부산','query'))
  self.assertTrue(result['response_ok']);self.assertFalse(result['complete']);self.assertEqual(result['undated'],1)
 def test_probe_cap_not_complete(self):
  import probe
  with patch.object(c,'fetch',return_value=([],True)):
   self.assertFalse(probe.probe(('rss','부산','query'))['complete'])

class V81Tests(unittest.TestCase):
 def test_obsolete_discovery_setting_has_no_effect(self):
  with patch.dict('os.environ',{'RADAR_OFFICIAL_DISCOVERY':'1'},clear=True):
   self.assertEqual(len(c.plan()),204)
 def test_notice_relevance(self):
  for title in ('부산 도시계획시설 실시계획 고시','울산 도로구역 결정 고시','부산 공익사업 보상계획 열람공고'):
   self.assertEqual(c.classify(title),'news')
 def test_official_discovery_disabled(self):
  with patch.dict('os.environ',{'RADAR_OFFICIAL_DISCOVERY':'0'},clear=True):
   self.assertEqual(len(c.plan()),204)

class V82Tests(unittest.TestCase):
 def test_bracketed_notice_numbers(self):
  a=c.record('[고시 제2026-10호] 울산 산업단지 조성 고시','울산시','https://example.com/a','2026-12-12','news')
  b=dict(a,title='[고시 제2026-11호] 울산 산업단지 조성 고시',url='https://example.com/b')
  self.assertFalse(c.similar(a,b))
  self.assertFalse(c.similar(a,dict(b,title='울산 산업단지 조성 고시')))
  self.assertTrue(c.similar(a,dict(a,url='https://example.com/c')))
 def test_notice_issuer_distinction(self):
  a=c.record('[공고 제2026-10호] 울산 산업단지 조성 공고','울산시','https://example.com/a','2026-12-12','news')
  self.assertFalse(c.similar(a,dict(a,source='울주군')))
 def test_notice_stage_distinction(self):
  a=c.record('울산 산업단지 조성 고시','울산시','https://example.com/a','2026-12-12','news')
  self.assertFalse(c.similar(a,dict(a,title='울산 산업단지 조성 공고',source='울주군')))
 def test_probe_unverified_provider_date(self):
  import probe
  with patch.object(probe,'naver_connection',return_value={'status':'authenticated','returned':1}) as connection,patch.object(c,'fetch') as fetch:
   result=probe.probe(('news','울산','개발'))
  self.assertFalse(result['complete']);self.assertEqual(result['dated'],0);self.assertTrue(result['connection_only']);fetch.assert_not_called();connection.assert_called_once()

class NewsOnlyTests(unittest.TestCase):
 def test_retired_source_migration_keeps_news_reports(self):
  day=dt.date(2026,12,12)
  news=c.record('울산 산업단지 조성 고시 보도','경상일보','https://www.ksilbo.co.kr/a','2026-12-12','news')
  old=dict(news,source='울산광역시 고시',url='https://www.ulsan.go.kr/a')
  relay=dict(news,source='토지이음 고시',url='https://news.google.com/rss/articles/a')
  self.assertEqual(len(c.normalize_rows([news,old,relay],day)),1)
  diag=[dict(kind='rss',scope='부산 공식고시 검색',query='old'),dict(kind='rss',scope='부산일보',query='news')]
  self.assertEqual([d['scope'] for d in c.clean_diagnostics(diag)],['부산일보'])

 def test_non_newspaper_feeds_rejected(self):
  with patch.dict('os.environ',{'RADAR_AUTHORIZED_FEEDS':json.dumps({'busan.go.kr':'https://www.busan.go.kr/feed','eum.go.kr':'https://www.eum.go.kr/feed','busan.com':'https://www.busan.com/feed'})},clear=True):
   errors=[];jobs=c.plan(errors)
  self.assertEqual(len(jobs),205);self.assertEqual(len(errors),2)
  self.assertIn(('direct','부산일보','https://www.busan.com/feed'),jobs)
 def test_direct_https_required(self):
  entries=[('부산 산업단지 조성','http://www.busan.com/a','Sat, 12 Dec 2026 00:00:00 GMT','',''),('부산 산업단지 조성','https://www.busan.com/b','Sat, 12 Dec 2026 00:00:00 GMT','','')]
  with patch.object(c,'build_opener'),patch.object(c,'feed_entries',return_value=entries):
   rows,cap=c.fetch(('direct','부산일보','https://www.busan.com/feed'),dt.date(2026,12,12))
  self.assertEqual(len(rows),1);self.assertTrue(cap)
 def test_direct_nonstandard_port_rejected(self):
  entries=[('부산 산업단지 조성','https://www.busan.com:8443/a','Sat, 12 Dec 2026 00:00:00 GMT','',''),('부산 산업단지 조성','https://www.busan.com/b','Sat, 12 Dec 2026 00:00:00 GMT','','')]
  with patch.object(c,'build_opener'),patch.object(c,'feed_entries',return_value=entries):
   rows,cap=c.fetch(('direct','부산일보','https://www.busan.com/feed'),dt.date(2026,12,12))
  self.assertEqual(len(rows),1);self.assertTrue(cap)
 def test_notice_number_spacing(self):
  self.assertEqual(c.notice_numbers('고시 번호: 제2026-10호'),frozenset({('2026',10)}))
class V86Tests(unittest.TestCase):
 def test_audit_by_source(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','신문A','https://example.com/a','2026-12-12','news')
  b=c.record('울산 산단 준공','신문B','https://example.com/b','2026-12-12','news')
  result=audit([a,b,dict(b,date='2026-12-01')],{'raw':[a],'items':[a]},day)
  self.assertEqual(result['by_source']['신문A']['sample_visible_rate'],1)
  self.assertEqual(result['by_source']['신문B']['sample_recall'],0)
  self.assertEqual(result['outside_window'],1)
class V87Tests(unittest.TestCase):
 def test_page_identity_tracking_and_invalid_origin(self):
  a=[{'originallink':'https://example.com/a?utm_source=x'},{'originallink':'bad','link':'https://example.com/b'}]
  b=[{'link':'https://example.com/b?fbclid=abc'},{'link':'https://example.com/a'},{'link':'https://example.com/a'},None]
  self.assertEqual(c.search_page_identity(a,'news'),c.search_page_identity(b,'news'))
 def test_cafe_page_identity_mobile(self):
  a=[{'link':'https://cafe.naver.com/test/123'}]
  b=[{'link':'https://m.cafe.naver.com/test/123?utm_source=x'}]
  self.assertEqual(c.search_page_identity(a,'cafe'),c.search_page_identity(b,'cafe'))
 def test_page_identity_distinct_articles(self):
  self.assertNotEqual(c.search_page_identity([{'link':'https://example.com/a'}],'news'),c.search_page_identity([{'link':'https://example.com/b'}],'news'))
class V88Tests(unittest.TestCase):
 def test_overlapping_pages_warn_and_keep_new_articles(self):
  def page(ids):return json.dumps({'total':150,'items':[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in ids]}).encode()
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',side_effect=[page(range(100)),page(range(75,125))]),patch.object(c,'verify_news',return_value='2026-12-12'):
   rows,cap=c.fetch(('news','울산','test'),dt.date(2026,12,12))
  self.assertTrue(cap);self.assertEqual(len({r['url'] for r in rows}),125)
 def test_subset_page_is_partial_failure(self):
  def page(ids):return json.dumps({'total':150,'items':[{'title':'울산 산단 착공','originallink':f'https://example.com/{i}'} for i in ids]}).encode()
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'mock','NAVER_CLIENT_SECRET':'mock'},clear=True),patch.object(c,'get',side_effect=[page(range(100)),page(range(50))]),patch.object(c,'verify_news',return_value='2026-12-12'):
   with self.assertRaises(c.PartialFetch) as e:c.fetch(('news','울산','test'),dt.date(2026,12,12))
  self.assertEqual(len(e.exception.rows),100)
 def test_audit_cafe_mobile_desktop_identity(self):
  from audit import audit,urlkey
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','개발카페','https://cafe.naver.com/test/123','2026-12-12','cafe');a['date_basis']='original_verified';a=c.apply_precision(a)
  b=dict(a,url='https://m.cafe.naver.com/test/123',title='다른 검색 제목')
  result=audit([a,b],{'raw':[a],'items':[a]},day)
  self.assertEqual(result['sample_size'],1);self.assertEqual(result['visible'],1)
  self.assertEqual(audit([b],{'raw':[a],'items':[a]},day)['visible'],1)
  self.assertNotEqual(urlkey(a['url']),urlkey('https://cafe.naver.com/test/124'))
class V89Tests(unittest.TestCase):
 def test_audit_distinct_original_urls_same_title(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b')
  self.assertEqual(audit([a,b],{'raw':[a],'items':[a]},day)['visible'],1)
 def test_audit_relay_title_fallback(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://news.google.com/rss/articles/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b')
  r=audit([b],{'raw':[a],'items':[a]},day)
  self.assertEqual(r['visible'],1);self.assertEqual(r['details'][0]['match_basis'],'title_relay')
 def test_audit_cafe_distinct_posts_same_title(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','개발카페','https://cafe.naver.com/test/123','2026-12-12','cafe');a['date_basis']='original_verified';a['status']='news'
  b=dict(a,url='https://cafe.naver.com/test/124')
  self.assertEqual(audit([a,b],{'raw':[a],'items':[a]},day)['visible'],1)
 def test_probe_counts_unique_valid_records(self):
  import probe
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  with patch.object(c,'now',return_value=dt.datetime(2026,12,12,12,tzinfo=c.KST)),patch.object(c,'fetch',return_value=([a,dict(a,url='https://example.com/a?utm_source=x')],False)):
   self.assertEqual(probe.probe(('rss','울산','test'))['dated'],1)
class V90Tests(unittest.TestCase):
 def test_one_relay_cannot_match_two_originals(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://news.google.com/rss/articles/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b');d=dict(a,url='https://example.com/d')
  r=audit([b,d],{'raw':[a],'items':[a]},day)
  self.assertEqual(r['retrieved'],0);self.assertEqual(r['title_relay_visible'],0)
 def test_two_relays_cannot_match_one_original(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://news.google.com/rss/articles/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b');d=dict(a,url='https://news.google.com/rss/articles/d')
  self.assertEqual(audit([b],{'raw':[a,d],'items':[a,d]},day)['retrieved'],0)
 def test_exact_and_estimated_counts(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://news.google.com/rss/articles/a','2026-12-12','news')
  b=dict(a,url='https://example.com/b')
  d=c.record('울산 산단 부지 조성','경상일보','https://example.com/d','2026-12-12','news')
  r=audit([b,d],{'raw':[a,d],'items':[a,d]},day)
  self.assertEqual(r['url_visible'],1);self.assertEqual(r['title_relay_visible'],1)
  self.assertEqual(r['by_source']['경상일보']['url_retrieved'],1)
 def test_empty_confidence_counts(self):
  from audit import audit
  r=audit([],{},dt.date(2026,12,12));self.assertEqual(r['url_retrieved'],0);self.assertIsNone(r['sample_recall'])
class V91Tests(unittest.TestCase):
 def test_visible_without_raw_not_retrieved(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  r=audit([a],{'raw':[],'items':[a]},day)
  self.assertEqual((r['retrieved'],r['visible'],r['visible_without_raw']),(0,1,1))
  self.assertEqual(r['by_source']['경상일보']['retrieved'],0)
 def test_raw_exact_visible_relay_separate(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,url='https://news.google.com/rss/articles/a')
  r=audit([a],{'raw':[a],'items':[b]},day)
  self.assertEqual((r['url_retrieved'],r['title_relay_visible'],r['url_visible']),(1,1,0))
 def test_raw_relay_visible_exact_separate(self):
  from audit import audit
  day=dt.date(2026,12,12)
  a=c.record('울산 산단 착공','경상일보','https://example.com/a','2026-12-12','news')
  b=dict(a,url='https://news.google.com/rss/articles/a')
  r=audit([a],{'raw':[b],'items':[a]},day)
  self.assertEqual((r['title_relay_retrieved'],r['url_visible'],r['url_retrieved']),(1,1,0))
class V92Tests(unittest.TestCase):
 def test_probe_all_newspaper_topics(self):
  import probe
  with patch.dict('os.environ',{},clear=True): jobs=probe.select_jobs(c.plan())
  self.assertEqual(len(jobs),36)
  for source in c.MEDIA.values():self.assertEqual(sum(j[1]==source for j in jobs),6)
 def test_probe_both_providers_all_branches(self):
  import probe
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'test','NAVER_CLIENT_SECRET':'test'},clear=True):jobs=probe.select_jobs(c.plan())
  self.assertEqual(len(jobs),46)
  for kind in ('news','cafe'):
   for ds in c.DISTRICTS.values():self.assertEqual(sum(j[0]==kind and j[1] in ds for j in jobs),1)
 def test_probe_summary_distinguishes_empty_partial_failure(self):
  import probe
  base=dict(kind='rss',scope='부산일보',response_ok=True,error=None,complete=True,returned_candidates=0)
  rows=[base,dict(base,response_ok=False,error='partial',complete=False,returned_candidates=2),dict(base,response_ok=False,error='URLError',complete=False)]
  self.assertEqual(probe.summarize(rows),[dict(kind='rss',scope='부산일보',attempted=3,responded=1,partial=1,failed=1,complete=1,empty=1)])
class V93Tests(unittest.TestCase):
 def test_wrapped_network_errors(self):
  import socket,ssl
  from urllib.error import URLError
  for reason,label,retry in [(socket.gaierror(socket.EAI_AGAIN,'private'),'DNS temporary',True),(socket.gaierror(socket.EAI_NONAME,'private'),'DNS failure',False),(ssl.SSLCertVerificationError('private'),'TLS certificate failure',False),(TimeoutError('private'),'TimeoutError',True),(ConnectionRefusedError('private'),'ConnectionRefusedError',True)]:
   self.assertEqual(c.error_label(URLError(reason)),label)
   self.assertEqual(c.retryable(label),retry)
 def test_permanent_dns_not_retried(self):
  import socket
  from urllib.error import URLError
  with patch.object(c,'urlopen',side_effect=URLError(socket.gaierror(socket.EAI_NONAME,'private'))) as f:
   with self.assertRaises(URLError):c.get('https://example.com',{})
   self.assertEqual(f.call_count,1)
 def test_probe_error_summary(self):
  import probe
  self.assertEqual(probe.error_counts([{'error':'partial','partial_cause':'HTTP 429'},{'error':'DNS failure'},{'error':'DNS failure'},{'error':None}]),{'partial: HTTP 429':1,'DNS failure':2})
class V94Tests(unittest.TestCase):
 def test_retry_after_formats(self):
  self.assertEqual(c.retry_after_seconds('120'),120)
  self.assertEqual(c.retry_after_seconds('Thu, 01 Jan 1970 00:00:00 GMT'),0)
  for value in (None,'bad','-1','1.5'):self.assertIsNone(c.retry_after_seconds(value))
 def test_long_cooldown_shared_by_host(self):
  from urllib.error import HTTPError
  with patch.object(c,'_cooldowns',{}),patch.object(c,'urlopen',side_effect=HTTPError('https://example.com/news',429,'limit',{'Retry-After':'120'},None)) as opener:
   for path in ('news','cafe'):
    with self.assertRaises(c.ProviderCooldown):c.get('https://example.com/'+path,{})
   self.assertEqual(opener.call_count,1)
   self.assertFalse(c.retryable('ProviderCooldown'))
 def test_cooldown_does_not_block_other_host(self):
  from unittest.mock import MagicMock
  response=MagicMock();response.__enter__.return_value.read.return_value=b'ok'
  with patch.object(c,'_cooldowns',{}),patch.object(c,'urlopen',return_value=response) as opener:
   c.set_provider_cooldown('example.com',120)
   self.assertEqual(c.get('https://other.example/news',{}),b'ok')
   self.assertEqual(opener.call_count,1)
 def test_short_cooldown_respects_budget(self):
  with patch.object(c,'_cooldowns',{}),patch.object(c,'budget_remaining',return_value=.1),patch.object(c.time,'sleep') as sleep:
   c.set_provider_cooldown('example.com',5)
   with self.assertRaises(c.ProviderCooldown):c.await_provider('example.com')
   sleep.assert_not_called()
 def test_expired_cooldown_removed(self):
  with patch.object(c,'_cooldowns',{'example.com':0}):
   c.await_provider('example.com');self.assertEqual(c._cooldowns,{})
class V95Tests(unittest.TestCase):
 def test_cooldown_deferred_recovery(self):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=[c.ProviderCooldown,([a],False)]) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(len(out['raw']),1);self.assertEqual(out['coverage'][0]['recovered'],1);self.assertEqual(out['diagnostics'][0]['initial_error'],'ProviderCooldown')
 def test_cooldown_still_active_bounded(self):
  import tempfile,json
  from pathlib import Path
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'plan',return_value=[('rss','울산','a')]),patch.object(c,'fetch',side_effect=c.ProviderCooldown) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(out['coverage'][0]['failed'],1);self.assertEqual(out['coverage'][0]['retried'],1)
class V96Tests(unittest.TestCase):
 def replay(self,second,cause='ProviderCooldown'):
  import tempfile,json
  from pathlib import Path
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=dt.datetime(2026,12,12,tzinfo=c.KST)),patch.object(c,'plan',return_value=[('news','울산','a')]),patch.object(c,'fetch',side_effect=[c.PartialFetch([a],cause),second]) as f:
   c.run();out=json.loads(c.OUT.read_text());self.assertEqual(f.call_count,2);self.assertEqual(len(out['raw']),1);return out
 def test_partial_cooldown_replay_success(self):
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  out=self.replay(([a],False));self.assertEqual(out['coverage'][0]['recovered'],1);self.assertEqual(out['diagnostics'][0]['count'],1)
 def test_partial_cooldown_replay_failure_preserves_evidence(self):
  out=self.replay(c.ProviderCooldown);self.assertEqual(out['coverage'][0]['partial'],1);self.assertEqual(out['diagnostics'][0]['accepted'],1);self.assertEqual(out['coverage'][0]['recovered'],0)
class V97Tests(V96Tests):
 def test_transient_partial_timeout_recovered(self):
  a=c.record('울산 산단 조성','경상일보','https://example.com/a','2026-12-12','news')
  out=self.replay(([a],False),'TimeoutError');self.assertEqual(out['coverage'][0]['recovered'],1)
 def test_transient_partial_server_failure_preserved(self):
  out=self.replay(TimeoutError(),'HTTP 503');self.assertEqual(out['coverage'][0]['partial'],1);self.assertEqual(out['diagnostics'][0]['accepted'],1)
 def test_permanent_partial_not_replayable(self):
  for error in ('HTTP 401','HTTP 403','TLS certificate failure','DNS failure'):
   self.assertFalse(c.replayable_partial('cafe','partial pages: '+error))
  self.assertFalse(c.replayable_partial('rss','partial pages: TimeoutError'))
if __name__=='__main__':unittest.main()

class ReleaseBootstrapTests(unittest.TestCase):
 def test_missing_remote_requires_explicit_bootstrap(self):
  from urllib.error import HTTPError
  with patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':'https://example.com/data.json','RADAR_ALLOW_BOOTSTRAP':'0'}),patch.object(c,'urlopen',side_effect=HTTPError('https://example.com/data.json',404,'missing',{},None)):
   with self.assertRaises(RuntimeError):c.prior()
 def test_explicit_bootstrap_accepts_only_404(self):
  from urllib.error import HTTPError
  with patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':'https://example.com/data.json','RADAR_ALLOW_BOOTSTRAP':'1'}):
   with patch.object(c,'urlopen',side_effect=HTTPError('https://example.com/data.json',404,'missing',{},None)):
    self.assertEqual(c.prior(),{})
   with patch.object(c,'urlopen',side_effect=HTTPError('https://example.com/data.json',503,'unavailable',{},None)):
    with self.assertRaises(RuntimeError):c.prior()

class ReleasePriorIntegrityTests(unittest.TestCase):
 def read(self, payload):
  import io
  with patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':'https://example.com/data.json'}),patch.object(c,'urlopen',return_value=io.BytesIO(json.dumps(payload).encode())):
   return c.prior()
 def test_empty_starter_allowed(self):
  self.assertEqual(self.read(dict(version=c.SNAPSHOT_VERSION,raw=[],items=[],attempt=None))['raw'],[])
 def test_incomplete_current_rejected(self):
  with self.assertRaises(RuntimeError):self.read(dict(version=c.SNAPSHOT_VERSION,raw=[],items=[],attempt='2026-12-13'))
 def test_inconsistent_current_rejected(self):
  with self.assertRaises(RuntimeError):self.read(dict(version=c.SNAPSHOT_VERSION,raw=[],items=[{}],retention_date=c.now().date().isoformat()))
 def test_valid_current_allowed(self):
  day=c.now().date();payload=dict(version=c.SNAPSHOT_VERSION,raw=[],items=[],diagnostics=[],coverage=[],retention_date=day.isoformat())
  self.assertEqual(self.read(payload),payload)

import tempfile
from pathlib import Path
class LocalReleaseIntegrityTests(unittest.TestCase):
 def test_local_corrupt_current_preserved(self):
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':''}):
   blob=json.dumps(dict(version=c.SNAPSHOT_VERSION,raw=[],items=[{}],retention_date=c.now().date().isoformat()))
   c.OUT.write_text(blob)
   for action in (c.prior,c.purge,lambda:c.purge(local_only=True)):
    with self.assertRaises(ValueError):action()
    self.assertEqual(c.OUT.read_text(),blob)
 def test_local_future_rejected(self):
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':''}):
   c.OUT.write_text(json.dumps(dict(version=c.SNAPSHOT_VERSION,raw=[],items=[],retention_date=(c.now().date()+dt.timedelta(days=1)).isoformat())))
   with self.assertRaises(ValueError):c.prior()
 def test_local_valid_snapshot(self):
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.dict(c.os.environ,{'RADAR_PREVIOUS_URL':''}):
   day=c.now().date();payload=dict(version=c.SNAPSHOT_VERSION,raw=[],items=[],diagnostics=[],coverage=[],retention_date=day.isoformat())
   c.OUT.write_text(json.dumps(payload));self.assertEqual(c.prior(),payload)

class SalesPrecisionRegression(unittest.TestCase):
 def test_completed_and_irrelevant_examples(self):
  for title in ['현대차 울산 EV공장 가동','부산 복합문화센터 개소식','울산 산업단지 준공식','부산 도로 개통','부산 사무소 개소','부산 공장 완공','부산 브릿지마라톤 도로 정체','부산 유아교육 놀이 콘텐츠 개발','베트남 농촌 도로 건설','국립진주박물관 이전 건립','세르비아 공장 폭발','미국 데이터센터 공사','울산 공장 생산 개시','부산 청사 건립 완료 준공','울산 공장 운영 시작','부산 신축 센터 문 열었다','부산 신규 병원 개원','부산 공장 공사 마무리']:
   with self.subTest(title=title):
    r=c.record(title,'부산일보','https://example.com/a','2026-12-12','news');self.assertEqual(r['status'],'excluded')
    r['status']='news';self.assertEqual(c.apply_precision(r)['status'],'excluded')
 def test_active_local_projects(self):
  for title in ['해운대구 공공시설 건립','부산 강서구 물류단지 조성 추진','울산 신규 공장 부지 확보','기장군 공동주택 건립 추진','부산 도로 확장사업 토지보상 착수','울산 산업단지 조성 추진']:
   with self.subTest(title=title):
    r=c.record(title,'신문','https://example.com/a','2026-12-12','news');self.assertEqual(r['status'],'news');self.assertEqual(c.apply_precision(r)['status'],'news')
 def test_ambiguous_not_promoted(self):
  for title in ['대규모 산업단지 조성 추진','울산 강동관광단지 토지거래허가구역 재지정','부산 기업 서울 공장 신축']:
   with self.subTest(title=title):
    r=c.record(title,'신문','https://example.com/a','2026-12-12','news');self.assertNotEqual(r['status'],'news');r['status']='news';self.assertNotEqual(c.apply_precision(r)['status'],'news')

 def test_publish_reclassifies_old_snapshot(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,12)
  rows=[c.record(t,'신문',f'https://example.com/{i}',day.isoformat(),'news') for i,t in enumerate(['울산 산업단지 준공','부산 사무소 개소','울산 공장 가동','부산 강서구 공장 신축','서울 도로 신설','대규모 산업단지 조성 추진'])]
  for row in rows:row.update(status='news',first_seen=day.isoformat())
  with tempfile.TemporaryDirectory() as d,patch.object(c,'OUT',Path(d)/'data.json'):
   payload=c.publish({}, {x['id']:x for x in rows}, [],None,None,False,day)
   self.assertEqual([x['title'] for x in payload['items'] if x['status']=='news'],['부산 강서구 공장 신축'])
   self.assertTrue(c.validate_snapshot(payload,day))
   self.assertEqual(sum(x['status']=='excluded' for x in payload['raw']),4)

class ActualFeedbackQuality(unittest.TestCase):
 def rec(self,t,i=0,source='신문'):
  return c.record(t,source,f'https://example.com/feedback/{i}','2026-12-10','news')
 def test_marked_irrelevant_headlines(self):
  titles=[
   '부산 북구, 국비 3억 9천만원 확보…20년 묵은 만덕 백양생활체육관 전면 새 단장',
   '부산 기장 방사선산단 중심 바이오 생태계 조성…추진단 발족',
   '부울경 14개 시민단체 가덕도신공항 특별법 개정·신속착공 촉구',
   '부산 북항재개발사업 주요성과·추진상황 공유, 미래 발전방향 모색',
   '울산항만공사, 건강한 일터 조성 위한 멘탈케어박람회 개최',
   '부산시 의회,기업유치 및 산업단지활성화 특위, 산업현장 목소리 듣고 정책 개선 과제 발굴',
   '부산교육청, 교육행정직원과 AI 시대 미래학교 설계한다',
   '부산 북구 자활센터, 음식점·편의점 사업단 신설',
   '수정3구역 재개발정비사업 조합설립추진위원회, 부산 동구 수정1동에 사랑의 백미 기탁',
   '부산대학교병원 미래화 사업, 2027년도 국비 확보로 추진 탄력',
   '울산교육청, 건강한 학교 운동부 문화 조성',
   '부산 북구, 쾌적한 공원환경 조성 위한 만덕동 하늘공원 정비사업 완료',
   '부산시, 낙동강미래전략국 신설…분산된 낙동강 관광·공원 정책 일원화',
   '벼랑 끝 부산건설업계 가덕신공항 등 공공사업 참여폭 확대를',
   '가덕도신공항 건설 때 지역 주민 의견 최대한 수렴',
   '부산시설공단, 주요 관문·공원 일원에 겨울 경관 조성',
   '가덕도신공항건설공단, 환경영향평가 주민 의견 청취',
   '부산교육청, 학교 안전망 강화·미래 교원 확보 투트랙',
   '울산 울주군노사공감센터, 노사민정 공감 워크숍…상생의 노사문화 조성',
   '가덕도신공항건설공단, 환경평가 주민 의견 수렴…내년 상반기 본안 제출',
   '부산시, 도시철도 안전관리 실태 현장점검…시민 안전 확보 총력']
  for i,t in enumerate(titles):
   with self.subTest(title=t):
    r=self.rec(t,i);self.assertEqual(r['status'],'excluded');r['status']='news';self.assertEqual(c.apply_precision(r)['status'],'excluded')
 def test_arena_same_event(self):
  titles=['부산 북항 돔 아레나 건립 본격 논의…환승센터 정상화도 과제','[부산소식] 북항 돔 아레나 건립·재개발 방향 논의 등','부산 북항 재개발 새 전환점…북항 돔 아레나 건립 본격화, 미래 성장전략 모색','부산 북항 랜드마크 부지에 돔 아레나 추진…북항재개발 새 방향 모색','부산 북항 돔 아레나 건립 추진상황 공유…환승센터 기능 논의','부산시, 북항재개발 미래전략 모색…돔 아레나 건립 논의 본격화','북항 랜드마크 부지 돔 아레나 유치 본격화…부산시, 시민·전문가와 미래전략 논의']
  rows=[self.rec(t,i,'부산일보' if i==0 else f'신문{i}') for i,t in enumerate(titles)]
  self.assertTrue(all(r['status']=='news' for r in rows));groups=c.group(rows);self.assertEqual(len(groups),1);self.assertEqual(len(groups[0]['related']),6);self.assertEqual(groups[0]['source'],'부산일보')
 def test_data_center_same_event(self):
  titles=['7조 투자 울산AI데이터센터 인허가 빨라진다','정부, 울산 미포산단 7조원 AI 데이터센터 인허가 신속 처리 지원','당진·울산 AI 데이터센터 14조 투자 속도…산단 입주규제·인허가 개선','당진·울산 14조 AI 데이터센터 건립 속도낸다…당진 입주규제 완화']
  rows=[self.rec(t,i,'경상일보' if i==0 else f'신문{i}') for i,t in enumerate(titles)]
  self.assertTrue(all(r['status']=='news' for r in rows));groups=c.group(rows);self.assertEqual(len(groups),1);self.assertEqual(len(groups[0]['related']),3);self.assertEqual(groups[0]['source'],'경상일보')
 def test_new_stage_and_distinct_sites(self):
  for a,b in [('부산 북항 돔 아레나 건립 논의','부산 북항 돔 아레나 착공'),('울산 미포산단 AI 데이터센터 인허가','울산 온산산단 AI 데이터센터 인허가'),('부산 북항 돔 아레나 1단계 착공','부산 북항 돔 아레나 2단계 착공')]:
   with self.subTest(a=a,b=b):self.assertFalse(c.similar(self.rec(a,1,'신문A'),self.rec(b,2,'신문B')))
 def test_three_informative_words(self):
  a=self.rec('울산 자동차 미래 모빌리티 산업단지 조성 추진',1,'신문A');b=self.rec('울산 자동차 미래 모빌리티 산업단지 개발 본격 추진',2,'신문B')
  self.assertTrue(c.similar(a,b))
 def test_old_group_migration(self):
  day=dt.date(2026,12,10);rows=[self.rec('부산 북항 돔 아레나 건립 논의',1,'신문A'),self.rec('부산 북항 랜드마크 부지 돔 아레나 유치 본격화',2,'신문B')]
  for r in rows:r['first_seen']=day.isoformat()
  raw=list(c.normalize_rows(rows,day).values());old=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=c.group(raw,c.legacy_similar),diagnostics=[],coverage=[])
  self.assertEqual(len(old['items']),2);self.assertEqual(len(c.group(raw)),1)
  self.assertTrue(c.validate_snapshot(old,day,allow_legacy_group=True))
  with self.assertRaises(ValueError):c.validate_snapshot(old,day)
 def test_keep_real_construction_examples(self):
  for t in ['부산 중구, 실내수영장 갖춘 국민체육센터 건립에 70억 확보','새 체육관 짓고 낡은 잔디 바꾸고…기장군, 생활체육 국비 46억 확보','기장군, 생활체육공원 조성 속도…국비 46억 7300만 원 확보','가덕도신공항 부지 조성 공사 수의계약 드디어 눈앞에','울산 자동차 일반산업단지 조성공사 수주','울산시, 동구 월봉사에 전통문화체험관 건립','울산시, 어린이 치료 특화 공공병원 건립 본격 추진']:
   with self.subTest(t=t):self.assertEqual(self.rec(t)['status'],'news')

class LatestFeedbackQuality(unittest.TestCase):
 def rec(self,t,i=0,day='2026-12-08'):
  return c.record(t,'울산신문' if i==0 else '신문',f'https://example.com/latest/{i}',day,'news')
 def test_nonphysical_and_stale(self):
  for t in ['울산 월봉사 전통문화체험관 2008년 말까지 건립','부산 가덕신공항 착공 촉구','울산시 대규모 공장 건축허가 규제개선 행안부 경진대회 장려상','기장 산단 기업 8곳 전기요금 연 3억5천만원 줄인다','부산 유엔공원 일대 학생 수학여행지로 조성','부산시 지목변경 취득세 산정 개선','울산 울주군 하천 불법시설 철거지에 주민 휴양공간 조성해 우수기관','부산 특구 기술 산단서 제품화']:
   with self.subTest(t=t):self.assertEqual(self.rec(t)['status'],'excluded')
 def test_named_project_week(self):
  for titles in [ ['울산시 동구 월봉사에 전통문화체험관 건립','울산 동구 월봉사에 전통문화체험관 건립 내년 착공','울산 월봉사에 50억 규모 전통문화체험관 들어선다'], ['부산 북항 돔 아레나 건립 본격 논의','부산 북항에 1조 6천억 돔 아레나 2030년 착공 목표','부산 북항 4만석 돔구장 유치 본격화'] , ['부산 중구 국민체육센터 건립 공모 선정 국시비 70억 확보','조승환 의원 부산 중구 국민체육센터 건립 국비 40억 원 확보'] ]:
   rows=[self.rec(t,i,'2026-12-%02d'%(7+i*2)) for i,t in enumerate(titles)]
   self.assertTrue(all(r['status']=='news' for r in rows));self.assertEqual(len(c.group(rows)),1)
 def test_three_words_even_same_publisher(self):
  a=self.rec('울산 동구 월봉사 전통문화체험관 건립 추진');b=self.rec('울산 동구 월봉사 전통문화체험관 신규 건립',1,'2026-12-12');b['source']=a['source'];self.assertTrue(c.similar(a,b))
 def test_migration_quality_group(self):
  day=dt.date(2026,12,13);rows=[self.rec('울산 월봉사 전통문화체험관 건립',0,'2026-12-07'),self.rec('울산 월봉사 전통문화체험관 내년 착공',1,'2026-12-12')]
  for r in rows:r['first_seen']=r['date']
  raw=list(c.normalize_rows(rows,day).values());old=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=c.group(raw,c.quality_similar),diagnostics=[],coverage=[])
  self.assertEqual(len(old['items']),2);self.assertTrue(c.validate_snapshot(old,day,allow_legacy_group=True));self.assertEqual(len(c.group(raw)),1)

class GroupFeedbackRegression(unittest.TestCase):
 def row(self,t,i,source='신문',day='2026-12-10'):
  return c.record(t,source,f'https://example.com/newfeedback/{i}',day,'news')
 def test_junggu_funding_punctuation_and_old_groups(self):
  day=dt.date(2026,12,13)
  a=self.row('부산 중구 국민체육센터 건립 공모 선정, 국시비 70억 확보',1,'국제신문')
  b=self.row('부산 중구, 국민체육센터 건립 국·시비 70억 원 확보…실내수영장 갖춘 생활체육 거점 조성 본격화',2,day='2026-12-12')
  for r in (a,b):r['first_seen']=r['date']
  raw=list(c.normalize_rows([a,b],day).values());self.assertEqual(len(c.previous_group(raw)),2)
  old=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=c.previous_group(raw),diagnostics=[],coverage=[])
  self.assertTrue(c.validate_snapshot(old,day,allow_legacy_group=True))
  groups=c.group(raw);self.assertEqual(len(groups),1);self.assertEqual(groups[0]['source'],'국제신문');self.assertEqual(len(groups[0]['related']),1)
  old['items']=groups;self.assertTrue(c.validate_snapshot(old,day))
 def test_advocacy_and_migration(self):
  for i,t in enumerate(['부울경시민단체 "가덕신공항 제2활주로, 공항개발계획에 담아야"','부산 시민단체 산업단지 조성 요구','울산 시민단체 공장 건립 촉구','부산 철도 건설 사업 반영 요구']):
   r=self.row(t,i);self.assertEqual(r['status'],'excluded');r['status']='news';self.assertEqual(c.apply_precision(r)['status'],'excluded')
 def test_funding_and_real_groundbreaking_distinct(self):
  a=self.row('부산 중구 국민체육센터 건립 국·시비 70억 원 확보',1)
  b=self.row('부산 중구 국민체육센터 건립 착공',2)
  self.assertFalse(c.similar(a,b));self.assertEqual(len(c.group([a,b])),2)
 def test_group_member_bridge(self):
  rows=[self.row('울산 미래 모빌리티 자동차 산업단지 조성',1,'경상일보'),self.row('울산 친환경 산업단지 조성 미래 모빌리티',2,'울산신문'),self.row('울산 미래 모빌리티 자동차 친환경 산업단지 조성',3)]
  self.assertEqual(len(c.previous_group(rows,c.similar)),2)
  self.assertEqual(len(c.group(rows)),1)
  self.assertEqual(len(c.group(rows)[0]['related']),2)
  day=dt.date(2026,12,13)
  for r in rows:r['first_seen']=r['date']
  raw=list(c.normalize_rows(rows,day).values());groups=c.group(raw)
  payload=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=groups,diagnostics=[],coverage=[])
  self.assertTrue(c.validate_snapshot(payload,day))
  self.assertEqual({r['id'] for g in groups for r in [g]+g['related']},{r['id'] for r in raw})


class MultipleLocationTests(unittest.TestCase):
 def test_summary_candidates(self):
  import collect as c
  r=c.record('울산 도심공항터미널 유치 ‘청신호’…가덕도신공항 연계 추진','신문','https://example.com/a','2026-12-12','news','태화강역·신복교차로 후보...트램 등 연계')
  self.assertEqual(r['locations'],['울산 신복교차로','울산 태화강역'])
  self.assertEqual(c.extract_locations('울산 공장 신축','태화강역 참고 사례'),[])
  self.assertEqual(c.extract_locations('부산 공장 신축','태화강역 후보'),[])
 def test_location_round_trip(self):
  import collect as c
  import datetime as dt
  day=dt.date(2026,12,13)
  r=c.record('울산 도심공항터미널 유치 ‘청신호’…가덕도신공항 연계 추진','신문','https://example.com/a','2026-12-12','news','태화강역·신복교차로 후보')
  raw=list(c.normalize_rows([r],day).values())
  self.assertEqual(raw[0]['locations'],r['locations'])
  self.assertEqual(c.group(raw)[0]['locations'],r['locations'])
  self.assertEqual(c.clean_locations(['https://evil.example','울산 태화강역','울산 태화강역']),['울산 태화강역'])
 def test_article_metadata_identity(self):
  import json
  from sources import article_location_text
  url='https://www.iusm.co.kr/news/a'
  data={'@type':'NewsArticle','url':url,'description':'태화강역·신복교차로 후보','articleBody':'후보지 검토 중'}
  page='<link rel="canonical" href="'+url+'"><script type="application/ld+json">'+json.dumps(data)+'</script>'
  self.assertIn('신복교차로',article_location_text(page,url))
  self.assertEqual(article_location_text(page,url+'b'),'')

class NaverPublicationSeparationTests(unittest.TestCase):
 def test_publication_plan_excludes_naver_even_with_credentials(self):
  with patch.dict('os.environ',{'NAVER_CLIENT_ID':'test','NAVER_CLIENT_SECRET':'test'},clear=True):
   jobs=c.plan(publication=True)
   self.assertEqual(len(jobs),252);self.assertTrue(all(j[0]=='rss' for j in jobs))
   self.assertEqual(len(c.plan()),498)
 def test_mixed_legacy_data_not_republished(self):
  old=dict(naver=True,raw=[{'title':'mixed'}],items=[{}],diagnostics=[],last_success='old')
  self.assertEqual(c.publication_prior(old)['raw'],[]);self.assertIsNone(c.publication_prior(old)['last_success']);self.assertTrue(old['raw'])
 def test_independent_legacy_data_preserved(self):
  old=dict(naver=False,raw=[{'title':'independent'}],diagnostics=[{'kind':'rss'}])
  self.assertEqual(c.publication_prior(old),old)

class GroupPerformanceRegressionTests(unittest.TestCase):
 def test_cached_title_features_immutable_and_reused(self):
  title='부산 중구 국민체육센터 건립 국·시비 70억 원 확보'
  for fn in (c.comparison_stage,c.comparison_words):
   fn.cache_clear(); first=fn(title); second=fn(title)
   self.assertIs(first,second);self.assertIsInstance(first,frozenset)
   self.assertEqual(fn.cache_info().hits,1)
 def test_review_rows_do_not_enter_matching(self):
  rows=[]
  for i in range(100):
   row=c.record('울산 산업단지 조성 추진','신문',f'https://example.com/{i}','2026-12-13','news')
   row['status']='review';rows.append(row)
  with patch.object(c,'similar',side_effect=AssertionError('review must not be compared')):
   result=c.group(rows)
  self.assertEqual(len(result),100)
  self.assertEqual({x['id'] for x in result},{x['id'] for x in rows})

class DistrictDedupSafetyTests(unittest.TestCase):
 def row(self,title,n):
  return c.record(title,'신문',f'https://example.com/district/{n}','2026-12-13','news')
 def test_distinct_districts_same_branch(self):
  for a,b in [('부산 동래구 노후 학교 복합시설 신축 추진','부산 금정구 노후 학교 복합시설 신축 추진'),('울산 남구 노후 공공청사 복합시설 건립 추진','울산 북구 노후 공공청사 복합시설 건립 추진'),('부산 중구 국민체육센터 건립 공모 선정 국시비 70억 확보','부산 서구 국민체육센터 건립 공모 선정 국시비 70억 확보')]:
   rows=[self.row(a,1),self.row(b,2)]
   self.assertFalse(c.similar(*rows));self.assertEqual(len(c.group(rows)),2)
 def test_same_district_alias(self):
  self.assertEqual(c.explicit_districts('부산광역시 동래구 학교 건립'),c.explicit_districts('동래구 학교 건립'))
  rows=[self.row('부산 동래구 노후 학교 복합시설 신축 추진',1),self.row('부산 동래구 노후 학교 복합시설 신축 추진',2)]
  self.assertEqual(len(c.group(rows)),1)
 def test_no_unknown_district_bridge(self):
  rows=[self.row('울산 남구 노후 공공청사 복합시설 건립 추진',1),self.row('울산 노후 공공청사 복합시설 건립 추진',2),self.row('울산 북구 노후 공공청사 복합시설 건립 추진',3)]
  self.assertEqual(len(c.group(rows)),2)
  for item in c.group(rows):
   self.assertFalse(any(c.district_conflict(item,r) for r in item['related']))

class PriorGroupingMigrationTests(unittest.TestCase):
 def fixture(self):
  day=dt.date(2026,12,13)
  rows=[c.record('부산 동래구 노후 학교 복합시설 신축 추진','신문',f'https://example.com/migration/{i}',day.isoformat(),'news') for i in range(2)]
  rows[1]['title']='부산 금정구 노후 학교 복합시설 신축 추진'
  raw=list(c.normalize_rows(rows,day).values());a,b=raw
  oldgroup=dict(a,related=[b],member_branches=a['branches'],member_common=a['common'])
  return day,dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=[oldgroup],diagnostics=[],coverage=[])
 def test_old_cross_district_group_can_be_read_but_not_published(self):
  day,p=self.fixture();self.assertTrue(c.validate_snapshot(p,day,allow_legacy_group=True))
  with self.assertRaises(ValueError):c.validate_snapshot(p,day)
  p['items']=c.group(p['raw']);self.assertEqual(len(p['items']),2);self.assertTrue(c.validate_snapshot(p,day))
 def test_missing_duplicate_or_modified_member_rejected(self):
  import copy
  day,p=self.fixture()
  for bad in ('missing','duplicate','modified','branch','id'):
   q=json.loads(json.dumps(p));g=q['items'][0]
   if bad=='missing':g['related']=[]
   elif bad=='duplicate':g['related']*=2
   elif bad=='modified':g['related'][0]['title']='변조'
   elif bad=='branch':g['branches']=[]
   else:g['id']=[]
   with self.subTest(bad=bad),self.assertRaises(ValueError):c.validate_snapshot(q,day,allow_legacy_group=True)

class FreshnessSearchTests(unittest.TestCase):
 def test_recent_publication_searches_add_coverage_without_removing_base(self):
  with patch.dict('os.environ',{},clear=True):
   base=c.plan();jobs=c.plan(publication=True)
  recent=[j for j in jobs if 'when:2d' in j[2]]
  self.assertEqual(len(recent),48)
  self.assertEqual(set(j[1] for j in recent),set(c.MEDIA.values())|{'부산','울산'})
  self.assertEqual(set(jobs)-set(recent),set(base))
  self.assertEqual(len(set(jobs)),len(jobs))
  scheduled=list(c.fair_jobs(jobs))
  for scope in set(j[1] for j in recent):
   self.assertIn('when:2d',next(j[2] for j in scheduled if j[1]==scope))
 def test_recent_split_bounded(self):
  import tempfile
  from pathlib import Path
  day=dt.datetime(2026,12,14,tzinfo=c.KST)
  with tempfile.TemporaryDirectory() as td,patch.object(c,'OUT',Path(td)/'data.json'),patch.object(c,'now',return_value=day),patch.object(c,'plan',return_value=[('rss','부산','test when:2d')]),patch.object(c,'fetch',side_effect=[([],True)]+[([],False)]*3) as f:
   c.run();self.assertEqual(f.call_count,4)


class SafetyQualityFeedback(unittest.TestCase):
 titles=[
  "가덕도신공항, 착공 전부터 '안전·품질' 전문기관 지원",
  "가덕도신공항건설공단-국토안전관리원, 안전한 공항 건설 '맞손'",
  "가덕도신공항건설공단, 국토안전관리원과 업무협약…설계 단계부터 안전",
  "국토교통부, 가덕도신공항 설계부터 시공까지 안전·품질 관리 강화",
  "국토부, 가덕도신공항 설계 단계부터 안전 확보에 최선",
 ]
 def row(self,t,i):
  return c.record(t,'신문',f'https://example.com/sales-filter/{i}','2026-12-14','news','부지 조성 공사 관련 기사')
 def test_reported_duplicate_noise_all_excluded(self):
  rows=[self.row(t,i) for i,t in enumerate(self.titles)]
  self.assertTrue(all(r['status']=='excluded' for r in rows))
  self.assertFalse(any(r['status']!='excluded' for r in c.group(rows)))
 def test_general_safety_quality_agreements_excluded(self):
  for i,t in enumerate(['울산 산업단지 조성공사 안전관리 지원','부산 북항 재개발 공사 품질관리 강화','부산 공공청사 건립 관련 업무협약 체결','울산 공장 신축 안전한 건설 협력 MOU','부산 산업단지 조성 추진 투자협약']):
   with self.subTest(t=t):self.assertEqual(self.row(t,i)['status'],'excluded')
 def test_real_project_milestones_retained(self):
  for i,t in enumerate(['가덕도신공항 부지 조성 공사 수의계약 드디어 눈앞에','가덕도신공항 부지 조성 공사 착공','가덕도신공항 토지보상 착수','부산 강서구 안전체험관 신축','울산 산업단지 조성 실시계획 인가','부산 산업단지 부지 조성 공사 발주…안전관리 강화','울산 공장 신축 부지 매입 계약 체결…업무협약']):
   with self.subTest(t=t):self.assertEqual(self.row(t,i)['status'],'news')
 def test_existing_snapshot_reclassified_at_publication(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,14)
  rows=[self.row(t,i) for i,t in enumerate(self.titles+['가덕도신공항 부지 조성 공사 수의계약 드디어 눈앞에'])]
  for r in rows:r.update(status='news',first_seen=day.isoformat())
  raw=list(c.normalize_rows(rows,day).values())
  old=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=c.group(raw),diagnostics=[],coverage=[])
  self.assertTrue(c.validate_snapshot(old,day,allow_legacy_group=True))
  with tempfile.TemporaryDirectory() as d,patch.object(c,'OUT',Path(d)/'data.json'):
   payload=c.publish(old,{r['id']:r for r in raw},[],None,None,False,day)
   self.assertEqual(sum(r['status']=='excluded' for r in payload['raw']),5)
   self.assertEqual([r['title'] for r in payload['items'] if r['status']!='excluded'],[rows[-1]['title']])
   self.assertTrue(c.validate_snapshot(payload,day))


# 2026-12-18 screen feedback; titles transcribed from supplied captures.
G={
'gadeok':[
'최인호 "특별법 통과되면 2월께 가덕신공항 우선시공분 착공식"',
'최인호 수석 “내년 2월 가덕도신공항 착공 추진”',
'최인호 정무수석 “가덕도신공항 착공식, 대통령 참석시키겠다”',
'가덕도신공항 건설공사 속도 낸다...국토부·공단 협력과제 11개로 축소',
'가덕도신공항 내년 본공사 착공 앞두고 협력 체계 재편 추진...31개 과제 11개로',
'가덕도신공항 내년 본공사 추진...거버넌스 11개 과제로 재편',
],
'daeojeo':[
'부산 대저 1만 8000가구 주택지구 실시설계…내년 부지 조성공사 발주',
'부산 대저 공공택지지구 내년 발주...3조6000억원 투입',
'부산 대저 공공주택지구 사업, 공사 실시설계 순항',
'부산도시공사, 부산대저 공공주택 조성 박차...1만7973세대 규모',
'서부산권 미래형 자족신도시 ‘부산대저 공공주택지구’ 조성 본격화',
],
'ulsan':[
'울산시 친환경 미래차 거점 자동차 일반산단 18일 착공',
'울산시, 2660억 원 미래차 산단 착공...부울경 4대 산업 육성 논의',
'울산시, 52만㎡ 규모 친환경 자동차 일반산단 조성',
'울산시, 친환경차 일반산업단지 착공',
'울산에 전기차 부품·협력사 산업단지 짓는다',
],
'jungri':[
'[부산소식] 영도 옛 예비군훈련장에 51만㎡ 체류형 관광단지 조성 등',
'부산 중리산 관광단지 조성 확정...조승환 영도의 미래 성장동력',
'부산 영도 옛 예비군훈련장에 체류형 관광단지 조성',
'부산 영도 중리산 51만㎡ 국유지 개발...체류형 관광단지 조성 본격화',
'부산 영도 중리산 51만㎡ 체류형 관광단지 조성...지방공사 국유지 위탁개발 첫 사례',
'부산 영도 중리산 옛 예비군훈련장 부지에 체류형 관광단지 조성 정부 승인...반려동물 친화 공간 들어선다',
'부산 영도 중리산 옛 예비군훈련장에 체류형 관광단지 조성',
'부산 영도 중리산 일원 체류형 관광단지 조성',
'부산 영도 중리산에 51만㎡ 체류형 관광단지 조성...2031년까지 추진',
'부산 영도 중리산에 51만㎡ 체류형 관광단지 조성...정부 승인',
'부산 영도 중리산에 체류형 관광단지 조성...정부 승인',
'부산 중리산 옛 예비군훈련장에 체류형 관광단지 조성',
'부산, 재정 투입없이 중리산 관광단지 짓는다',
'부산시, 영도 100년 부활 프로젝트 탄력...중리산 관광단지 승인',
'부산시, 영도 중리산 체류형 관광단지 정부 최종 승인...지방공사 국유재산 위탁개발 전국 첫 사례',
'부산시, 영도 옛 예비군훈련장에 대규모 체류형 관광단지 조성한다',
'부산시, 영도 중리산 51만㎡ 체류형 관광단지 조성',
'부산시, 영도 중리산 51만㎡에 대규모 체류형 관광단지 조성...정부 최종 승인',
'부산시, 영도 중리산 옛 예비군훈련장에 대규모 체류형 관광단지 조성',
],
}
EX=[
"'바다 위 공사' 안전 먼저 챙긴다... 가덕도신공항, 설계 단계부터 위험요인 점검",
"가덕도신공항 건설에는 무엇보다 안전이 제일",
"조류충돌 위험·연약지반 매립...가덕도신공항, 안전 담보로 한 위험한 도박",
"연약지반·높은 파도 넘는다...가덕도신공항 설계부터 안전성 점검",
"[사설] 가덕도신공항 착공 해 넘겨...정부 실행 의지 보여라",
"가덕도신공항건설공단 비상임이사 모집",
"울산시 공공건설 공사비 327억 원 절감...자동차산단서만 91억 원",
"부산 사직야구장 재건축 추진...시민 7만7106명 서명",
"부산 화목타운 소규모재건축 지장물 정비·전기정보통신소방 감리 업체 선정",
"부산 동래럭키 재건축 정비업체 선정 논란...추진위 A업체 특정업체 몰아주기 사실과 전혀 달라",
"부산시의회 이열 의원, 1면 조성에 1억~2억 드는 공영주차장 대신 동네 상가·빈터 지원하여 개방하자",
"채창섭 부산시의원, 공공재개발 사업자 부담 완화 추진",
"채창섭 부산시의원, 공공재개발 주택 건설비율 70%→50% 완화 추진",
"통합검사장 부지 확보·마약 적발 공로...부산세관, 올해 직원 포상",
"희림, 가덕도신공항 설계용역 계약금액 290억 원으로 정정...종료일 2029년 말",
"부산 명지·녹산산단, 청년 인력난 해법 찾는다...공동 통근버스·상생기숙사 추진 논의",
"부산 재개발·재건축 거물 업체, 수상한 선정 정황",
]

class Dec18ProjectGrouping(unittest.TestCase):
 def row(self,t,i=0,day='2026-12-17'):
  return c.record(t,'신문'+str(i),f'https://example.com/dec18/{i}',day,'news')

 def test_user_screenshot_groups(self):
  for key,titles in G.items():
   with self.subTest(project=key):
    rows=[self.row(t,i) for i,t in enumerate(titles)]
    groups=[r for r in c.group(rows) if r['status']=='news']
    self.assertEqual(len(groups),1)
    self.assertEqual(1+len(groups[0]['related']),sum(r['status']=='news' for r in rows))
    self.assertEqual(c.group(rows),c.group(list(reversed(rows))))
    if key=='jungri':self.assertEqual(groups[0]['branches'],['부산중부'])
    if key=='gadeok':self.assertNotIn('대통령 참석',groups[0]['title'])

 def test_irrelevant_headlines_and_prior_reclassification(self):
  for i,t in enumerate(EX):
   with self.subTest(title=t):
    r=self.row(t,i)
    self.assertEqual(r['status'],'excluded')
    self.assertEqual(c.apply_precision(dict(r,status='news'))['status'],'excluded')

 def test_identical_local_title_unknown_branch(self):
  a=self.row('부산 대규모 복합물류단지 조성 계획 발표',1)
  b=self.row(a['title'],2,'2026-12-13')
  self.assertEqual(a['branches'],[])
  self.assertTrue(c.similar(a,b))
  self.assertEqual(len(c.group([a,b])),1)

 def test_three_informative_words_with_common_scope(self):
  a=self.row('부산 미래형 해양 복합물류단지 조성 본격 추진',1)
  b=self.row('부산 해양 미래형 복합물류단지 공사 실시설계',2)
  self.assertEqual(a['branches'],[])
  self.assertTrue(c.similar(a,b))
  self.assertEqual(len(c.group([a,b])),1)

 def test_exact_site_matching(self):
  a=self.row('부산 강서구 명지동 123-4 물류단지 조성',1)
  b=self.row('부산 강서구 명지동 123-4 사업부지 토지보상 착수',2)
  self.assertTrue(c.similar(a,b))
  self.assertEqual(len(c.group([a,b])),1)
  d=self.row('부산 강서구 명지동 125 물류단지 조성',3)
  self.assertFalse(c.similar(a,d))
  self.assertEqual(len(c.group([a,d])),2)

 def test_area_unit_and_locality_matching(self):
  a=self.row('부산 강서구 천가동 51만㎡에 산업단지 조성',1)
  b=self.row('부산 강서구 천가동 510,000m² 산업단지 착공',2)
  h=self.row('부산 강서구 천가동 51ha 산업단지 건설',3)
  d=self.row('부산 강서구 눌차동 51만㎡ 산업단지 조성',4)
  self.assertEqual(c.land_areas(a['title']),{510000})
  self.assertEqual(c.land_areas(a['title']),c.land_areas(b['title']))
  self.assertEqual(c.land_areas(a['title']),c.land_areas(h['title']))
  self.assertEqual(len(c.group([a,b,h])),1)
  self.assertFalse(c.similar(a,d))
  self.assertNotEqual(c.land_areas('부산 강서구 건축 연면적 51만㎡'),{510000})
  self.assertEqual(c.land_areas('부산 개발비 51억원'),set())

 def test_different_projects_and_phases_remain_visible(self):
  for t,u in [
   ('울산 친환경차 일반산업단지 착공','HD현대일렉트릭, 울산 전력변압기·발전기 신공장 건립'),
   ('울산 북구 친환경 자동차 산업단지 착공','울산 울주군 전기차 부품 산업단지 조성'),
   ('부산 대저 공공주택지구 1단계 착공','부산 대저 공공주택지구 2단계 착공'),
   ('부산 강서구 명지동 123 물류단지 조성','부산 강서구 명지동 125 물류단지 조성'),
  ]:
   with self.subTest(t=t,u=u):
    self.assertFalse(c.similar(self.row(t,1),self.row(u,2)))
    self.assertEqual(len(c.group([self.row(t,1),self.row(u,2)])),2)

 def test_same_area_alone_does_not_merge(self):
  a=self.row('부산 51만㎡ 물류단지 조성',1)
  b=self.row('부산 51만㎡ 관광단지 조성',2)
  self.assertFalse(c.similar(a,b))

 def test_same_location_list_and_new_location_backfill(self):
  a=self.row('울산 월봉사 전통문화체험관 건립',1)
  b=self.row('울산 동구 월봉사 전통문화체험관 신축',2)
  self.assertTrue(c.similar(a,b))
  r=self.row('부산 영도 중리산 체류형 관광단지 조성',3)
  r.pop('locations',None)
  self.assertEqual(c.apply_precision(r)['locations'],['부산 영도구 중리산'])

 def test_old_snapshot_rebuilt_and_lossless(self):
  import tempfile
  from pathlib import Path
  day=dt.date(2026,12,18)
  titles=G['jungri']+G['daeojeo']+G['ulsan']+G['gadeok']+EX
  rows=[self.row(t,i) for i,t in enumerate(titles)]
  for r in rows:r.update(status='news',first_seen=day.isoformat())
  raw=list(c.normalize_rows(rows,day).values())
  old=dict(version=c.SNAPSHOT_VERSION,retention_date=day.isoformat(),raw=raw,items=c.group(raw,c.legacy_similar),diagnostics=[],coverage=[])
  self.assertTrue(c.validate_snapshot(old,day,allow_legacy_group=True))
  with tempfile.TemporaryDirectory() as d,patch.object(c,'OUT',Path(d)/'data.json'):
   payload=c.publish(old,{r['id']:r for r in raw},[],None,None,False,day)
   self.assertEqual(len([r for r in payload['items'] if r['status']=='news']),4)
   self.assertEqual(len(payload['raw']),len(rows))
   self.assertEqual(payload['filter_revision'],'2026-12-18-project-v1')
   self.assertTrue(c.validate_snapshot(payload,day))

 def test_same_district_different_named_locality(self):
  a=self.row('부산 강서구 대저 51만㎡ 산업단지 조성',1)
  b=self.row('부산 강서구 명지 51만㎡ 산업단지 조성',2)
  self.assertFalse(c.similar(a,b))
  self.assertEqual(len(c.group([a,b])),2)
