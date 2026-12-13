"""Local, independent NAVER cafe search viewer. No persistence, no public listener."""
import os, json, html, urllib.request, urllib.parse, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer
from html.parser import HTMLParser
REGIONS=('부산','울산')
TERMS=('토지개발','도시개발사업','재개발','재건축','산업단지 조성','택지개발','지역주택조합','토지보상','도로 신설')
QUERIES=tuple(r+' '+t for r in REGIONS for t in TERMS)
API='https://naverapihub.apigw.ntruss.com/search/v1/cafearticle'
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
class Highlight(HTMLParser):
    def __init__(self): super().__init__(convert_charrefs=True); self.out=[]; self.bold=False
    def handle_data(self,s): self.out.append(html.escape(s))
    def handle_starttag(self,tag,attrs):
        if tag=='b' and not self.bold: self.out.append('<b>'); self.bold=True
    def handle_endtag(self,tag):
        if tag=='b' and self.bold: self.out.append('</b>'); self.bold=False
    def result(self): return ''.join(self.out)+('</b>' if self.bold else '')
def highlight(s):
    p=Highlight(); p.feed(str(s)); p.close(); return p.result()
def safe_link(s):
    try:
        u=urllib.parse.urlsplit(s)
        return s if u.scheme=='https' and u.hostname in ('cafe.naver.com','m.cafe.naver.com') and not u.username and not u.password and u.port in (None,443) else ''
    except (ValueError,TypeError): return ''
def search(q, opener=None):
    if q not in QUERIES: raise ValueError('invalid query')
    req=urllib.request.Request(API+'?'+urllib.parse.urlencode(dict(query=q,display=20,start=1,sort='date',format='json')),headers={'X-NCP-APIGW-API-KEY-ID':os.environ['NAVER_CLIENT_ID'],'X-NCP-APIGW-API-KEY':os.environ['NAVER_CLIENT_SECRET']})
    with (opener or urllib.request.build_opener(NoRedirect())).open(req,timeout=20) as r:
        raw=r.read(2_000_001)
    if len(raw)>2_000_000: raise ValueError('response too large')
    obj=json.loads(raw); items=obj['items']
    if not isinstance(items,list) or len(items)>20 or any(not isinstance(i,dict) or any(not isinstance(i.get(k),str) for k in ('title','link','description','cafename','cafeurl')) for i in items): raise ValueError('invalid response')
    return items

def anchor(text,url):
    return '<a rel="noopener noreferrer" target="_blank" href="'+html.escape(url,quote=True)+'">'+text+'</a>' if url else text+' (안전한 링크 확인 불가)'
def render(items):
    return '<ol>'+''.join('<li><h3>'+anchor(highlight(i['title']),safe_link(i['link']))+'</h3><p>'+anchor(html.escape(i['cafename']),safe_link(i['cafeurl']))+'</p><p>'+highlight(i['description'])+'</p></li>' for i in items)+'</ol>' if items else '<p>검색 결과 없음</p>'
def page(q='',result=''):
    opts=''.join('<option'+(' selected' if v==q else '')+'>'+html.escape(v)+'</option>' for v in QUERIES)
    return '<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>네이버 카페 독립 검색</title><style>body{font:16px system-ui;margin:24px auto;padding:0 16px;max-width:850px;color:#14283c}li{padding:12px;border-bottom:1px solid #ddd}a{color:#075c39}select,button{font:inherit;padding:10px}h3{margin:0}</style><h1>네이버 카페 검색</h1><p>부산·울산 토지개발 · 네이버 반환 순서 · 게시일 미제공 · 별도 저장 없음</p><form method="post" action="/search"><label>검색어 <select name="q">'+opts+'</select></label> <button>검색</button></form>'+result+'</html>'
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send_page(self,s,status=200):
        b=s.encode(); self.send_response(status); self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Cache-Control','no-store, max-age=0'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def valid_host(self): return self.headers.get('Host')=='127.0.0.1:8765'
    def do_GET(self):
        if not self.valid_host() or self.path!='/': return self.send_page('Not found',404)
        self.send_page(page())
    def do_POST(self):
        if not self.valid_host() or self.path!='/search' or self.headers.get('Origin')!='http://127.0.0.1:8765': return self.send_page('Forbidden',403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=1024: raise ValueError()
            q=urllib.parse.parse_qs(self.rfile.read(n).decode())['q'][0]
            if q not in QUERIES: raise ValueError()
        except (ValueError,KeyError,UnicodeError): return self.send_page('Invalid request',400)
        try: self.send_page(page(q,render(search(q))))
        except urllib.error.HTTPError as e: self.send_page(page(q,'<p>네이버 API 응답 오류: HTTP '+str(e.code)+'</p>'),502)
        except Exception: self.send_page(page(q,'<p>검색 실패: 인증 설정 또는 네트워크를 확인하세요.</p>'),502)
if __name__=='__main__':
    if not all(os.getenv(k) for k in ('NAVER_CLIENT_ID','NAVER_CLIENT_SECRET')): raise SystemExit('환경변수 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET 필요')
    print('http://127.0.0.1:8765 (이 PC에서만 접속)'); HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
