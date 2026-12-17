const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const path = require('node:path');

function page() {
  const elements = new Map();
  const element = id => {
    if (!elements.has(id)) elements.set(id, {innerHTML:'',textContent:'',hidden:true,disabled:false,
      addEventListener(){},querySelectorAll(){return [];}});
    return elements.get(id);
  };
  const context = vm.createContext({URL,Date,AbortSignal,console,location:{hash:'#overview'},
    document:{activeElement:null,querySelector:element,querySelectorAll:()=>[],addEventListener(){}},
    window:{addEventListener(){},scrollTo(){}},setInterval(){},
    fetch:()=>new Promise(()=>{})});
  vm.runInContext(fs.readFileSync(path.join(__dirname,'../web/status.js'),'utf8'),context);
  return context;
}

test('account menu renders observed profile safely and links both logout stages',()=>{
  const c=page();
  const html=vm.runInContext(`accountMenu({preferredUsername:'<master>',user:'subject-1'},'https://auth.example.test')`,c);
  assert.match(html,/&lt;master&gt;/);assert.doesNotMatch(html,/<master>/);
  assert.match(html,/subject-1/);assert.match(html,/aria-label="Account menu"/);
  assert.match(html,/https:\/\/auth.example.test\/account/);
  assert.match(html,/oauth2\/sign_out\?rd=https%3A%2F%2Fauth.example.test%2Faccount%2Flogout/);
});

test('independent apps retain the same account-menu style contract',()=>{
  const styles=['../web/home.css','../../home-access/src/HomeAccess/wwwroot/assets/account.css'].map(file=>
    fs.readFileSync(path.join(__dirname,file),'utf8').split('/* Account menu contract:')[1].split('\n')[1].trim());
  assert.equal(styles[0],styles[1]);
});

test('stale observations cannot present a retained ready workload as healthy',()=>{
  const c=page();
  vm.runInContext(`snapshot={generatedAt:new Date().toISOString(),sources:{deployments:{ok:true},pods:{ok:true}}}; lastSuccess=0;`,c);
  const badge=vm.runInContext(`workloadBadge({kind:'Deployment',ready:1,desired:1,healthy:true})`,c);
  assert.match(badge,/Stale/);
  assert.doesNotMatch(badge,/1 \/ 1 ready/);
});

test('a stalled backend is stale even when HTTP requests still succeed',()=>{
  const c=page();
  vm.runInContext(`snapshot={generatedAt:new Date(Date.now()-60000).toISOString(),sources:{nodes:{ok:true}}}; lastSuccess=Date.now();`,c);
  assert.equal(vm.runInContext(`groupFresh('nodes')`,c),false);
});

test('discovered descriptions and URLs cannot inject HTML or script protocols',()=>{
  const c=page();
  const html=vm.runInContext(`serviceCard({name:'new-service',namespace:'new-app',description:'<img src=x onerror=alert(1)>',primaryUrl:'javascript:alert(1)',urls:[],readyEndpoints:1})`,c);
  assert.doesNotMatch(html,/<img|href="javascript:/);
  assert.match(html,/&lt;img/);
});

test('live refresh does not replace a configuration page while someone reads it',async()=>{
  const c=page();
  c.fetch=async()=>({ok:true,json:async()=>({nodes:[],services:[],generatedAt:new Date().toISOString(),sources:{}})});
  vm.runInContext(`location.hash='#configuration/bootstrap%2Fk3s.yml'; globalThis.renders=0; render=()=>{globalThis.renders++;};`,c);
  await vm.runInContext('refresh()',c);
  assert.equal(c.renders,0);
});

test('security evidence is escaped and unknown remains explicit',()=>{
  const c=page();
  vm.runInContext(`snapshot={security:{scope:'Limited scope',counts:{urgent:0,update:0,unknown:1},items:[],workItems:[{id:'SEC-test',component:'<img src=x>',target:'test',status:'open',assessment:'unknown',notes:['Missing evidence'],advisories:[]}]}}`,c);
  const html=vm.runInContext('securityPanel()',c);
  assert.match(html,/Not assessed/);
  assert.match(html,/&lt;img/);
  assert.doesNotMatch(html,/<img/);
});

test('fetch failure pill escalates prolonged failures and preserves unknown success',()=>{
  const c=page();
  const html=vm.runInContext(`fetchStatus({fetches:[{component:'Test',source:'releases',error:'<private>',prolonged:true,stalled:false,stale:true}],collection:{}})`,c);
  assert.match(html,/1 source fetches failed/);
  assert.match(html,/badge bad/);
  assert.match(html,/Never recorded/);
  assert.match(html,/&lt;private&gt;/);
});

test('standalone DNS cannot look healthy after the host stops reporting',()=>{
  const c=page();
  vm.runInContext(`lastSuccess=Date.now(); snapshot={generatedAt:new Date().toISOString(),standaloneHosts:[{name:'pi',available:false,service:'active',dns:{udp:true,tcp:true,publicLookup:true}}]};`,c);
  assert.match(vm.runInContext('standaloneHosts()',c),/Unavailable \/ stale/);
  assert.doesNotMatch(vm.runInContext('standaloneHosts()',c),/>Answering</);
  vm.runInContext(`snapshot.standaloneHosts[0].available=true;snapshot.standaloneHosts[0].observedAt=new Date().toISOString();`,c);
  assert.match(vm.runInContext('standaloneHosts()',c),/>Answering</);
  vm.runInContext('snapshot.standaloneHosts[0].dns=null;',c);
  assert.match(vm.runInContext('standaloneHosts()',c),/Needs review/);
});

function discoveredCluster(c) {
  vm.runInContext(`lastSuccess=Date.now(); snapshot={generatedAt:new Date().toISOString(),
    sources:Object.fromEntries(['nodes','pods','metrics','deployments','statefulsets','daemonsets','ingresses','endpoints'].map(k=>[k,{ok:true}])),
    nodes:[{name:'control',role:'control plane',ready:true,capacity:{memory:'8Gi'},allocatable:{}}],
    workloads:[{namespace:'kube-system',name:'dns',kind:'Deployment',healthy:true,pods:[{node:'control'}]}],
    services:[],standaloneHosts:[],host:{observedAt:new Date().toISOString(),dns:{udp:true,tcp:true,upstream:true}}};`,c);
}

test('overview presents hierarchy, health and a labelled agent interpretation without a security table',()=>{
  const c=page(); discoveredCluster(c);
  const html=vm.runInContext('overview()',c);
  assert.match(html,/Structure &amp; placement/);
  assert.match(html,/#architecture\/control/);
  assert.match(html,/kube-system/);
  assert.match(html,/1 \/ 1 ready/);
  assert.match(html,/Configured access path/);
  assert.match(html,/not measured traffic/);
  assert.match(html,/Operations review/);
  assert.ok(html.indexOf('Operations review')>html.indexOf('Current cluster health'));
  assert.ok(html.indexOf('Operations review')<html.indexOf('Structure &amp; placement'));
  assert.doesNotMatch(html,/security-panel|Agent review input|remediation work list|security-table/);
});

test('agent review renders untrusted prose safely and exposes stale and failed attempts',()=>{
  const c=page();
  vm.runInContext(`snapshot={review:{status:'available',stale:true,text:'<img onerror=alert(1)>',attempt:{ok:false}}};`,c);
  const html=vm.runInContext('reviewPanel()',c);
  assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img/);
  assert.match(html,/Stale review/);assert.match(html,/Latest attempt failed/);
  assert.match(html,/role="alert"/);
});

test('review scheduler overdue warning exposes backend reason safely',()=>{
  const c=page();
  vm.runInContext(`snapshot={review:{status:'available',refreshStatus:'overdue',refreshProblem:'<img> Hourly attempt overdue',text:'Prior summary'}};`,c);
  const html=vm.runInContext('reviewPanel()',c);
  assert.match(html,/role="alert"/);assert.match(html,/Hourly attempt overdue/);
  assert.match(html,/&lt;img&gt;/);assert.doesNotMatch(html,/<img>/);
});

test('a successful publication supersedes an older failed attempt',()=>{
  const c=page();
  vm.runInContext(`snapshot={review:{status:'available',refreshStatus:'available',attempt:{ok:false},text:'Current summary'}};`,c);
  assert.doesNotMatch(vm.runInContext('reviewPanel()',c),/role="alert"|Refresh failed/);
});

test('observability history keeps missing data unknown and Grafana frames load automatically',()=>{
  const c=page();discoveredCluster(c);
  vm.runInContext(`snapshot.observability={generatedAt:new Date().toISOString(),stale:true,windowStart:new Date().toISOString(),windowEnd:new Date().toISOString(),points:[{at:new Date().toISOString(),samples:5,nodes:'up',workloads:'up',web:'up',dns:'up'}]};`,c);
  const graph=vm.runInContext('statusHistory()',c);
  assert.match(graph,/history is stale/);assert.match(graph,/fill="#d5d9df"/);
  assert.match(graph,/Open in Grafana/);
  assert.match(graph,/Service errors/);
  const html=vm.runInContext('observabilityView()',c);
  assert.equal((html.match(/<iframe[^>]+\ssrc="https:\/\/grafana.apps.home.arpa/g)||[]).length,4);
  assert.match(html,/refresh=1m/);
  assert.doesNotMatch(html,/id="grafana-panels"[^>]+hidden/);
  assert.match(html,/Return to this tab/);
  assert.equal((html.match(/panelId=\d&amp;from=now-24h/g)||[]).length,4);
  assert.doesNotMatch(html,/orgId=1|Editor access/);
});

test('review citations become readable links to the exact report evidence while prose stays escaped',()=>{
  const c=page();
  vm.runInContext(`snapshot={review:{status:'available',reportId:'R-test',evidenceIds:['H-status','H-history'],text:'<img> Ready [H-status]. Recovered [H-history]. Unknown [H-invented].'}};`,c);
  const html=vm.runInContext('reviewPanel()',c);
  assert.match(html,/&lt;img&gt;/);assert.doesNotMatch(html,/<img>/);
  assert.match(html,/reportId=R-test&amp;evidenceId=H-status[^>]*>Current checks<\/a>/);
  assert.match(html,/evidenceId=H-history[^>]*>Recent history<\/a>/);
  assert.doesNotMatch(html,/\[H-status\]|\[H-history\]/);
  assert.match(html,/\[H-invented\]/);
  assert.doesNotMatch(html,/evidenceId=H-invented/);
});

test('review time markers format durations and advance only ages from the report timestamp',()=>{
  const c=page();
  const html=vm.runInContext(`reviewText('Recovered [seconds:2684] ago; window [seconds:3600]. <img>',{reportGeneratedAt:new Date(Date.now()-3600000).toISOString()})`,c);
  assert.match(html,/>1 hour 45 minutes<\/span> ago/);
  assert.match(html,/>1 hour<\/span>\./);
  assert.match(html,/&lt;img&gt;/);
  assert.doesNotMatch(html,/\[seconds:/);
  assert.equal(vm.runInContext('reviewDuration(0)',c),'0 seconds');
  assert.equal(vm.runInContext('reviewDuration(59)',c),'59 seconds');
  assert.equal(vm.runInContext('reviewDuration(3599)',c),'1 hour');
  assert.equal(vm.runInContext('reviewDuration(93600)',c),'1 day 2 hours');
  assert.match(vm.runInContext(`reviewText('[seconds:-1] [seconds:abc]',{})`,c),/\[seconds:-1\]/);
  const legacy=vm.runInContext(`reviewText('About 2684 seconds ago; 1401 seconds before the snapshot.',{})`,c);
  assert.match(legacy,/>45 minutes<\/span> ago/);
  assert.match(legacy,/>23 minutes<\/span> before/);
});

test('failed workload sources and stale endpoint sources cannot show passing summaries',()=>{
  const c=page(); discoveredCluster(c);
  vm.runInContext(`snapshot.sources.daemonsets.ok=false;snapshot.sources.endpoints.ok=false;`,c);
  const html=vm.runInContext('healthTiles()',c);
  assert.match(html,/Workloads<\/span><strong>Unknown/);
  assert.match(html,/Web services<\/span><strong>Unknown/);
});

test('security table filters backend tasks and escapes agent-authored notes',()=>{
  const c=page();
  vm.runInContext(`snapshot={security:{workItems:[
    {id:'SEC-one',component:'Ubuntu packages',package:'one',node:'host1',target:'host1',assessment:'urgent',status:'blocked',notes:[],advisories:[],blocker:'<img onerror=alert(1)>'},
    {id:'SEC-two',component:'Ubuntu packages',package:'two',node:'host2',target:'host2',assessment:'urgent',status:'open',notes:[],advisories:[]}
  ]}};securityFilters={query:'one',state:'blocked',node:'host1'};`,c);
  const html=vm.runInContext('securityTable()',c);
  assert.match(html,/SEC-one/);assert.doesNotMatch(html,/SEC-two/);
  assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img/);
});

test('Observability polling preserves loaded iframe elements while refreshing health',()=>{
  const c=page();
  vm.runInContext(`
    location.hash='#observability';
    globalThis.panels={};
    globalThis.frames=[{src:'https://grafana.apps.home.arpa/d-solo/nail-soup?panelId=1'}];
    view.querySelector=selector=>selector==='#grafana-panels'?panels:null;
    document.querySelector('#grafana-panels').querySelectorAll=()=>frames;
    document.querySelector('#load-grafana').addEventListener=(event,handler)=>{globalThis.loadPanels=handler;};
    bind();loadPanels();
    globalThis.loadedFrame=frames[0];
    Object.defineProperty(view,'innerHTML',{set(){throw new Error('Polling replaced the page and its frames');}});
    statusHistory=()=>'<p>New health observation</p>';
    observabilityComponents=()=>'<p>New component observation</p>';
    render();render();
  `,c);
  assert.equal(vm.runInContext('frames[0]===loadedFrame',c),true);
  assert.match(vm.runInContext('loadedFrame.src',c),/panelId=1/);
  assert.match(c.document.querySelector('#observability-history').innerHTML,/New health observation/);
  assert.match(c.document.querySelector('#observability-components').innerHTML,/New component observation/);
  // Retrying after a separate Grafana sign-in must still work without reloading Nexus.
  vm.runInContext("loadPanels();",c);
  assert.match(vm.runInContext('loadedFrame.src',c),/panelId=1/);
});

test('failed and overdue reviews render retained content and publication timestamps',()=>{
  for(const status of ['failed','overdue']) {
    const c=page();
    c.report={status:'available',refreshStatus:status,stale:true,generatedAt:'2026-12-12T10:00:00Z',text:'Retained review',attempt:{lastAttemptAt:'2026-12-12T12:00:00Z',ok:false},refreshProblem:'Validation failed'};
    const html=vm.runInContext('snapshot={review:report}; reviewPanel()',c);
    assert.match(html,/Last successful publication:/);
    assert.match(html,/Last attempt:/);
    assert.match(html,/Retained review/);
    assert.match(html,/Validation failed/);
    assert.match(html,/role="alert"/);
  }
});


test('latest assessment highlights formatting issues and unresolved tags with agent styling',()=>{
  const c=page();
  c.report={status:'available',refreshStatus:'available',text:'Latest <img> [H-status] [unknown tag] [seconds:abc]',reportId:'R-new',evidenceIds:['H-status'],formatIssues:['Unresolved <tag>']};
  const html=vm.runInContext('snapshot={review:report};reviewPanel()',c);
  assert.match(html,/Assessment formatting issues/);
  assert.match(html,/Latest &lt;img&gt;/);assert.doesNotMatch(html,/<img>/);
  assert.match(html,/Unresolved &lt;tag&gt;/);
  assert.match(html,/class="agent-stars"/);
  assert.match(html,/review-tag-issue[^>]*>\[unknown tag\]/);
  assert.match(html,/review-tag-issue[^>]*>\[seconds:abc\]/);
  assert.match(html,/evidenceId=H-status/);
  assert.doesNotMatch(html,/prior summary retained|Review refresh failed/);
});


test('service-error detail separates routine logs from active failures and escapes names',()=>{
  const c=page();c.history={currentServiceErrors:{policyVersion:2,observedAt:new Date().toISOString(),coverage:{logs:true,pods:true,scheduledServices:true},unexpectedLogCount:1,routineLogCount:2,unexpectedLogsByService:{'app/<api>':1},routineLogsByService:{'home-observability/tempo':2},podErrorsByService:{'app/worker':1}}};
  const html=vm.runInContext('serviceErrorDetails(history,false)',c);
  assert.match(html,/1 non-routine logs/);assert.match(html,/2 routine messages/);
  assert.match(html,/app\/&lt;api&gt;/);assert.match(html,/failed \/ blocked pods/);
  assert.match(html,/other error logs/);assert.match(html,/known routine messages/);
  assert.doesNotMatch(html,/<api>/);
  assert.match(vm.runInContext('serviceErrorDetails(history,true)',c),/unavailable or stale/);
});


test('active badge excludes verified and closed records while history remains accessible',()=>{
  const c=page();
  vm.runInContext(`snapshot={generatedAt:new Date().toISOString(),security:{workItems:[{id:'one',status:'open',resolutionVerified:false},{id:'two',status:'open',resolutionVerified:true},{id:'three',status:'closed',resolutionVerified:true}]}};snapshot.security.workItems=snapshot.security.workItems.map(r=>({...r,advisories:[],notes:[],activity:[]}));lastSuccess=Date.now();updateSecurityNotice();`,c);
  assert.equal(vm.runInContext(`document.querySelector('#security-count').textContent`,c),'1');
  const html=vm.runInContext('securityPanel()',c);
  assert.match(html,/1 active findings/);assert.match(html,/All statuses/);
});

test('omitted checks stay distinct from configured failures',()=>{
  const c=page();
  vm.runInContext(`lastSuccess=Date.now(); snapshot={generatedAt:new Date().toISOString(),host:{observedAt:new Date().toISOString(),dns:{configured:false}},review:{status:'disabled'}}`,c);
  for(const name of ['healthTiles','hostRows','reviewPanel']) assert.match(vm.runInContext(name+'()',c),/Not configured/);
  vm.runInContext('snapshot.host.dns={udp:false,tcp:false}',c);
  assert.match(vm.runInContext('hostRows()',c),/Check failed/);
  assert.match(vm.runInContext('healthTiles()',c),/Needs attention/);
});

test('returning from Grafana retries frames once without a polling reload',()=>{
  const c=page();
  vm.runInContext(`
    view.querySelectorAll=selector=>selector==='a[target="_blank"]'?[{href:grafanaUrl+'/',addEventListener:(event,fn)=>globalThis.follow=fn}]:[];
    window.addEventListener=(event,fn,options)=>{if(event==='focus'&&options.once) globalThis.returned=fn;};
    let reloads=0;
    document.querySelector('#grafana-panels').querySelectorAll=()=>[{set src(value){reloads++;}}];
    bind(); follow(); returned();
  `,c);
  assert.equal(vm.runInContext('reloads',c),1);
});
