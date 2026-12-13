"""Offline real Chromium smoke checks; synthetic data only, never modifies site/data.json.
Requires Python playwright and Chromium (or installed Playwright Chromium).
"""
import datetime as dt
import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parent / 'site'
KST = dt.timezone(dt.timedelta(hours=9))
now = dt.datetime.now(KST)
day = now.date()
def row(title, branch, *, age=0, kind='news', status='news', common=False):
    return dict(title=title, source='검증용 출처', url='https://example.com/'+str(len(title))+str(age), date=(day-dt.timedelta(days=age)).isoformat(), kind=kind, status=status, branches=[branch] if branch else [], common=common, date_basis='original_verified' if kind=='cafe' else 'google_feed', first_seen=day.isoformat(), related=[])

def main():
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(ROOT)))
    thread=Thread(target=server.serve_forever,daemon=True);thread.start()
    address=f'http://127.0.0.1:{server.server_port}'
    news=row('시험용 부산 개발사업','부산남부'); news['related']=[row('시험용 관련 보도','부산남부')]
    payload=dict(version=97,attempt=now.isoformat(),last_success=now.isoformat(),retention_date=day.isoformat(),naver=True,diagnostics=[],items=[news,row('시험용 울산 개발사업','울산'),row('시험용 공통 사업','',common=True),row('시험용 카페 게시물','부산남부',kind='cafe'),row('시험용 만료 기사','부산남부',age=7),row('시험용 제외 기사','부산남부',status='excluded'),row('시험용 타관할 제외','울산',status='excluded')])
    try:
        with sync_playwright() as p:
            path=os.getenv('CHROMIUM_PATH')
            browser=p.chromium.launch(**({'executable_path':path} if path else {}))
            for width,height in [(1280,800),(390,844)]:
                page=browser.new_page(viewport=dict(width=width,height=height),timezone_id='Asia/Seoul'); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                page.route('**/data.json',lambda route:route.fulfill(json=payload))
                page.goto(address+'/?branch=south');expect(page.locator('article')).to_have_count(3)
                expect(page.get_by_text('시험용 울산 개발사업',exact=True)).to_have_count(0)
                expect(page.get_by_text('시험용 만료 기사',exact=True)).to_have_count(0)
                page.get_by_text('제외 자료 확인 · 과잉 필터링 점검',exact=True).click();expect(page.locator('#excluded')).to_contain_text('시험용 제외 기사')
                expect(page.locator('#excluded')).not_to_contain_text('시험용 타관할 제외')
                page.get_by_text('관련 보도 1건',exact=True).click();expect(page.get_by_text('시험용 관련 보도 · 검증용 출처',exact=True)).to_be_visible()
                page.get_by_role('button',name='카페(게시일 확인)',exact=True).click();expect(page.locator('article')).to_have_count(1)
                page.get_by_role('button',name='전체',exact=True).click();page.locator('#search').fill('부산 개발사업');expect(page.locator('article')).to_have_count(1)
                page.locator('#search').fill('');page.get_by_role('button',name='울산',exact=True).click();expect(page.locator('article')).to_have_count(2)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'horizontal overflow'
                assert not errors,errors
                print(f'Chromium {width}x{height}: branch, common, retention, excluded, related, cafe, search, layout PASS')
                page.close()
            page=browser.new_page();page.goto(address);expect(page.locator('#health')).to_contain_text('아직 자동수집 미실행');expect(page.locator('#items')).to_contain_text('아직 정상 수집 자료가 없습니다');print('Chromium actual starter JSON: PASS');browser.close()
    finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':main()
