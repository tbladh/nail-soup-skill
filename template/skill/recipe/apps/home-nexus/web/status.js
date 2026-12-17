'use strict';
const view = document.querySelector('#view');
let snapshot = null, catalog = [], configs = null, lastSuccess = 0, refreshing = false;
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const safeUrl = url => { try { const u = new URL(url); return ['https:','http:'].includes(u.protocol) ? esc(u.href) : '#'; } catch { return '#'; } };
const timestamp=v=>v?`${esc(age(v))} (${esc(new Date(v).toLocaleString())})`:'Never recorded';
const age = value => { if(!value)return 'unknown'; const secs = Math.max(0, (Date.now() - new Date(value).getTime()) / 1000); return Number.isFinite(secs) ? secs < 60 ? `${Math.floor(secs)}s ago` : secs < 3600 ? `${Math.floor(secs/60)}m ago` : `${Math.floor(secs/3600)}h ago` : 'unknown'; };
const badge = (label,state='up') => `<span class="badge ${state==='up'?'':esc(state)}"><span class="dot ${state==='bad'?'bad':state==='warn'?'warn':state==='neutral'?'neutral':''}"></span>${esc(label)}</span>`;
const tech = ids => ids.map(id => `<a class="pill" href="#technology/${esc(id)}">${esc(catalog.find(t=>t.id===id)?.name || id)}</a>`).join('');
const title = (eyebrow,heading,description) => `<section class="hero"><div class="hero-row"><div><p class="eyebrow">${esc(eyebrow)}</p><h1>${heading}</h1><p class="lede">${description}</p></div><span class="hero-tag">Home LAN / Read-only observations</span></div></section>`;
const section = (heading,extra='') => `<div class="section-title"><h2>${esc(heading)}</h2>${extra}</div>`;
const unknown = text => `<div class="empty">${esc(text)}</div>`;
function quantity(value) { const m = String(value??'').match(/^([\d.]+)([A-Za-z]*)$/); if(!m) return null; return +m[1]*({n:1e-9,u:1e-6,m:1e-3,Ki:1024,Mi:1024**2,Gi:1024**3,Ti:1024**4,k:1e3,M:1e6,G:1e9,T:1e12}[m[2]]??1); }
const gib = value => { const n=quantity(value); return n===null ? 'Unknown' : `${(n/1024**3).toFixed(1)} GiB`; };
const meter = (used,total) => { const a=quantity(used),b=quantity(total); return a===null||!b ? '' : `<div class="meter"><i style="width:${Math.min(100,a/b*100).toFixed(1)}%"></i></div>`; };
const snapshotFresh = () => lastSuccess && Date.now()-lastSuccess<45000 && snapshot?.generatedAt && Date.now()-Date.parse(snapshot.generatedAt)<45000;
const groupFresh = key => Boolean(snapshotFresh() && snapshot?.sources?.[key]?.ok);
const metricFresh = node => groupFresh('metrics') && node.usage.timestamp && Date.now()-Date.parse(node.usage.timestamp)<120000;
const hostFresh = () => snapshotFresh() && snapshot?.host?.observedAt && Date.now()-Date.parse(snapshot.host.observedAt)<90000;
const serviceInfo = {
  'grafana':['Grafana','Sign-in required for dashboards, Explore, logs, metrics and traces.','G'],
  'home-portal':['Home nexus','The overview, architecture and field guide you are reading.','h.'],
  'trust-downloads':['Certificate trust','Enroll computers and phones under the existing home CA.','CA'],
  headlamp:['Headlamp','Inspect workloads and resources with your existing login.','H'],
  echo:['Demo application','A two-replica workload for testing ingress and replacement.','↗']
};

function serviceCard(s) {
  const info=serviceInfo[s.name] || [s['display-name']||s.name,s.description||'Discovered automatically from Kubernetes ingress routes.','↗'];
  const appTech=(s.technologies||'').split(',').map(id=>id.trim()).filter(id=>catalog.some(t=>t.id===id));
  const p=s.probe || {}, fresh=groupFresh('ingresses')&&groupFresh('endpoints');
  const state=!fresh?'neutral':['up','protected'].includes(p.state)?(p.certificateDaysRemaining<14?'warn':'up'):'bad';
  const label=!fresh?'Stale':p.certificateDaysRemaining<14?'Certificate expiring':p.state==='protected'?(s.networkRestricted?'Network restricted':'Login protected'):p.state==='up'?'Responding':p.state==='unreachable'?'Unreachable':'Check failed';
  return `<article class="card"><div class="card-head"><div class="service-icon">${esc(info[2])}</div>${badge(label,state)}</div><h3><a href="${safeUrl(s.primaryUrl)}" target="_blank" rel="noopener">${esc(info[0])} ↗</a></h3><p>${esc(info[1])}</p>${appTech.length?`<div class="pills">${tech(appTech)}</div>`:""}<a class="service-address" href="${safeUrl(s.primaryUrl)}">${esc(s.primaryUrl)}</a><div class="card-bottom"><div class="links">${s.urls.filter(u=>u!==s.primaryUrl&&(u.startsWith('https:')||s.name==='trust-downloads')).map(u=>`<a href="${safeUrl(u)}">${u.includes('.local')?(u.startsWith('https:')?'.local HTTPS':'.local HTTP'):u.startsWith('http:')?'HTTP bootstrap':'HTTPS'}</a>`).join('')}</div><span class="caption">${p.state==='protected'?'Route denial observed; application response not checked; ':''}${esc(s.readyEndpoints)} ready backend${s.readyEndpoints===1?'':'s'}${p.certificateDaysRemaining!==undefined?` · TLS ${esc(p.certificateDaysRemaining)}d`:''}</span></div></article>`;
}

function hostRows() {
  if(!hostFresh()) return unknown('Host observations are unavailable or stale. No host service is assumed healthy.');
  const h=snapshot.host,s=h.services||{},b=s.backup||s.services?.backup||{},last=b.lastExitEpoch?new Date(b.lastExitEpoch*1000):null;
  const backupOk=b.Result==='success'&&last&&Date.now()-last<36*3600000;
  return `<div class="row"><div>LAN DNS<small>Host query over UDP and TCP · ${esc(age(h.observedAt))}</small></div>${h.dns?.configured===false?badge('Not configured','neutral'):badge(h.dns?.udp&&h.dns?.tcp?(h.dns?.upstream?'Answering':'Local DNS only'):'Check failed',h.dns?.udp&&h.dns?.tcp?(h.dns?.upstream?'up':'warn'):'bad')}</div><div class="row"><div>Multicast discovery<small>Avahi service on the control plane</small></div>${badge(s.mdns?.ActiveState==='active'?'Running':'Not active',s.mdns?.ActiveState==='active'?'up':'warn')}</div><div class="row"><div>Nightly backup<small>${last?'Last job exited '+esc(age(last)):'No recent job observation'} · job result, not a restore test</small></div>${badge(backupOk?'Recent success':'Needs review',backupOk?'up':'warn')}</div><div class="row"><div>Backup schedule<small>systemd timer; selected data only</small></div>${badge(s.backupTimer?.ActiveState==='active'?'Enabled':'Not active',s.backupTimer?.ActiveState==='active'?'up':'warn')}</div>`;
}

function standaloneHosts() {
  return (snapshot?.standaloneHosts||[]).map(h=>{
    const fresh=snapshotFresh()&&h.available&&h.observedAt&&Date.now()-Date.parse(h.observedAt)<90000;
    const healthy=fresh&&h.service==='active'&&h.dns?.udp&&h.dns?.tcp&&h.dns?.publicLookup;
    return `<article class="card"><div class="card-head"><h3>${esc(h.name)}</h3>${badge(!fresh?'Unavailable / stale':healthy?'Answering':'Needs review',!fresh?'bad':healthy?'up':'warn')}</div><p>${esc(h.role)} / ${esc(h.address)}<br>${esc(h.os||'OS unavailable')} / ${esc(h.architecture||'unknown')}<br>Kernel ${esc(h.kernel||'unknown')}</p><p class="caption">Standalone host, outside Kubernetes. Observed ${esc(age(h.observedAt))}.</p>${['udp','tcp','publicLookup'].map(k=>`<div class="row"><span>${esc({udp:'Private DNS over UDP',tcp:'Private DNS over TCP',publicLookup:'Public DNS lookup'}[k])}</span>${badge(!fresh?'Unknown':h.dns?.[k]?'Passing':'Failed',!fresh?'neutral':h.dns?.[k]?'up':'bad')}</div>`).join('')}<div class="pills">${tech(['dnsmasq','dns','ubuntu'])}</div></article>`;
  }).join('');
}

function workloadBadge(w) {
  const source={Deployment:'deployments',StatefulSet:'statefulsets',DaemonSet:'daemonsets',Job:'jobs'}[w.kind];
  if(!groupFresh(source)||!groupFresh('pods')) return badge('Stale','neutral');
  return badge(w.desired===0?'Scaled to zero':`${w.ready} / ${w.desired} ${w.kind==='Job'?'completed':'ready'}`,w.desired===0?'neutral':w.healthy?'up':'warn');
}

function workloadsTable(list,compact=false) {
  if(!list?.length) return unknown('No workloads in this selection.');
  return `<div class="table-wrap"><table><thead><tr><th>Workload / namespace</th><th>State</th><th>Placement${compact?'':' & images'}</th></tr></thead><tbody>${list.map(w=>`<tr><td>${esc(w.name)}<small>${esc(w.namespace)} · ${esc(w.kind)}</small></td><td>${workloadBadge(w)}</td><td>${esc([...new Set(w.pods.map(p=>p.node))].join(', ')||'No scheduled pods')}${compact?'':`<details><summary>Image references</summary>${w.images.map(image=>`<code>${esc(image)}</code>`).join('')}</details>`}</td></tr>`).join('')}</tbody></table></div>`;
}

function fetchStatus(s) {
  const rows=s.fetches||[], failed=rows.filter(f=>f.error), overdue=rows.some(f=>f.prolonged||f.stalled), stale=rows.filter(f=>f.stale);
  const label=failed.length?`${failed.length} source fetches failed`:stale.length?`${stale.length} source checks pending or stale`:'Source fetches current';
  return `<div class="fetch-status">${badge(label,overdue?'bad':failed.length||stale.length?'warn':'up')}<details><summary>Fetch history${overdue?' / attention overdue':''}</summary><p class="caption">Automatic HTTPS requests. Failures retry hourly; successful sources are checked every six hours. Red after 24h of failure, 30h since the last success, or 8h without an attempt. Next collection: ${s.collection?.nextAttemptAt?esc(new Date(s.collection.nextAttemptAt).toLocaleString()):'Pending'}.</p><div class="table-wrap"><table><thead><tr><th>Source</th><th>Status</th><th>Last attempt</th><th>Last success</th></tr></thead><tbody>${rows.map(f=>`<tr><td>${esc(f.component)}<small>${esc(f.source)}</small></td><td>${badge(f.error?'Fetch failed':f.stale?'Pending / stale':'Fetched',f.prolonged||f.stalled?'bad':f.error||f.stale?'warn':'up')}${f.error?`<small>${esc(f.error)}</small><small>Failing since at least ${timestamp(f.failureSince)}</small>`:''}</td><td>${timestamp(f.lastAttemptAt)}</td><td>${timestamp(f.lastSuccessAt)}</td></tr>`).join('')}</tbody></table></div></details></div>`;
}
let securityFilters = {query:'', state:'active', node:''};
const securityLabels = {urgent:'Security finding',unknown:'Not assessed',update:'Update review',current:'No finding in scope'};
function securityRows() {
  return snapshot?.security?.workItems || [];
}
function securityTable() {
  const q=securityFilters.query.toLowerCase();
  const rows=securityRows().filter(r=>(securityFilters.state==='active'?r.status!=='closed'&&!r.resolutionVerified:!securityFilters.state||r.status===securityFilters.state)&&(!securityFilters.node||r.node===securityFilters.node)&&JSON.stringify(r).toLowerCase().includes(q));
  return `<p class="caption">${rows.length} work items shown. Active findings exclude backend-verified resolutions. Closed records retain their evidence and history.</p><div class="table-wrap security-table"><table><caption class="sr-only">Infrastructure remediation work list</caption><thead><tr><th>Work item / status</th><th>Component / package</th><th>Node / location</th><th>Installed</th><th>Latest / candidate</th><th>Evidence / next step / completion</th></tr></thead><tbody>${rows.map(r=>`<tr><td><code>${esc(r.id)}</code>${badge(r.status,r.status==='closed'?'neutral':r.status==='blocked'?'warn':'neutral')}<small>${esc(r.assignee||'Unassigned')}</small></td><td>${esc(r.component)}${r.package?`<small>${esc(r.package)}</small>`:''}<small>${badge(securityLabels[r.assessment]||r.assessment,r.assessment==='urgent'?'bad':r.assessment==='current'?'neutral':'warn')}</small></td><td>${esc(r.node||'Not resolved')}<small>${esc(r.target)}</small></td><td>${esc(r.installed||'Unknown')}</td><td>${esc(r.available||'Unknown')}<small>${esc(r.versionMeaning||'Latest stable release')}</small>${r.latestPatch?`<small>Branch patch: ${esc(r.latestPatch)}</small>`:''}</td><td>${r.url?`<a href="${safeUrl(r.url)}" target="_blank" rel="noopener">Evidence source ↗</a>`:''}<small>Observed ${esc(age(r.checkedAt))}</small>${r.advisories.map(a=>`<small><a href="${safeUrl(a.url)}" target="_blank" rel="noopener">${esc(a.id)} / ${esc(a.severity)}</a></small>`).join('')}${r.reviewAdvisories?.length?`<details><summary>${r.reviewAdvisories.length} advisory ranges need review (not confirmed matches)</summary>${r.reviewAdvisories.map(a=>`<small><a href="${safeUrl(a.url)}" target="_blank" rel="noopener">${esc(a.id)} / ${esc(a.severity)}</a></small>`).join('')}</details>`:''}<small>${esc(r.notes.join('; '))}</small><p>${esc(r.nextStep)}</p><small><b>Done when:</b> ${esc(r.doneWhen)}</small>${r.blocker?`<small>Blocked: ${esc(r.blocker)}</small>`:''}${r.verification?`<small>Agent verification note (not evidence): ${esc(r.verification)}</small>`:''}<small>Backend resolution check: ${r.resolutionVerified?'passed':'not confirmed'}</small>${r.activity?.length?`<details><summary>Workflow activity (${r.activity.length}); separate from checks</summary>${r.activity.map(a=>`<small>${esc(a.at)} / ${esc(a.origin)} / ${esc(a.actor)} / ${esc(a.action)}: ${esc(a.note)}</small>`).join('')}</details>`:''}</td></tr>`).join('')||'<tr><td colspan="6">No matching work items.</td></tr>'}</tbody></table></div>`;
}
function securityPanel() {
  const s=snapshot?.security;
  if(!s)return unknown('Security evidence is not available yet.');
  const nodes=[...new Set(securityRows().map(r=>r.node).filter(Boolean))].sort();
  return `<section id="security-panel"><p class="caption">${esc(s.scope)}</p><div class="queue-summary"><span>${securityRows().filter(r=>r.status!=='closed'&&!r.resolutionVerified).length} active findings</span><span>${securityRows().filter(r=>r.status==='in-progress').length} in progress</span><span>${securityRows().filter(r=>r.status==='blocked').length} blocked</span><span>${securityRows().filter(r=>r.status==='closed').length} closed</span></div><p class="caption">Fresh backend evidence automatically closes resolved findings and reopens them if they recur or verification is lost. A newer release alone is a review task. <a href="#configuration/docs%2Fsecurity-worklist.md">Workflow &amp; commands ↗</a></p><div class="toolbar"><input id="security-search" type="search" aria-label="Search remediation work items" placeholder="Find a component, package, node or task ID" value="${esc(securityFilters.query)}"><select id="security-state" aria-label="Filter work item status"><option value="active" ${securityFilters.state==='active'?'selected':''}>Active items</option><option value="" ${!securityFilters.state?'selected':''}>All statuses</option>${['open','in-progress','blocked','closed'].map(x=>`<option value="${x}" ${securityFilters.state===x?'selected':''}>${x}</option>`).join('')}</select><select id="security-node" aria-label="Filter affected node"><option value="">All nodes</option>${nodes.map(x=>`<option value="${esc(x)}" ${securityFilters.node===x?'selected':''}>${esc(x)}</option>`).join('')}</select></div><div id="security-table">${securityTable()}</div><details class="evidence-details"><summary>Collection health &amp; source history</summary>${fetchStatus(s)}</details></section>`;
}
function securityView() {
  return title('MAINTENANCE','Updates &amp; security','A work list for evidence review and verified remediation. Each package and affected node has its own row.')+provenance('Checks: backend release/advisory comparisons, APT reports and image-bound executable metadata. Task creation: deterministic backend rules. Agent activity: assignment, blockers and verification notes only; never health evidence.')+`<p class="caption">Workflow storage: ${esc(snapshot?.security?.workflowStore||'Unknown')}. <a href="/api/security" target="_blank" rel="noopener">Machine-readable work list &amp; evidence ↗</a></p>`+securityPanel()+briefingPanel();
}
const provenance = text => `<aside class="provenance"><b>Data provenance.</b> ${esc(text)}</aside>`;

function briefingPanel() {
  const b=snapshot?.briefing;
  return `<section class="card briefing"><div class="section-title"><h2>Agent review input</h2><a href="/api/briefing.txt" target="_blank" rel="noopener">Plain text</a></div><p>Retained health, event, access and update observations. Reports and reviews run hourly or on operator demand; fetching this endpoint never invokes a model.</p><p class="caption">The linked packet includes its generation time, coverage, fixed reviewer prompt and conservative input-size estimate. Local inference uses laptop compute.</p><p><a href="/api/briefing">Cached report and evidence IDs</a> · <a href="/api/review">Published review provenance</a> · <a href="/api/security">Security evidence</a></p></section>`;
}

const activeWorkloads = () => (snapshot?.workloads||[]).filter(w=>w.kind!=='Job');
const workloadFresh = w => groupFresh({Deployment:'deployments',StatefulSet:'statefulsets',DaemonSet:'daemonsets',Job:'jobs'}[w.kind])&&groupFresh('pods');
const dnsHostFresh = h => snapshotFresh()&&h.available&&h.observedAt&&Date.now()-Date.parse(h.observedAt)<90000;
function statusTile(label,value,detail,state,href) {
  return `<a class="health-tile ${state}" href="${href}"><span class="tile-label">${esc(label)}</span><strong>${esc(value)}</strong><span>${esc(detail)}</span></a>`;
}
function healthTiles() {
  const s=snapshot, nodes=s.nodes||[], work=activeWorkloads(), routes=s.services||[];
  const nf=groupFresh('nodes'), wf=['deployments','statefulsets','daemonsets','pods'].every(groupFresh), sf=groupFresh('ingresses')&&groupFresh('endpoints');
  const ready=nodes.filter(n=>n.ready&&!n.pressures?.length).length, healthy=work.filter(w=>w.healthy).length, passing=routes.filter(s=>['up','protected'].includes(s.probe?.state)&&s.readyEndpoints>0).length;
  const omitted=s.host?.dns?.configured===false;
  const primary=omitted||hostFresh()&&s.host.dns?.udp&&s.host.dns?.tcp&&s.host.dns?.upstream, secondary=s.standaloneHosts||[];
  const allDns=secondary.every(h=>dnsHostFresh(h)&&h.service==='active'&&h.dns?.udp&&h.dns?.tcp&&h.dns?.publicLookup);
  return `<section class="health-grid" aria-label="Current cluster health">${statusTile('Nodes',nf?`${ready} / ${nodes.length} ready`:'Unknown','Readiness and pressure',!nf?'neutral':ready===nodes.length&&nodes.length?'up':'bad','#architecture')}${statusTile('Workloads',wf?`${healthy} / ${work.length} ready`:'Unknown','Deployments, stateful sets, daemon sets',!wf?'neutral':healthy===work.length&&work.length?'up':'warn','#services')}${statusTile('Web services',sf?`${passing} / ${routes.length} passing`:'Unknown','HTTPS / expected login challenge',!sf?'neutral':passing===routes.length&&routes.length?'up':'bad','#services')}${statusTile('LAN DNS',omitted&&!secondary.length?'Not configured':!hostFresh()?'Unknown':primary&&allDns?'Checks passing':'Needs attention',`${secondary.length+(omitted?0:1)} configured resolvers; router adoption separate`,(omitted&&!secondary.length)||!hostFresh()?'neutral':primary&&allDns?'up':'warn','#reliability')}</section>`;
}
function placementDiagram() {
  const nodes=snapshot?.nodes||[], work=activeWorkloads();
  const node=(n)=>{
    const assigned=work.filter(w=>w.pods.some(p=>p.node===n.name));
    const namespaces=[...new Set(assigned.map(w=>w.namespace))].sort();
    return `<article class="topology-node"><div class="card-head"><span class="eyebrow">${esc(n.role)}</span>${badge(!groupFresh('nodes')?'Unknown':n.ready?'Ready':'Not ready',!groupFresh('nodes')?'neutral':n.ready?'up':'bad')}</div><a class="hostname" href="#architecture/${encodeURIComponent(n.name)}">${esc(n.name)} →</a><p class="caption">${esc(n.architecture)} · ${gib(n.capacity?.memory)} · ${esc(n.allocatable?.['nvidia.com/gpu']||0)} GPU</p><div class="placement-groups">${namespaces.map(ns=>`<div><span>${esc(ns)}</span><b>${assigned.filter(w=>w.namespace===ns).length}</b></div>`).join('')||'<p class="caption">No active placement observed</p>'}</div></article>`;
  };
  const control=nodes.filter(n=>n.role==='control plane'), workers=nodes.filter(n=>n.role!=='control plane');
  return `<section class="topology" aria-label="Cluster hierarchy and live workload placement"><div class="topology-head"><div><p class="eyebrow">K3S CLUSTER</p><h2>Structure &amp; placement</h2></div><a href="#architecture">Inspect architecture →</a></div><p class="caption">API membership → node → namespace. Counts are workload controllers placed on each node; a controller may span nodes. ${groupFresh('nodes')&&groupFresh('pods')?'Live discovery.':'Retained / incomplete discovery.'}</p><div class="topology-fleet"><section class="topology-branch"><h3>Control plane <span>${control.length}</span></h3>${control.map(node).join('')||unknown('No control plane observed.')}</section><section class="topology-branch"><h3>Workers <span>${workers.length}</span></h3><div class="worker-nodes">${workers.map(node).join('')||unknown('No workers observed.')}</div></section><section class="topology-branch independent"><h3>Outside Kubernetes</h3>${(snapshot?.standaloneHosts||[]).map(h=>`<article class="topology-node"><div class="card-head"><span class="eyebrow">${esc(h.role)}</span>${badge(!dnsHostFresh(h)?'Unknown':h.service==='active'&&h.dns?.udp&&h.dns?.tcp&&h.dns?.publicLookup?'Answering':'Check failed',!dnsHostFresh(h)?'neutral':h.service==='active'&&h.dns?.udp&&h.dns?.tcp&&h.dns?.publicLookup?'up':'bad')}</div><a class="hostname" href="#reliability">${esc(h.name)} →</a><p class="caption">${esc(h.address)} · Independent DNS host</p></article>`).join('')||'<p class="caption">No standalone hosts configured.</p>'}<p class="caption">Router and management controller are external dependencies; not continuously monitored.</p></section></div></section>`;
}
function networkDiagram() {
  const ingress=(snapshot?.workloads||[]).filter(w=>w.namespace==='kube-system'&&w.name==='traefik');
  const placement=[...new Set(ingress.flatMap(w=>w.pods.map(p=>p.node)))];
  const routes=groupFresh('ingresses')?(snapshot?.services||[]).length:'Unknown';
  const endpoints=groupFresh('endpoints')?(snapshot?.services||[]).reduce((n,s)=>n+s.readyEndpoints,0):'Unknown';
  const volumes=groupFresh('volumes')?(snapshot?.volumes||[]).length:'Unknown';
  return `<figure class="network-path"><figcaption>Configured access path <span>Backend route and placement facts in a logical path; not measured traffic. Client DNS configuration is not observed.</span></figcaption><div class="path-steps"><a href="#technology/dns">Home devices<small>Client side / not monitored</small></a><span aria-hidden="true">→</span><a href="#technology/traefik">Ingress &amp; TLS<small>${esc(routes)} discovered web services<br>Traefik: ${groupFresh('pods')?esc(placement.join(', ')||'No placement observed'):'Unknown placement'}</small></a><span aria-hidden="true">→</span><a href="#services">Service backends<small>${esc(endpoints)} ready route backends</small></a><span aria-hidden="true">⇢</span><a href="#architecture">Persistent data<small>${esc(volumes)} discovered volumes / where used</small></a></div></figure>`;
}
function serviceLinks() {
  return `<div class="service-links">${(snapshot?.services||[]).map(s=>`<a href="${safeUrl(s.primaryUrl)}" target="_blank" rel="noopener"><span>${esc((serviceInfo[s.name]||[])[0]||s['display-name']||s.name)} ↗</span>${badge(!groupFresh('ingresses')||!groupFresh('endpoints')?'Unknown':['up','protected'].includes(s.probe?.state)&&s.readyEndpoints>0?'Passing':'Check failed',!groupFresh('ingresses')||!groupFresh('endpoints')?'neutral':['up','protected'].includes(s.probe?.state)&&s.readyEndpoints>0?'up':'bad')}</a>`).join('')||unknown('No web services discovered.')}</div>`;
}
function overview() {
  if(!snapshot?.generatedAt)return title('OVERVIEW','Nail Soup','Waiting for live cluster observations.')+unknown('No health is assumed until checks arrive.');
  return title('OVERVIEW','Nail Soup','Cluster health, structure and service access.')+healthTiles()+reviewPanel()+statusHistory()+placementDiagram()+networkDiagram()+section('Services','<a href="#services">All services &amp; workloads →</a>')+serviceLinks()+`<div class="overview-footnote"><span>Health panels use backend observations. The review is labelled agent interpretation. Configured paths are labelled separately from discovery.</span><a href="#reliability">Reliability &amp; recovery →</a></div>`;
}

function reviewDuration(seconds) {
  const unit=(n,name)=>`${n} ${name}${n===1?'':'s'}`;
  if(seconds<60)return unit(Math.round(seconds),'second');
  const minutes=Math.round(seconds/60);
  if(minutes<60)return unit(minutes,'minute');
  if(minutes<1440) return [unit(Math.floor(minutes/60),'hour'),minutes%60?unit(minutes%60,'minute'):''].filter(Boolean).join(' ');
  const hours=Math.round(seconds/3600);
  return [unit(Math.floor(hours/24),'day'),hours%24?unit(hours%24,'hour'):''].filter(Boolean).join(' ');
}

const grafanaUrl='https://grafana.apps.home.arpa';
const grafanaDashboard='nail-soup';
const grafanaRange='from=now-24h&amp;to=now';
const grafanaLink=()=>`<a href="${grafanaUrl}/d/${grafanaDashboard}?${grafanaRange}" target="_blank" rel="noopener">Open in Grafana ↗</a>`;
function serviceErrorDetails(history,stale) {
  const e=history.currentServiceErrors||{},fresh=!stale&&e.policyVersion===2&&Date.now()-Date.parse(e.observedAt)<90000;
  if(!fresh)return '<p class="caption">Service error classification is unavailable or stale. Earlier raw-count samples have not been reclassified.</p>';
  const entries=[...(e.failedServices||[]).map(u=>[u.unit,'Failed service','bad']),...Object.entries(e.podErrorsByService||{}).map(([name,n])=>[name,`${n} failed / blocked pods`,'bad']),...Object.entries(e.criticalLogsByService||{}).map(([name,n])=>[name,`${n} fatal / critical logs`,'bad']),...Object.entries(e.unexpectedLogsByService||{}).map(([name,n])=>[name,n-(e.criticalLogsByService?.[name]||0)]).filter(([,n])=>n>0).map(([name,n])=>[name,`${n} other error logs`,'warn']),...Object.entries(e.routineLogsByService||{}).map(([name,n])=>[name,`${n} known routine messages`,'neutral'])];
  return `<details class="service-error-details"><summary>Service errors ? ${esc(e.unexpectedLogCount||0)} non-routine logs ? ${esc(e.routineLogCount||0)} routine messages</summary><p>Latest one-minute sample: ${timestamp(e.observedAt)}. Red: failed services/pods or fatal/critical logs. Amber: other error logs. Known routine messages remain in Grafana.</p>${entries.length?`<div class="table-wrap"><table><thead><tr><th>Service</th><th>Observation</th></tr></thead><tbody>${entries.map(([name,label,state])=>`<tr><td>${esc(name)}</td><td>${badge(label,state)}</td></tr>`).join('')}</tbody></table></div>`:'<p>No classified service errors in this sample.</p>'}<p class="caption">${['logs','scheduledServices','pods'].every(key=>e.coverage?.[key])?'All configured sources read.':'Some configured sources could not be read; coverage is incomplete.'} <a href="https://github.com/grafana/tempo/issues/7403" target="_blank" rel="noopener">Tempo empty-queue classification</a> ? ${grafanaLink()}</p></details>`;
}

function statusHistory() {
  const h=snapshot?.observability||{},points=(h.points||[]).slice(-288),stale=h.stale||!snapshotFresh();
  const colors={up:'#34866b',warn:'#c28b22',bad:'#b64b4b',unknown:'#d5d9df'};
  const labels={nodes:'Nodes',workloads:'Workloads',web:'Web services',dns:'LAN DNS',errors:'Service errors'};
  const states={up:'Checks passing',warn:'Degraded',bad:'Check failed',unknown:'Missing / incomplete observations'};
  const width=800,step=points.length?width/points.length:width;
  const graphic=points.length?`<svg viewBox="0 0 920 190" role="img" aria-label="Sampled cluster health over the last 24 hours"><title>Five-minute health buckets. Missing or sparse observations are unknown.</title>${Object.entries(labels).map(([key,label],row)=>`<text x="0" y="${25+row*31}" fill="currentColor" font-size="13">${label}</text>${points.map((p,i)=>{const state=stale?'unknown':p[key] in colors?p[key]:'unknown';return `<rect x="${120+i*step}" y="${10+row*31}" width="${Math.max(.5,step-.4)}" height="21" fill="${colors[state]}"><title>${esc(label)} · ${esc(new Date(p.at).toLocaleString())} · ${esc(states[state])} · ${esc(p.samples)} samples${key==='errors'?` &middot; ${p.legacyErrorSamples?'Includes earlier unclassified raw-count samples; ':''}peak ${esc(p.unexpectedLogCount||0)} non-routine logs, ${esc(p.criticalLogCount||0)} fatal/critical, ${esc(p.routineLogCount||0)} routine; ${esc(p.errorCount||0)} raw errors/failed conditions per one-minute sample`:""}</title></rect>`;}).join('')}`).join('')}<text x="120" y="182" font-size="11" fill="currentColor">${esc(new Date(h.windowStart).toLocaleString())}</text><text x="920" y="182" text-anchor="end" font-size="11" fill="currentColor">${esc(new Date(h.windowEnd).toLocaleString())}</text></svg>`:unknown('Health history has not arrived yet.');
  return `<section class="card status-history"><div class="section-title"><h2>Cluster health history</h2>${grafanaLink()}</div>${graphic}<div class="history-legend">${Object.entries(states).map(([key,label])=>`<span><i style="background:${colors[key]}"></i>${esc(label)}</span>`).join('')}</div><p class="caption">Backend observations · five-minute buckets · ${stale?'history is stale':'updated '+esc(age(h.generatedAt))}. Worst sampled state; gaps stay unknown. Service errors: red means failed services/pods or fatal/critical logs; amber means other error logs. Known routine messages are counted separately. Earlier raw-count samples are unclassified; logs remain in Grafana. This is not continuous uptime or an SLO.</p>${serviceErrorDetails(h,stale)}</section>`;
}

function observabilityComponents() {
  const components=[['grafana','Grafana','Signed-in dashboards and Explore. Permissions follow your Grafana role.'],['loki','Loki','Internal log storage; query through Grafana.'],['mimir','Mimir','Internal metric storage; query through Grafana.'],['tempo','Tempo','Internal trace storage and OTLP receiver; query through Grafana.'],['alloy','Alloy','Host collectors on selected cluster nodes and standalone DNS hosts.']];
  return `<div class="grid">${components.map(([id,name,description])=>{const w=(snapshot?.workloads||[]).find(w=>w.namespace==='home-observability'&&w.name===id);return `<article class="card"><div class="card-head"><h3>${name}</h3>${w?workloadBadge(w):badge('Host service','neutral')}</div><p>${description}</p><p>${id==='grafana'?grafanaLink():`<a href="${grafanaUrl}/explore" target="_blank" rel="noopener">Explore in Grafana ↗</a>`} · <a href="#technology/${id}">Technology &amp; configuration</a></p></article>`;}).join('')}</div>`;
}

function observabilityView() {
  const panels=[[1,'Node available memory'],[2,'CPU idle rate'],[3,'Telemetry scrape health'],[4,'Review-service logs']];
  const frames=panels.map(([id,label])=>`
    <section class="card grafana-panel">
      <div class="section-title"><h2>${label}</h2>
        <a href="${grafanaUrl}/d/${grafanaDashboard}?viewPanel=${id}&amp;${grafanaRange}" target="_blank" rel="noopener">Open in Grafana &nearr;</a>
      </div>
      <iframe title="${label}" src="${grafanaUrl}/d-solo/${grafanaDashboard}/overview?panelId=${id}&amp;${grafanaRange}&amp;refresh=1m&amp;theme=light"
        loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe>
    </section>`).join('');
  return title('OBSERVABILITY','Metrics, logs &amp; traces','Cluster history comes from backend checks. Grafana shows the last 24 hours.')+`
    <div id="observability-history">${statusHistory()}</div>
    <section class="card"><h2>Grafana access</h2>
      <p>${grafanaLink()} to sign in through Home Access. Return to this tab to refresh the panels.</p>
      <p class="caption">If a panel is blocked, use the canonical Nexus address and open Grafana in its own tab.
      Review logs can be empty when the host reviewer is off. <a href="#configuration/docs%2Fobservability.md">Access and recovery guide</a></p>
      <button id="load-grafana" type="button">Reload Grafana panels</button>
    </section><div id="grafana-panels" class="grid">${frames}</div>`+
    section('Observability components')+`<div id="observability-components">${observabilityComponents()}</div>`;

}

function reviewText(text,review) {
  // Previously published prose remains readable without rerunning inference.
  text=text.replace(/(?<![\d:.-])\b(0|[1-9]\d{0,14}) seconds(?=\s+(?:ago|before)\b)/gi,'[seconds:$1]');
  const labels={'H-status':'Current checks','H-current':'Current observations','H-history':'Recent history','H-week':'Weekly history'};
  const allowed=new Set(review.evidenceIds||[]);
  let html='',start=0;
  for(const match of text.matchAll(/\[([^\[\]\n]+)\]/g)) {
    html+=esc(text.slice(start,match.index));
    const id=match[1];
    if(/^seconds:(?:0|[1-9]\d{0,14})$/.test(id)) {
      const sourceSeconds=Number(id.slice(8));
      const anchor=Date.parse(review.reportGeneratedAt);
      const isAge=/^\s+ago\b/i.test(text.slice(match.index+match[0].length));
      const elapsed=isAge&&Number.isFinite(anchor)?Math.max(0,Math.floor((Date.now()-anchor)/1000)):0;
      html+=`<span class="review-duration" title="${sourceSeconds} seconds in the report${isAge?'; age advances from report generation':''}">${reviewDuration(sourceSeconds+elapsed)}</span>`;
    } else if(review.reportId&&allowed.has(id)) {
      const label=labels[id]||(id.startsWith('G-')?'Event evidence':id.startsWith('A-')?'Access audit':id.startsWith('C-')?'Change evidence':id.startsWith('M-')?'Maintenance evidence':'Source evidence');
      html+=`<a class="review-reference" href="/api/review-input.txt?reportId=${encodeURIComponent(review.reportId)}&amp;evidenceId=${encodeURIComponent(id)}" target="_blank" rel="noopener">${label}</a>`;
    } else html+=`<span class="review-tag-issue" title="Unresolved bracket tag">${esc(match[0])}</span>`;
    start=match.index+match[0].length;
  }
  return html+esc(text.slice(start));
}

function reviewPanel() {
  if(snapshot?.review?.status==='disabled') return '<section class="card"><h2>Operations review</h2>Not configured</section>';
  const r=snapshot?.review||{},pending=r.status!=='available';
  const failed=r.refreshStatus==='failed'||(!r.refreshStatus&&r.attempt?.ok===false),overdue=r.refreshStatus==='overdue',attention=failed||overdue||r.stale;
  const label=r.stale?'Stale review':failed?'Refresh failed':overdue?'Refresh overdue':pending?'Pending':'Agent interpretation';
  const warning=attention?`<div class="review-warning" role="alert"><strong>${failed?'Review refresh failed':'Review refresh overdue'}</strong><p>${esc(r.refreshProblem||r.attempt?.error||'No current review is available.')} Last successful publication: ${r.generatedAt?timestamp(r.generatedAt):'none'}. Last attempt: ${r.attempt?.lastAttemptAt?timestamp(r.attempt.lastAttemptAt):'not recorded'}. Showing the retained review below.</p></div>`:'';
  const formatting=(r.formatIssues||[]).length?`<div class="review-format-warning" role="status"><strong>Assessment formatting issues</strong><ul>${r.formatIssues.map(issue=>`<li>${esc(issue)}</li>`).join('')}</ul><p>The latest assessment is shown below.</p></div>`:'';
  const stars='<svg class="agent-stars" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="m12 3 2.7 6.3L21 12l-6.3 2.7L12 21l-2.7-6.3L3 12l6.3-2.7Z"/><path d="m20 1 .9 2.1L23 4l-2.1.9L20 7l-.9-2.1L17 4l2.1-.9Z"/></svg>';
  return `<section class="card agent-review ${attention?'review-attention':''}"><div class="section-title"><h2>${stars}Operations review</h2>${badge(label,attention?'bad':pending?'warn':'neutral')}</div>${warning}${formatting}${String(r.text||(r.generatedAt?'The model returned no assessment text.':'Waiting for the first scheduled review.')).split(/\n\s*\n/).map(p=>`<p>${reviewText(p,r)}</p>`).join('')}<p class="caption">Agent interpretation &middot; ${esc(r.model||'Model unspecified')} through ${esc(r.gateway||'LiteLLM')} &middot; ${r.generatedAt?esc(age(r.generatedAt)):'No publication yet'} &middot; hourly or operator on demand. ${failed?'Latest attempt failed; prior summary retained. ':''}<a href="/api/review-input.txt?reportId=${encodeURIComponent(r.reportId||'')}" target="_blank" rel="noopener">Review input</a> &middot; <a href="/api/review" target="_blank" rel="noopener">Provenance</a></p></section>`;
}

function servicesView() {
  const namespaces=[...new Set(activeWorkloads().map(w=>w.namespace))].sort();
  return title('SERVICES','Services &amp; workloads','Web entry points and the workloads behind them. Grouped by namespace; system components and background jobs remain visible.')+section('Web entry points')+`<div class="grid">${(snapshot?.services||[]).map(serviceCard).join('')}</div>`+section('Observability components')+observabilityComponents()+namespaces.map(ns=>`<section>${section(ns)}${workloadsTable(activeWorkloads().filter(w=>w.namespace===ns),true)}</section>`).join('');
}
function reliabilityView() {
  const controls=(snapshot?.nodes||[]).filter(n=>n.role==='control plane');
  return title('RELIABILITY','Reliability &amp; recovery','Current checks, failure boundaries and the evidence still needed to demonstrate recovery.')+provenance('Operational checks are backend observations. Design boundaries and acceptance criteria below are repository-authored documentation, not live verification or agent conclusions. Router adoption and restore results have no automatic evidence feed yet.')+healthTiles()+networkDiagram()+`<div class="two-column"><section class="card"><h2>Operational checks</h2>${hostRows()}</section><section class="card"><h2>Documented failure boundaries</h2><div class="row"><div>Control plane<small>${controls.length} discovered. ${controls.length===1?'One host; no API failover.':'Topology alone does not prove quorum or failover.'}</small></div>${badge(groupFresh('nodes')?'Topology observation':'Stale topology','neutral')}</div><div class="row"><div>Ingress &amp; storage<small>Ingress and node-local volumes have deployment-specific failure domains. Check backup independence against the selected storage configuration.</small></div><a href="#configuration/docs%2Foperations.md">Runbook</a></div><div class="row"><div>Secondary DNS<small>Direct checks are observed. Router adoption is not measured; verify client and router settings independently.</small></div><a href="#configuration/docs%2Fpi-backup-dns.md">Runbook</a></div></section></div>`+((snapshot?.standaloneHosts||[]).length?section('Independent DNS host')+`<div class="node-grid">${standaloneHosts()}</div>`:'')+section('Reliability acceptance plan','<span>Repository-authored targets; no completion assumed</span>')+`<div class="table-wrap"><table><thead><tr><th>Capability</th><th>Nexus evidence today</th><th>Next acceptance criterion</th></tr></thead><tbody><tr><td>Service reliability</td><td>Point-in-time probes and Kubernetes readiness. No availability history or SLO calculation.</td><td>Define service targets, retain latency/error/traffic/saturation metrics and alert on meaningful user impact.</td></tr><tr><td>Independent detection</td><td>Nexus availability depends on its hosting node and ingress.</td><td>External DNS/HTTPS probes, durable alerts and a tested notification when the primary host is unavailable.</td></tr><tr><td>Recovery</td><td>Backup job observations; a successful job does not prove a restore.</td><td>Programmatic restore receipts for datastore + token and selected application data; measured recovery time and data loss.</td></tr><tr><td>Maintainability</td><td>Repository-managed Ansible, pinned artifacts and documented rollback; no automated drift evidence.</td><td>Automated validation, drift detection and a tested upgrade/rollback procedure.</td></tr></tbody></table></div><p><a class="resource-link" href="#configuration/docs%2Fnexus-ux-and-reliability.md">Design research, priorities &amp; verification plan →</a></p>`;
}

function nodeCard(n) {
  const pods=(snapshot?.pods||[]).filter(p=>p.node===n.name);
  const cpu=quantity(n.capacity.cpu),usage=quantity(n.usage.cpu);
  return `<article class="card node ${n.ready?'':'offline'}"><div class="card-head"><div><p class="eyebrow">${esc(n.role)} · ${esc(n.architecture)}</p><h3 class="hostname">${esc(n.name)}</h3></div>${badge(!groupFresh('nodes')?'Stale':n.ready?'Ready':'Not ready',!groupFresh('nodes')?'neutral':n.ready?'up':'bad')}</div><p>${esc(n.os)} · ${esc(n.kubernetes)}</p><div class="node-facts"><div><b>${cpu??'—'}</b><span>CPU cores / capacity</span>${metricFresh(n)?meter(n.usage.cpu,n.capacity.cpu):''}<span>${usage!==null&&metricFresh(n)?usage.toFixed(2)+' cores in use':'Usage unavailable'}</span></div><div><b>${gib(n.capacity.memory)}</b><span>Memory / capacity</span>${metricFresh(n)?meter(n.usage.memory,n.capacity.memory):''}<span>${metricFresh(n)?gib(n.usage.memory)+' in use':'Usage unavailable'}</span></div></div><p class="caption">Kernel ${esc(n.kernel)}<br>${esc(n.runtime)}<br>GPU advertised: ${esc(n.allocatable['nvidia.com/gpu']||'none')} · ${pods.length} discovered pods</p>${n.pressures.length?`<div class="notice">${esc(n.pressures.join(', '))}</div>`:''}<div class="pills">${tech(['ubuntu','linux','containerd'])}</div><details><summary>Workload placement (${pods.length})</summary>${pods.map(p=>`<div class="pod"><span class="pod-label">${esc(p.owner)}<small>${esc(p.namespace)} · ${esc(p.phase)} · ${p.restarts} restarts</small></span>${badge(p.phase==='Succeeded'?'Completed':p.ready?'Ready':'Not ready',p.phase==='Succeeded'?'neutral':p.ready?'up':'warn')}</div>`).join('')||'<p>No managed pods discovered.</p>'}</details></article>`;
}

function architecture(selectedNode) {
  const selected=(snapshot?.nodes||[]).find(n=>n.name===selectedNode);
  if(selected)return title('ARCHITECTURE',esc(selected.name),'Node observations and the workload controllers placed here. Shared controllers may also have pods on other nodes.')+`<p><a class="back" href="#architecture">← All nodes &amp; architecture</a></p><div class="node-grid">${nodeCard(selected)}</div>`+section('Workloads on this node')+workloadsTable((snapshot?.workloads||[]).filter(w=>w.pods.some(p=>p.node===selected.name)));
  return title('ARCHITECTURE','Cluster architecture','The network path is explained below. Machines, workloads and placement are discovered from Kubernetes; node additions appear automatically after enrollment.')+
    `<div class="architecture-flow"><div class="flow-box"><small>01 / FIND IT</small><h3>Your devices & router</h3><p>DHCP supplies DNS settings. The LAN resolver answers app names; multicast provides .local alternatives.</p>${tech(['dhcp','dns','dnsmasq','avahi'])}<p class="caption">Router status is not directly monitored here.</p></div><div class="arrow">→</div><div class="flow-box featured"><small>02 / REACH IT</small><h3>Traefik & HTTPS</h3><p>The hostname selects a route. The existing CA establishes trust; Headlamp adds a login before its backend.</p>${tech(['traefik','tls','headlamp'])}</div><div class="arrow">→</div><div class="flow-box"><small>03 / RUN IT</small><h3>K3s & your workloads</h3><p>Kubernetes places pods on eligible nodes. Service discovery and the pod network connect their backends.</p>${tech(['kubernetes','k3s','coredns','flannel'])}</div></div>`+
    section('The live fleet',`<span>${snapshot?.nodes.length??0} enrolled nodes · read from the API</span>`)+`<div class="node-grid">${(selected?[selected]:snapshot?.nodes)?.map(nodeCard).join('')||unknown('Node discovery is not available yet.')}</div>`+
    ((snapshot?.standaloneHosts||[]).length?section('Independent infrastructure hosts')+`<div class="node-grid">${standaloneHosts()}</div>`:'')+
    section('Workload placement','<span>Images and desired state from controller resources</span>')+`<div class="toolbar"><input id="workload-search" type="search" placeholder="Filter by workload, namespace or node…" aria-label="Filter workloads"></div><div id="workload-table">${workloadsTable(selected?snapshot?.workloads.filter(w=>w.pods.some(p=>p.node===selected.name)):snapshot?.workloads)}</div>`+
    section('Storage & recovery','<a href="#technology/restic">How backups work ↗</a>')+`<div class="grid"><div class="card"><h3>Persistent storage</h3>${(snapshot?.volumes||[]).map(v=>`<div class="row"><div>${esc(v.name)}<small>${esc(v.storageClass)} · ${esc(v.capacity)} · ${esc(v.reclaimPolicy)}</small></div>${badge(v.phase||'Unknown',v.phase==='Bound'?'up':'neutral')}</div>`).join('')||'<p>No volumes discovered.</p>'}<div class="pills">${tech(['localpath','ext4'])}</div><p>Local volumes remain tied to their physical node. Two replicas do not imply data or ingress failover.</p></div><div class="card"><h3>Host disks & backup</h3>${(snapshot?.host.disks||[]).map(d=>`<div class="row"><div>${esc(d.name)}<small>${d.mounted?`${gib(d.used)} used / ${gib(d.total)}`:'Mount missing'}${hostFresh()?'':' · observation stale'}</small>${d.mounted?meter(d.used,d.total):''}</div>${badge(!hostFresh()?'Stale':d.mounted?'Mounted':'Missing',!hostFresh()?'neutral':d.mounted?'up':'bad')}</div>`).join('')}${hostRows()}</div></div>`+
    section('Controller & recovery path')+`<div class="card"><h3>Management stays outside the cluster.</h3><p>An authorized external controller applies repeatable Ansible playbooks over pinned SSH. Git stores desired configuration; encrypted recovery archives and backup media need independently accessible custody. CA signing keys stay outside the cluster. Secondary DNS, router adoption and isolated restore readiness depend on the selected installation; check its current observations and recovery records.</p><div class="pills">${tech(['ansible','ssh','git','age','sqlite','restic'])}</div></div>`;
}

function techCards(list) {
  return list.map(t=>`<a class="card tech-card" href="#technology/${esc(t.id)}"><span class="eyebrow">${esc(t.layer)}${t.planned?' / NOT YET DEPLOYED':''}</span><h3>${esc(t.name)} ↗</h3><p>${esc(t.summary)}</p></a>`).join('')||unknown('No technologies match this search.');
}
function technologies() {
  return title('TECHNOLOGIES','Platform components','Short explanations connect each technology to its job in this cluster, with source configuration, Wikipedia context and the official project site.')+`<div class="toolbar"><input type="search" id="tech-search" placeholder="Find a technology, role or layer…" aria-label="Search technologies"><select id="tech-layer" aria-label="Filter technology layer"><option value="">All layers</option>${[...new Set(catalog.map(t=>t.layer))].map(l=>`<option>${esc(l)}</option>`).join('')}</select></div><div class="tech-grid" id="tech-grid">${techCards(catalog)}</div>`;
}
function technology(id) {
  const t=catalog.find(t=>t.id===id); if(!t) return unknown('Technology not found.');
  return `<section class="hero tech-detail"><a class="back" href="#technologies">← All technologies</a><p class="eyebrow">${esc(t.layer)}${t.planned?' / PLANNED, NOT DEPLOYED':''}</p><h1>${esc(t.name)}</h1><p class="lead-copy">${esc(t.summary)}</p><h2>Its role here</h2><p>${esc(t.role)}</p>${['grafana','loki','mimir','tempo','alloy','review'].includes(t.id)?`<p>${grafanaLink()}</p>`:''}<h2>Explore the implementation</h2><a class="resource-link" href="#configuration/${encodeURIComponent(t.config)}">${esc(t.config)} →<small>Read the selected repository source template and its purpose.</small></a><h2>Read further</h2><a class="resource-link" href="${safeUrl(t.website)}" target="_blank" rel="noopener">Project website / official documentation ↗<small>${esc(t.website)}</small></a><a class="resource-link" href="${safeUrl(t.wikipedia)}" target="_blank" rel="noopener">Wikipedia: ${esc(t.wikiTopic)} ↗<small>${esc(t.wikipedia)} · background or related topic</small></a></section>`;
}

const configButtons=(files,selected)=>files.map(f=>`<button type="button" data-config="${esc(f.path)}" class="${f.path===selected?'active':''}">${esc(f.path)}</button>`).join('');
function configuration(path) {
  const files=configs?.files||[],file=files.find(f=>f.path===path)||files[0];
  return title('CONFIGURATION','Repository configuration','Explore selected repository files deployed with this portal. These are source templates, not a dump of live configuration. Inventories, passwords, private keys, Secrets and arbitrary files are excluded.')+
    `<p class="caption">Source snapshot ${esc(configs?.sourceDigest?.slice(0,12)||'unavailable')} · built ${esc(configs?.builtAt?new Date(configs.builtAt).toLocaleString():'unknown')}. Runtime state is shown in Architecture.</p><div class="toolbar"><input id="config-search" type="search" placeholder="Find a configuration file…" aria-label="Filter configuration files"></div><div class="config-layout"><div class="config-list" id="config-list">${configButtons(files,file?.path)}</div><div>${file?`<div class="config-heading"><h2>${esc(file.path)}</h2><p>${esc(file.description)}<br>${esc(file.kind)} · SHA-256 ${esc(file.sha256.slice(0,16))}</p></div><pre class="code" aria-label="Configuration source"><code>${file.content.replace(/\r\n/g,'\n').split('\n').map(line=>`<span>${esc(line)}</span>`).join('')}</code></pre>`:unknown('Configuration snapshots are not available.')}</div></div>`;
}

function render() {
  const [route='overview',...parts]=location.hash.slice(1).split('/'),detail=decodeURIComponent(parts.join('/'));
  const active=route==='technology'?'technologies':route||'overview';
  document.querySelectorAll('[data-nav]').forEach(a=>a.classList.toggle('active',a.dataset.nav===active));
  document.querySelector('#breadcrumb').textContent='HOME / '+active.toUpperCase();
  // Keep the actual iframe elements connected: replacing the page every poll
  // discards Grafana sessions, loaded panels and interactions in progress.
  if(route==='observability' && view.querySelector?.('#grafana-panels')) {
    document.querySelector('#observability-history').innerHTML=statusHistory();
    document.querySelector('#observability-components').innerHTML=observabilityComponents();
    updateFreshness();
    return;
  }
  const focused=document.activeElement, focusId=focused?.id, selection=focused?.selectionStart, value=focused?.value;
  const opened=[...view.querySelectorAll('details')].map((el,index)=>el.open?index:null).filter(index=>index!==null);
  view.innerHTML=route==='architecture'?architecture(detail):route==='services'?servicesView():route==='observability'?observabilityView():route==='reliability'?reliabilityView():route==='security'?securityView():route==='technologies'?technologies():route==='technology'?technology(detail):route==='configuration'?configuration(detail):overview();
  bind();
  if(focusId&&document.getElementById(focusId)) {
    const el=document.getElementById(focusId); el.value=value; el.dispatchEvent(new Event('input')); el.focus({preventScroll:true});
    if(typeof el.setSelectionRange==='function'&&el.type==='search') el.setSelectionRange(selection,selection);
  }
  opened.forEach(index=>{const el=view.querySelectorAll('details')[index];if(el)el.open=true;});
  updateFreshness();
}
function reloadGrafana() {
  document.querySelector('#grafana-panels')?.querySelectorAll('iframe[src]').forEach(frame=>{frame.src=frame.src;});
}
function bind() {
  document.querySelector('#load-grafana')?.addEventListener('click',reloadGrafana);
  // Only retry after following a Grafana link. Preserve panel interactions on ordinary tab changes.
  view.querySelectorAll('a[target="_blank"]').forEach(link=>{
    if(link.href.startsWith(grafanaUrl+'/')) link.addEventListener('click',()=>{
      window.addEventListener('focus',reloadGrafana,{once:true});
    });
  });
  const filterSecurity=()=>{
    securityFilters={query:document.querySelector('#security-search').value,state:document.querySelector('#security-state').value,node:document.querySelector('#security-node').value};
    document.querySelector('#security-table').innerHTML=securityTable();
  };
  document.querySelector('#security-search')?.addEventListener('input',filterSecurity);
  document.querySelector('#security-state')?.addEventListener('change',filterSecurity);
  document.querySelector('#security-node')?.addEventListener('change',filterSecurity);
  document.querySelector('#workload-search')?.addEventListener('input',event=>{
    const q=event.target.value.toLowerCase(); document.querySelector('#workload-table').innerHTML=workloadsTable(snapshot?.workloads.filter(w=>JSON.stringify([w.name,w.namespace,w.pods.map(p=>p.node)]).toLowerCase().includes(q)));
  });
  const filterTech=()=>{
    const q=document.querySelector('#tech-search').value.toLowerCase(),layer=document.querySelector('#tech-layer').value;
    document.querySelector('#tech-grid').innerHTML=techCards(catalog.filter(t=>(!layer||t.layer===layer)&&JSON.stringify([t.name,t.summary,t.role,t.layer]).toLowerCase().includes(q)));
  };
  document.querySelector('#tech-search')?.addEventListener('input',filterTech);
  document.querySelector('#tech-layer')?.addEventListener('change',filterTech);
  document.querySelector('#config-search')?.addEventListener('input',event=>{
    const q=event.target.value.toLowerCase(); document.querySelector('#config-list').innerHTML=configButtons(configs.files.filter(f=>(f.path+' '+f.description).toLowerCase().includes(q)),decodeURIComponent(location.hash.split('/').slice(1).join('/')));
  });
}
document.addEventListener('click',event=>{const button=event.target.closest('[data-config]');if(button)location.hash='configuration/'+encodeURIComponent(button.dataset.config);});
function updateFreshness() {
  const stale=!lastSuccess||Date.now()-lastSuccess>45000,partial=snapshot&&Object.values(snapshot.sources||{}).some(s=>!s.ok),old=snapshot?.generatedAt&&Date.now()-Date.parse(snapshot.generatedAt)>45000;
  const dot=document.querySelector('#live-dot'),label=document.querySelector('#freshness'),notice=document.querySelector('#notice');
  dot.className='dot '+(stale||old?'bad':partial?'warn':'');
  label.textContent=!snapshot?.generatedAt?'Waiting for first snapshot':`${stale||old?'Stale observations':partial?'Partial observations':'Live observations'} · ${age(snapshot.generatedAt)}`;
  notice.hidden=!(stale||old||partial);
  updateSecurityNotice();
  notice.textContent=stale||old?'Live observations are unavailable or out of date. Retained values may be stale; do not treat them as current health.':partial?'Some data sources could not be read. Affected observations may be retained from an earlier check. Unavailable: '+Object.entries(snapshot.sources).filter(([,v])=>!v.ok).map(([k])=>k).join(', ')+'.':'';
}
function updateSecurityNotice() {
  const el=document.querySelector('#security-count'); if(!el)return;
  const s=snapshot?.security, count=(s?.workItems||[]).filter(r=>r.status!=='closed'&&!r.resolutionVerified).length;
  el.textContent=!snapshotFresh()?'?':s?String(count):'…';
  el.title='Active infrastructure findings; resolved history is available in Updates & security';
}
async function getJson(path) { const response=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(10000)}); if(!response.ok)throw new Error('Read failed'); return response.json(); }
async function refresh() {
  if(refreshing)return; refreshing=true; document.querySelector('#refresh').disabled=true;
  try {const s=await getJson('/api/snapshot');if(!s||!Array.isArray(s.nodes)||!Array.isArray(s.services))throw new Error('Invalid snapshot');snapshot=s;lastSuccess=Date.now();if(['','overview','architecture','services','observability','reliability','security'].includes(location.hash.slice(1).split('/')[0]))render();else updateFreshness();}
  catch {lastSuccess=0;if(['','overview','architecture','services','observability','reliability','security'].includes(location.hash.slice(1).split('/')[0]))render();else updateFreshness();}
  finally {refreshing=false;document.querySelector('#refresh').disabled=false;}
}
function accountMenu(profile,origin) {
  const name=profile.preferredUsername||profile.preferred_username||profile.name||'Signed in';
  const subject=profile.user||profile.sub||'';
  const logout='/oauth2/sign_out?rd='+encodeURIComponent(origin+'/account/logout');
  return `<details class="account-menu"><summary aria-label="Account menu"><span class="account-avatar" aria-hidden="true">${esc(Array.from(name)[0].toUpperCase())}</span></summary><div class="account-popover"><strong>${esc(name)}</strong><span>Home Access account</span><code>${esc(subject)}</code><a href="${esc(origin)}/account">Home Access · Profile</a><a href="${esc(logout)}">Log out</a></div></details>`;
}
async function loadAccount() {
  const holder=document.querySelector('#account-menu');
  if(!holder?.dataset?.accessOrigin)return;
  try {
    const origin=new URL(holder.dataset.accessOrigin);
    if(origin.protocol!=='https:'||origin.pathname!=='/')return;
    holder.innerHTML=accountMenu(await getJson('/oauth2/userinfo'),origin.origin);
  } catch {holder.innerHTML='<a class="account-unavailable" href="/oauth2/sign_in">Account unavailable · Sign in</a>';}
}
loadAccount();
document.addEventListener('keydown',event=>{if(event.key==='Escape')document.querySelectorAll('.account-menu[open]').forEach(menu=>menu.removeAttribute('open'));});
document.querySelector('#refresh').addEventListener('click',refresh);
window.addEventListener('hashchange',()=>{render();window.scrollTo(0,0);});
Promise.allSettled([getJson('/api/catalog'),getJson('/api/configs')]).then(results=>{if(results[0].status==='fulfilled')catalog=results[0].value;if(results[1].status==='fulfilled')configs=results[1].value;render();refresh();});
setInterval(refresh,15000);setInterval(updateFreshness,1000);
