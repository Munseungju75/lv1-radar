const fs=require('node:fs'),assert=require('node:assert/strict');
const s=fs.readFileSync('site/index.html','utf8').split('<script>')[1].split('</script>')[0];
new Function(s); // syntax only; no browser API execution
const activeGroups=new Function('valid',s.slice(s.indexOf('function activeGroups'),s.indexOf('function render'))+';return activeGroups') (i=>i.date>='2026-12-07'&&i.date<='2026-12-13');
const a={date:'2026-12-06',branches:['울산'],common:false,related:[{date:'2026-12-12',branches:['기장'],common:false,title:'후속 기사'}]};
const r=activeGroups([a]);assert.equal(r.length,1);assert.equal(r[0].title,'후속 기사');assert.deepEqual(r[0].branches,['기장']);assert.equal(activeGroups([{date:'2026-12-06',related:[]}]).length,0);assert.equal(a.related.length,1);console.log('UI logic tests: PASS');

const scoped={date:"2026-12-12",branches:["울산","기장"],common:true,member_branches:["울산"],member_common:false,related:[{date:"2026-12-06",branches:["기장"],common:false}]};assert.deepEqual(activeGroups([scoped])[0].branches,["울산"]);assert.equal(activeGroups([scoped])[0].common,false);console.log("Expired scope removal: PASS");
const valid=new Function('start','today',s.slice(s.indexOf('function valid('),s.indexOf('function eventToday'))+';return valid')('2026-02-23','2026-03-01');
assert.equal(valid({date:'2026-02-28'}),true);assert.equal(valid({date:'2026-02-30'}),false);assert.equal(valid({date:'20260228'}),false);assert.equal(valid({date:'2026-02-28',date_basis:'naver_provided'}),false);console.log('Strict calendar date: PASS');

assert.equal(valid({kind:'cafe',date:'2026-02-28'}),false);assert.equal(valid({kind:'cafe',date:'2026-02-28',date_basis:'original_verified'}),true);console.log('Verified cafe retention: PASS');

const latestDate=new Function('valid',s.slice(s.indexOf('function latestDate'),s.indexOf('function render'))+';return latestDate')(i=>i.date>='2026-12-07'&&i.date<='2026-12-13');
assert.equal(latestDate({date:'2026-12-08',related:[{date:'2026-12-12'},{date:'2026-12-14'}]}),'2026-12-12');console.log('Latest related publication sort: PASS');

const snapshotValid=new Function(s.slice(s.indexOf('function snapshotValid'),s.indexOf('async function fetchSnapshot'))+';return snapshotValid')();
const row={title:'사업',source:'신문',url:'https://example.com/a',date:'2026-12-12',kind:'news',status:'news',branches:['울산'],common:false};
assert.equal(snapshotValid({version:58,items:[row]}),true);assert.equal(snapshotValid({version:58,items:[null]}),false);assert.equal(snapshotValid({version:58,items:[{...row,related:[null]}]}),false);assert.equal(snapshotValid({version:58,items:[],diagnostics:{}}),false);console.log('Snapshot validation: PASS');

assert.equal(snapshotValid({version:60,items:[row]}),true);assert.equal(snapshotValid({version:60,items:[{...row,member_branches:'울산'}]}),false);assert.equal(snapshotValid({version:60,items:[{...row,member_common:'false'}]}),false);console.log('Grouped scope schema: PASS');
assert.equal(snapshotValid({version:61,items:[row]}),true);console.log('v61 snapshot compatibility: PASS');
assert.equal(snapshotValid({version:62,items:[row]}),true);console.log('v62 snapshot compatibility: PASS');

assert.equal(snapshotValid({version:63,items:[row]}),true);console.log('v63 snapshot compatibility: PASS');

assert.equal(snapshotValid({version:64,items:[row]}),true);
const staleSnapshot=new Function(s.slice(s.indexOf('function staleSnapshot'),s.indexOf('async function fetchSnapshot'))+';return staleSnapshot')();
const old={attempt:'2026-12-12T08:00:00+09:00'};
assert.equal(staleSnapshot(old,{attempt:null}),true);assert.equal(staleSnapshot(old,{attempt:'invalid'}),true);assert.equal(staleSnapshot(old,{attempt:'2026-12-11T08:00:00+09:00'}),true);assert.equal(staleSnapshot(old,{attempt:'2026-12-12T18:00:00+09:00'}),false);assert.equal(staleSnapshot({},old),false);console.log('Snapshot freshness: PASS');

assert.equal(snapshotValid({version:65,items:[row]}),true);console.log('v65 snapshot compatibility: PASS');

assert.equal(snapshotValid({version:66,items:[row]}),true);assert.equal(staleSnapshot({...old,retention_date:'2026-12-13'},{...old,retention_date:'2026-12-12'}),true);assert.equal(staleSnapshot({...old,retention_date:'2026-12-12'},{...old,retention_date:'2026-12-13'}),false);console.log('v66 retention freshness: PASS');

assert.equal(snapshotValid({version:67,items:[row]}),true);console.log("v67 compatibility: PASS");

assert.equal(snapshotValid({version:68,items:[row]}),true);console.log("v68 compatibility: PASS");

assert.equal(snapshotValid({version:69,items:[row]}),true);console.log("v69 compatibility: PASS");

assert.equal(snapshotValid({version:70,items:[row]}),true);assert.equal(valid({date:'2026-02-28',date_basis:'unknown'}),false);assert.equal(staleSnapshot({...old,retention_date:'2026-12-12'},old),true);console.log('v70 date evidence and retention guard: PASS');

assert.equal(snapshotValid({version:71,items:[row]}),true);console.log('v71 snapshot compatibility: PASS');

assert.equal(snapshotValid({version:72,items:[row]}),true);console.log('v72 snapshot compatibility: PASS');

assert.equal(snapshotValid({version:73,items:[row]}),true);console.log("v73 compatibility: PASS");

assert.equal(snapshotValid({version:74,items:[row]}),true);console.log('v74 compatibility: PASS');

assert.equal(snapshotValid({version:75,items:[row]}),true);console.log('v75 compatibility: PASS');

assert.equal(snapshotValid({version:76,items:[row]}),true);console.log('v76 compatibility: PASS');

assert.equal(snapshotValid({version:77,items:[row]}),true);console.log('v77 compatibility: PASS');

assert.equal(snapshotValid({version:78,items:[row]}),true);console.log('v78 compatibility: PASS');

assert.equal(snapshotValid({version:79,items:[row]}),true);console.log("v79 compatibility: PASS");

assert.equal(snapshotValid({version:80,items:[row]}),true);console.log("v80 compatibility: PASS");

assert.equal(snapshotValid({version:81,items:[row]}),true);console.log("v81 compatibility: PASS");

assert.equal(snapshotValid({version:82,items:[row]}),true);console.log('v82 compatibility: PASS');

assert.equal(snapshotValid({version:83,items:[row]}),true);console.log('v83 compatibility: PASS');

assert.equal(snapshotValid({version:84,items:[row]}),true);console.log('v84 compatibility: PASS');
assert.equal(snapshotValid({version:85,items:[row]}),true);console.log('v85 compatibility: PASS');

assert.equal(snapshotValid({version:86,items:[row]}),true);console.log('v86 compatibility: PASS');

assert.equal(snapshotValid({version:87,items:[row]}),true);console.log('v87 compatibility: PASS');

assert.equal(snapshotValid({version:88,items:[row]}),true);console.log('v88 compatibility: PASS');

assert.equal(snapshotValid({version:89,items:[row]}),true);console.log('v89 compatibility: PASS');

assert.equal(snapshotValid({version:90,items:[row]}),true);console.log('v90 compatibility: PASS');

assert.equal(snapshotValid({version:91,items:[row]}),true);console.log('v91 compatibility: PASS');

assert.equal(snapshotValid({version:92,items:[row]}),true);console.log('v92 compatibility: PASS');

assert.equal(snapshotValid({version:93,items:[row]}),true);console.log('v93 compatibility: PASS');

assert.equal(snapshotValid({version:94,items:[row]}),true);console.log('v94 compatibility: PASS');

assert.equal(snapshotValid({version:95,items:[row]}),true);console.log('v95 compatibility: PASS');

assert.equal(snapshotValid({version:96,items:[row]}),true);console.log('v96 compatibility: PASS');

assert.equal(snapshotValid({version:97,items:[row]}),true);console.log('v97 compatibility: PASS');

const futureSnapshot=new Function(s.slice(s.indexOf('function futureSnapshot'),s.indexOf('async function fetchSnapshot'))+';return futureSnapshot')();
const currentTime=Date.parse('2026-12-13T08:00:00+09:00');
assert.equal(futureSnapshot({retention_date:'2026-12-14'},'2026-12-13',currentTime),true);
assert.equal(futureSnapshot({attempt:'2026-12-13T09:00:00+09:00'},'2026-12-13',currentTime),true);
assert.equal(futureSnapshot({last_success:'2026-12-13T08:04:00+09:00'},'2026-12-13',currentTime),false);
assert.equal(futureSnapshot({retention_date:'2026-12-13',attempt:null},'2026-12-13',currentTime),false);
console.log('Future snapshot guard: PASS');
const orderFn=new Function('latestDate',s.slice(s.indexOf('function branchTitleOrder'),s.indexOf('function render'))+';return branchTitleOrder')(()=> '2026-12-12');
const orderRows=[{title:'가',branches:['울산']},{title:'나',branches:['부산남부']},{title:'가',branches:['부산남부']},{title:'가',branches:[],common:true},{title:'가',branches:['부산중부']}];
assert.deepEqual(orderRows.sort(orderFn).map(x=>[x.branches[0],x.title]),[['부산남부','가'],['부산남부','나'],['부산중부','가'],['울산','가'],[undefined,'가']]);console.log('Branch and Korean title order: PASS');

const fetchSnapshot=new Function(s.slice(s.indexOf('async function fetchSnapshot'),s.indexOf('let loading=false'))+';return fetchSnapshot')();
(async()=>{let calls=0;const result=await fetchSnapshot(async()=>{if(++calls===1)throw Error('network');return {ok:true,json:async()=>({items:[]})}},async()=>{},[50,50]);assert.deepEqual(result,{items:[]});assert.equal(calls,2);calls=0;await assert.rejects(fetchSnapshot(async()=>{calls++;throw Error('network')},async()=>{},[50,50,50]),/network/);assert.equal(calls,3);await assert.rejects(fetchSnapshot(async(url,{signal})=>new Promise((_,reject)=>signal.addEventListener('abort',()=>reject(new Error('abort')))),async()=>{},[5]),/응답시간 초과/);assert.equal(s.includes('상한 의심'),false);console.log('Fetch retry, timeout and readable warning: PASS')})().catch(e=>{console.error(e);process.exitCode=1});

const mapQuery=new Function(s.slice(s.indexOf('function mapQueries('),s.indexOf('function locationAction('))+';return mapQuery')();
assert.equal(mapQuery({title:"울산 동구 월봉사에 '전통문화체험관' 건립"}),'울산 동구 월봉사');
assert.equal(mapQuery({title:'울산, 올해 특교세 230억 확보…옛 삼호교 복구·장생포 도로 확장 탄력'}),'울산 삼호교');
assert.equal(mapQuery({title:'정부, 16조 4,000억원 기업투자 지원…당진·울산 AI 데이터센터 건립 속도'}),'');
assert.equal(mapQuery({title:'부산 강서구 명지동 123-4 부지 조성'}),'부산 강서구 명지동 123-4');
assert.equal(mapQuery({title:'울산 남구 삼산로 123 공장 신축'}),'울산 남구 삼산로 123');
assert.equal(mapQuery({title:'부산 북항 돔 아레나 건립 논의'}),'부산 북항');
assert.equal(mapQuery({title:'부산 강서구 산업단지 조성 추진'}),'부산 강서구');
assert.equal(mapQuery({title:'부산 강서구 명지동 123-4 및 부산 강서구 명지동 125 부지 조성'}),'부산 강서구 명지동 123-4');
assert.equal(mapQuery({title:'부산과 울산 월봉사 건립 논의'}),'');
assert.equal(mapQuery({title:'월봉사 건립'}),'');
assert.equal(mapQuery({title:'부산 강서구 명지동 123억 확보'}),'부산 강서구 명지동');
const mapQueries=new Function(s.slice(s.indexOf('function mapQueries('),s.indexOf('function locationAction('))+';return mapQueries')();
assert.deepEqual(mapQueries({title:'울산 도심공항터미널 유치',locations:['울산 태화강역','울산 신복교차로']}),['울산 태화강역','울산 신복교차로']);
assert.deepEqual(mapQueries({title:'울산 도심공항터미널 유치'}),[]);
assert.deepEqual(mapQueries({title:'울산 도심공항터미널 유치',locations:['https://evil.example']}),[]);
assert.equal(mapQueries({title:'부산 강서구 명지동 123-4 및 부산 강서구 명지동 125 부지 조성'}).length,2);
let links=[],nodes=[];const action=new Function('mapQueries','link','el',s.slice(s.indexOf('function locationAction('),s.indexOf('function branchTitleOrder'))+';return locationAction')(mapQueries,(...args)=>links.push(args),(tag,text)=>{const n={tag,text,setAttribute(){}};nodes.push(n);return n});
action({title:'울산 공장 신축'},{});assert.equal(nodes[0].disabled,true);assert.equal(links.length,0);action({title:'울산 동구 월봉사 건립'},{});assert.equal(links[0][1],'https://map.naver.com/p/search/'+encodeURIComponent('울산 동구 월봉사'));assert.ok(!s.includes("map.naver.com/p/search/'+encodeURIComponent(i.title)"));console.log('Location evidence and disabled action: PASS');

action({title:'울산 도심공항터미널',locations:['울산 태화강역','울산 신복교차로']},{});assert.equal(links.length,3);assert.equal(nodes.some(n=>n.text==='위치 2곳 보기'),true);console.log('Multiple locations: PASS');

const newestOrder=new Function('latestDate',s.slice(s.indexOf('function branchTitleOrder'),s.indexOf('function render'))+';return latestOrder')(i=>[i.date,...(i.related||[]).map(r=>r.date)].sort().at(-1));
const freshnessRows=[{title:'가',branches:['부산남부'],date:'2026-12-09'},{title:'나',branches:['울산'],date:'2026-12-14'},{title:'다',branches:['기장'],date:'2026-12-10',related:[{date:'2026-12-13'}]}];
assert.deepEqual(freshnessRows.sort(newestOrder).map(x=>x.title),['나','다','가']);
assert.ok(s.includes('최신 관련 보도:'));assert.ok(s.includes('오늘자 수집 기사 없음'));assert.ok(s.includes('최신 수집자료 보기'));assert.ok(fs.readFileSync('site/index.html','utf8').includes('id="independentCafe"'));console.log('Freshness and independent cafe: PASS');

assert.deepEqual(mapQueries({title:'부산 영도 중리산 관광단지 조성',locations:['부산 영도구 중리산']}),['부산 영도구 중리산']);
assert.equal(mapQuery({title:'부산 강서구 명지동 51만㎡ 물류단지 조성'}),'부산 강서구 명지동');
assert.equal(mapQuery({title:'부산 강서구 명지동 510,000㎡ 물류단지 조성'}),'부산 강서구 명지동');
links.length=0;nodes.length=0;action({title:'부산 영도 관광단지 조성',related:[{title:'부산 영도 중리산 관광단지 조성',locations:['부산 영도구 중리산']}]},{});assert.equal(links.length,1);assert.equal(links[0][1],'https://map.naver.com/p/search/'+encodeURIComponent('부산 영도구 중리산'));console.log('Project group location and area guard: PASS');


// 2026-12-19: title-based location query expansion, without inventing parcel numbers.
const suppliedLocationTitles=[
 ['김상욱 울산시장 남신항 에너지허브 2단계 조성 등 7대 현안 정부 지원 건의',['울산 남신항']],
 ['울산 남구 ‘옥동 어울림복합센터’ 첫 삽... 원도심 활성화 거점 조성',['울산 남구 옥동 어울림복합센터','울산 남구 옥동']],
 ['울산 남구 홈플러스 부지 주상복합 건립 통과',['울산 남구 홈플러스']],
 ['울산 동구 서부동·북구 염포동 일원에 자동차산단 조성…52만㎡ 규모',['울산 동구 서부동','울산 북구 염포동']],
 ['울산, 올해 특교세 230억 확보…옛 삼호교 복구·장생포 도로 확장 탄력',['울산 삼호교','울산 장생포']],
 ['울산시 자동차 일반산단 18일 착공…2660억원 투입',['울산 친환경 자동차 일반산업단지']],
 ['울산시, 친환경차 일반산업단지 착공',['울산 친환경 자동차 일반산업단지']],
 ['HD현대일렉트릭, 울산 전력변압기·발전기 신공장 건립',['울산 HD현대일렉트릭']]
];
for(const [title,expected] of suppliedLocationTitles)assert.deepEqual(mapQueries({title}),expected,title);
console.log('Eight user-provided title location cases: PASS');
assert.deepEqual(mapQueries({title:'울산 남구 삼산동·달동 일원 도로 확장'}),['울산 남구 삼산동','울산 남구 달동']);
assert.deepEqual(mapQueries({title:'부산 기장군 정관읍 달산리 100번지 공장 신축'}),['부산 기장군 정관읍 달산리 100번지']);
assert.deepEqual(mapQueries({title:'부산 사직야구장 재건축'}),['부산 사직야구장']);
assert.deepEqual(mapQueries({title:'부산 강서구 명지동 및 울산 남구 삼산동 보상 추진'}),['부산 강서구 명지동','울산 남구 삼산동']);
assert.deepEqual(mapQueries({title:'옥동 어울림복합센터 건립',branches:['울산'],common:false}),['울산 어울림복합센터','울산 옥동']);
assert.deepEqual(mapQueries({title:'서울 본사 공장 신축',branches:['울산'],common:false}),[]);
assert.deepEqual(mapQueries({title:'울산 공장 신축'},true),[]);
assert.equal(mapQueries({title:'울산 남구 홈플러스 부지 주상복합 건립'},true)[0].kind,'business');
assert.equal(mapQueries({title:'부산 강서구 산업단지 조성'},true)[0].kind,'region');
assert.equal(mapQueries({title:'부산 강서구 명지동 510,000㎡ 산업단지 조성'},true)[0].kind,'area');
assert.equal(mapQueries({title:'부산 강서구 명지동 123-4 산업단지 조성'},true)[0].kind,'address');
links.length=0;nodes.length=0;action({title:'울산 남구 홈플러스 부지 주상복합 건립'},{});assert.equal(links[0][0],'참고 위치 검색 ↗');assert.equal(links[0][1],'https://map.naver.com/p/search/'+encodeURIComponent('울산 남구 홈플러스'));
links.length=0;nodes.length=0;action({title:'울산 남구 산업단지 조성'},{});assert.equal(links[0][0],'지역 검색 ↗');
links.length=0;nodes.length=0;action({title:'울산 동구 서부동·북구 염포동 일원에 자동차산단 조성'},{});assert.equal(links.length,2);
links.length=0;nodes.length=0;action({title:'울산 남구 산업단지 조성',related:[{title:'울산 남구 삼산동 산업단지 조성'}]},{});assert.equal(links.length,1);assert.equal(links[0][1],'https://map.naver.com/p/search/'+encodeURIComponent('울산 남구 삼산동'));
const page=fs.readFileSync('site/index.html','utf8');
assert.ok(page.indexOf('기사 누락 가능 · 타 신문 적극 검색 ↗')<page.indexOf('id="health"'));
assert.ok(page.includes('누락된 기사가 있을 수 있으니 다른 신문도 적극적으로 검색해 주세요.'));
const notice=page.match(/<aside class="search-notice"[\s\S]*?<\/aside>/)[0];assert.ok(!/<p>|<strong>|<small>/.test(notice));assert.ok(/\.search-notice\{[^}]*white-space:nowrap/.test(page));
assert.ok(page.includes('id="pressJump" href="#pressPanel"'));assert.ok(page.includes('id="pressPanel"'));assert.ok(page.includes("p.open=true;p.scrollIntoView"));
console.log('Location confidence, grouped links and newspaper reminder: PASS');

assert.equal(mapQuery({title:'울산 삼산로 123 공장 신축'}),'울산 삼산로 123');
assert.equal(mapQuery({title:'울산 옥동 123-4 부지 조성'}),'울산 옥동 123-4');
assert.equal(mapQuery({title:'울산 옥동 51만㎡ 개발'}),'울산 옥동');
assert.ok(s.includes('전체 언론사 최신 뉴스 : '));console.log('Address without district and all-media search: PASS');
