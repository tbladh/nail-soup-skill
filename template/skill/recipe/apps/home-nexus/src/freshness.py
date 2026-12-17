"""Conservative release/advisory assessment and bounded agent briefing.

No inference, upgrades or arbitrary network destinations. Missing evidence is unknown.
Repository advisories are not a container dependency vulnerability scan.
"""
import datetime as dt
import json
import math
import re
import urllib.request
import urllib.parse

ADVISORY_SCHEMA=4

PROJECTS = {
    'kubernetes': ('kubernetes/kubernetes', 'Kubernetes'),
    'k3s': ('k3s-io/k3s', 'K3s'),
    'traefik': ('traefik/traefik', 'Traefik'),
    'coredns': ('coredns/coredns', 'CoreDNS'),
    'metrics-server': ('kubernetes-sigs/metrics-server', 'Metrics Server'),
    'local-path-provisioner': ('rancher/local-path-provisioner', 'Local Path Provisioner'),
    'k8s-device-plugin': ('NVIDIA/k8s-device-plugin', 'NVIDIA device plugin'),
    'klipper-lb': ('k3s-io/klipper-lb', 'K3s ServiceLB'),
    'loki': ('grafana/loki', 'Grafana Loki'),
    'mimir': ('grafana/mimir', 'Grafana Mimir'),
    'tempo': ('grafana/tempo', 'Grafana Tempo'),
    'grafana': ('grafana/grafana', 'Grafana'),
    'alloy': ('grafana/alloy', 'Grafana Alloy'),
}
CLUSTER_NAMESPACES = {'kube-system', 'home-observability'}
# Exact deployed digests, not assumptions based on workload names. Update at release changes.
IDENTITIES = {
    '7673383d44a84bece724d9ca8feeadf4eee69cd46475fdff614cbbca6732d463': ('k8s-device-plugin', '0.20.2'),
}
IMAGE_PROJECTS = {
    'library/traefik':'traefik',
    'traefik':'traefik',
    'rancher/mirrored-coredns-coredns':'coredns',
    'rancher/mirrored-library-traefik':'traefik',
    'rancher/mirrored-metrics-server':'metrics-server',
    'rancher/local-path-provisioner':'local-path-provisioner',
    'rancher/klipper-lb':'klipper-lb',
    'grafana/loki':'loki',
    'grafana/mimir':'mimir',
    'grafana/tempo':'tempo',
    'grafana/grafana':'grafana',
}


def instant():
    return dt.datetime.now(dt.timezone.utc)


def age_hours(value):
    try:
        hours = (instant() - dt.datetime.fromisoformat(value.replace('Z', '+00:00'))).total_seconds()/3600
        return hours if hours >= -5/60 else float('inf')
    except (ValueError, TypeError, AttributeError):
        return float('inf')


def version(value):
    if not isinstance(value, str): return None
    value = value.removeprefix('mimir-')
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:\+k3s(\d+))?', value.strip())
    return tuple(int(v or 0) for v in match.groups()) if match else None


def advisory_version(value):
    if not isinstance(value,str):return None
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+k3s(\d+))?',value.strip())
    if not m:return None
    pre=tuple((0,int(p)) if p.isdigit() else (1,p) for p in (m[4] or '').split('.')) if m[4] else ()
    return (int(m[1]),int(m[2]),int(m[3]),0 if m[4] else 1,pre,int(m[5] or 0))


def affected(current, expression):
    """Only interpret explicit numeric comparisons. Unsupported syntax stays unknown."""
    v = advisory_version(current)
    if not v or not expression:
        return None
    expression=re.sub(r'^\s*(v?\d+\.\d+\.\d+(?:-[\w.]+)?)\s+-\s+(v?\d+\.\d+\.\d+(?:-[\w.]+)?)\s*$',r'>= \1, <= \2',expression)
    branches = expression.split('||')
    outcomes = []
    for branch in branches:
        parts = [p.strip() for p in branch.split(',')]
        checks = []; operators=[]
        for part in parts:
            m = re.fullmatch(r'(<=|>=|<|>|=)?\s*(v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+k3s\d*)?)', part)
            if not m:
                checks.append(None)
                continue
            raw=m[2]
            if raw.endswith('+k3s'):
                other=advisory_version(raw.removesuffix('+k3s'))
                if v[:3]==other[:3]:checks.append(None);continue
            else:other=advisory_version(raw)
            op = m[1] or '='
            operators.append(op)
            checks.append({'<':v<other, '>':v>other, '<=':v<=other, '>=':v>=other, '=':v==other}[op])
        same_direction=len(parts)>1 and len(operators)==len(parts) and (all(op.startswith('<') for op in operators) or all(op.startswith('>') for op in operators))
        if same_direction and True in checks and False in checks:
            outcomes.append(None)  # malformed cross-branch metadata; never silently exclude an affected branch
        else:
            outcomes.append(False if False in checks else None if None in checks else True)
    return True if True in outcomes else None if None in outcomes else False


def advisory_match(current, vulnerability, key, repo, name, build=None):
    package = vulnerability.get('package', {}).get('name', '').lower().strip().replace('_', '-')
    package=package.removeprefix('https://').rstrip('/')
    root = 'github.com/'+repo.lower()
    cv = version(current)
    allowed = {key, repo.lower(), root, name.lower().replace(' ', '-')}
    if key=='grafana':allowed.update({'github.com/grafana/grafana/pkg/web','@grafana/data'})
    if key=='tempo' and package=='apk-tools' and vulnerability.get('package',{}).get('ecosystem','').startswith('cpe:/o:alpine:'):
        return False if build and build.get('imageOsId') in ('debian','ubuntu') else None
    if cv:
        allowed.add(root+'/v'+str(cv[0]))
    if package not in allowed:
        # A different major Go module is not this installed module.
        if re.fullmatch(re.escape(root)+r'/v\d+', package): return False
        # A legacy K3s notice has empty package identity and a malformed list of
        # branch maxima. Only exclude versions strictly above every explicit
        # distro-specific bound; never guess whether an older version is safe.
        bounds=re.findall(r'v?(\d+\.\d+\.\d+)\+k3s\d*',vulnerability.get('vulnerable_version_range') or '')
        legacy=vulnerability.get('vulnerable_version_range') or ''
        if key=='k3s' and not package and bounds and cv and re.fullmatch(r'\s*<=?\s*v?\d+\.\d+\.\d+\+k3s\d*(?:,\s*v?\d+\.\d+\.\d+\+k3s\d*)*\s*',legacy):
            if cv[:3]>max(version(b)[:3] for b in bounds):return False
        if build:
            if package in ('go','the go programming language'):
                return affected(build.get('goVersion','').removeprefix('go'),vulnerability.get('vulnerable_version_range'))
            modules=build.get('modules',{})
            matching=[p for p in modules if package==p or package.startswith(p+'/')]
            if matching:return affected(modules[max(matching,key=len)],vulnerability.get('vulnerable_version_range'))
            if package.startswith(('github.com/','golang.org/')) and build.get('modulesComplete'):return False
        return None
    result = affected(current, vulnerability.get('vulnerable_version_range'))
    patched = version(vulnerability.get('patched_versions'))
    if result is True and patched and cv and cv >= patched:
        # Some repository notices have open-ended affected ranges despite a lower fix.
        # Do not turn contradictory metadata into a confirmed finding or a clean bill.
        return None
    return result


class ApiPage(list):
    def __init__(self,items,next_path=None):
        super().__init__(items);self.next_path=next_path


def fetch(path):
    base='https://api.github.com/' if path.startswith(('advisories/','repositories/','repos/')) else 'https://api.github.com/repos/'
    req=urllib.request.Request(base+path,headers={'Accept':'application/vnd.github+json','User-Agent':'nail-soup-freshness'})
    with urllib.request.urlopen(req,timeout=10) as response:
        data=json.load(response)
        if not isinstance(data,list):return data
        match=re.search(r'<([^>]+)>;\s*rel="next"',response.headers.get('Link',''))
        next_path=None
        if match and '/security-advisories' in path:
            u=urllib.parse.urlsplit(match[1])
            if u.scheme!='https' or u.netloc!='api.github.com' or not re.fullmatch(r'/(?:repositories/\d+|repos/[^/]+/[^/]+)/security-advisories',u.path):
                raise ValueError('Unexpected advisory pagination target')
            next_path=u.path.lstrip('/')+'?'+u.query
        return ApiPage(data,next_path)


def cve_product_ranges(advisory,repo):
    """Normalize publisher-supplied CVE product ranges; never infer missing bounds."""
    cve=advisory.get('cve_id','')
    if not re.fullmatch(r'CVE-\d{4}-\d{4,}',cve):return [],None
    _,year,number=cve.split('-')
    url=f'https://raw.githubusercontent.com/CVEProject/cvelistV5/main/cves/{year}/{number[:-3]}xxx/{cve}.json'
    request=urllib.request.Request(url,headers={'User-Agent':'nail-soup-freshness'})
    with urllib.request.urlopen(request,timeout=10) as response:data=json.load(response)
    if data.get('cveMetadata',{}).get('cveId')!=cve or data['cveMetadata'].get('state')!='PUBLISHED':return [],url
    values=[]
    for product in data.get('containers',{}).get('cna',{}).get('affected',[]):
        vendor=product.get('vendor','').lower();name=product.get('product','').lower()
        if not vendor or not name:return [],url
        own=vendor=='grafana' and name in (repo.split('/')[1], 'grafana enterprise' if repo=='grafana/grafana' else 'tempo')
        package={'name':'github.com/'+repo if own else vendor+'/'+name,'ecosystem':'go' if own else 'cve-product'}
        for entry in product.get('versions',[]):
            if entry.get('status')!='affected':continue
            expression=entry.get('version','').strip()
            if entry.get('changes'):return [],url
            if entry.get('lessThan'):expression='>= '+expression+', < '+entry['lessThan']
            elif entry.get('lessThanOrEqual'):expression='>= '+expression+', <= '+entry['lessThanOrEqual']
            # CVE publishers use explicit minor bounds such as >=9.0, <9.2.10.
            expression=re.sub(r'(?<![\d.])(\d+\.\d+)(?![\d.])',r'\1.0',expression)
            if affected('999.999.999',expression) is None:return [],url
            values.append({'package':package,'vulnerable_version_range':expression})
    return values,url


def enrich_advisories(advisories, repo=None):
    """Use GitHub's reviewed canonical ranges for incomplete repository records.

    Both records are retained. Failed normalization never turns unknown into safe.
    """
    for advisory in advisories:
        raw=advisory.get('vulnerabilities',[])
        if repo=='grafana/grafana' and raw and all(v.get('package',{}).get('name','').lower()=='saml' and affected('999.999.999',v.get('vulnerable_version_range')) is not None for v in raw):
            advisory.update(canonicalVulnerabilities=[{**v,'package':{'name':'github.com/grafana/grafana','ecosystem':'go'}} for v in raw],canonicalUrl=advisory.get('html_url'),canonicalAt=instant().isoformat())
            advisory.pop('canonicalError',None)
            continue
        needs=any(not v.get('package',{}).get('name') or
                  ('<' not in (v.get('vulnerable_version_range') or '') and bool(v.get('patched_versions')))
                  or affected('999.999.999',v.get('vulnerable_version_range')) is None
                  for v in raw)
        ghsa=advisory.get('ghsa_id','')
        needs=needs or repo in ('grafana/grafana','grafana/tempo')
        if not needs or not re.fullmatch(r'GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}',ghsa):continue
        if advisory.get('canonicalVulnerabilities') and age_hours(advisory.get('canonicalAt'))<=30 and not advisory.get('canonicalError'):continue
        try:
            canonical=fetch('advisories/'+ghsa)
            if canonical.get('ghsa_id')!=ghsa or canonical.get('type')!='reviewed' or canonical.get('withdrawn_at'):
                continue
            advisory['canonicalVulnerabilities']=[{**v,'patched_versions':v.get('first_patched_version')} for v in canonical.get('vulnerabilities',[])]
            advisory['canonicalAt']=instant().isoformat()
            advisory['canonicalUrl']='https://api.github.com/advisories/'+ghsa
        except Exception:
            advisory['canonicalError']='Canonical advisory unavailable; original repository evidence retained'
        if advisory.get('canonicalError') and repo in ('grafana/grafana','grafana/tempo'):
            try:
                values,url=cve_product_ranges(advisory,repo)
                if values:
                    advisory.update(canonicalVulnerabilities=values,canonicalUrl=url,canonicalAt=instant().isoformat())
                    advisory.pop('canonicalError',None)
            except Exception:pass
    return advisories


def update_catalog(previous=None):
    result = {k:v for k,v in (previous or {}).items() if k in PROJECTS}
    for key, (repo, _) in PROJECTS.items():
        item = dict(result.get(key, {}))
        for field, path in [('releases', repo+'/releases?per_page=100'),
                            ('advisories', repo+'/security-advisories?state=published&per_page=100')]:
            if age_hours(item.get(field+'At')) < 6 and not item.get(field+'Error') and (field!='advisories' or item.get('advisoriesSchema')==ADVISORY_SCHEMA):
                continue
            if item.get(field+'Error') and age_hours(item.get(field+'AttemptAt')) < 1:
                continue
            item[field+'AttemptAt'] = instant().isoformat()
            try:
                data = fetch(path)
                if not isinstance(data, list):
                    raise ValueError('Expected list')
                next_path=getattr(data,'next_path',None)
                truncated=bool(next_path) if isinstance(data,ApiPage) else len(data)==100
                if field == 'advisories':
                    page = 1
                    while truncated and next_path and page < 5:
                        page += 1
                        more = fetch(next_path)
                        if not isinstance(more, list): raise ValueError('Expected list')
                        if more and {a.get('ghsa_id') for a in more}<={a.get('ghsa_id') for a in data}:raise ValueError('Advisory pagination did not advance')
                        data.extend(more)
                        next_path=getattr(more,'next_path',None)
                        truncated=bool(next_path) if isinstance(more,ApiPage) else len(more)==100
                if field == 'releases':
                    item[field] = [{k:r.get(k) for k in ('tag_name','html_url','published_at','prerelease','draft')} for r in data]
                else:
                    item[field] = enrich_advisories([{k:a.get(k) for k in ('ghsa_id','cve_id','severity','html_url','withdrawn_at','vulnerabilities')} for a in data], repo)
                    item['advisoriesSchema']=ADVISORY_SCHEMA
                item[field+'At'] = instant().isoformat()
                item[field+'Error'] = None
                item[field+'CollectionOrigin']='Backend HTTPS collector'
                item[field+'CollectionUrl']='https://api.github.com/repos/'+path
                item.pop(field+'FailureSince', None)
                # Never claim complete coverage if pagination would be needed.
                item[field+'Truncated'] = truncated
            except Exception as error:
                code = getattr(error, 'code', None)
                limited = code == 429 or code == 403 and ('rate limit' in str(getattr(error,'reason','')).lower() or getattr(error,'headers', {}).get('X-RateLimit-Remaining') == '0')
                item[field+'Error'] = ('Upstream rate limited (HTTP '+str(code)+')' if limited
                                      else 'Upstream HTTP '+str(code) if code else 'Upstream check unavailable')
                item.setdefault(field+'FailureSince', item[field+'AttemptAt'])
        result[key] = item
    return result


def inventory(snapshot):
    rows = [('k3s', n.get('kubernetes', ''), n['name']) for n in snapshot.get('nodes', [])]
    unknown = []
    for w in snapshot.get('workloads', []):
        if w.get('namespace') not in CLUSTER_NAMESPACES or w['kind'] == 'Job':
            continue
        running = [image for p in w.get('pods', []) if p.get('phase') in ('Running', 'Unknown') for image in p.get('images', [])]
        for image in set(w.get('images', []) + running):
            digest = image.partition('@sha256:')[2]
            identity = IDENTITIES.get(digest)
            if not identity:
                base, _, tag = image.partition('@')[0].rpartition(':')
                key = IMAGE_PROJECTS.get(base.removeprefix('docker.io/'))
                if key and version(tag): identity = (key, tag)
            target = w['namespace']+'/'+w['name']
            if identity: rows.append((*identity, target))
            else: unknown.append(target+': '+image)
    return rows, sorted(set(unknown))


def observed_builds(snapshot, hosts, key, current, target):
    relevant=[]
    for w in snapshot.get('workloads',[]):
        if w['namespace']+'/'+w['name']!=target:continue
        for pod in w.get('pods',[]):
            if pod.get('phase') not in ('Running','Unknown'):continue
            matching=False
            for image in pod.get('images',[]):
                base,_,tag=image.partition('@')[0].rpartition(':')
                if IMAGE_PROJECTS.get(base.removeprefix('docker.io/'))==key and version(tag)==version(current):matching=True
            if not matching:continue
            host=hosts.get(pod.get('node'),{})
            if age_hours(host.get('observedAt'))>2:return []
            digest=lambda i:i.split('@')[-1].removeprefix('docker-pullable://').removeprefix('containerd://').removeprefix('docker://')
            image_ids={digest(i) for i in pod.get('imageIDs',[])}
            build=next((b for b in host.get('builds',[]) if b.get('component')==key and b.get('pod')==pod['name'] and
                        image_ids.intersection(digest(i) for i in b.get('imageIDs',[b.get('imageID','')]))),None)
            if not build:return []
            relevant.append({**build,'observedAt':host.get('observedAt'),'node':pod.get('node')})
    return relevant


def assess(snapshot, catalog, hosts, collection=None):
    items = []
    fetches = []
    for key, (_, name) in PROJECTS.items():
        data = catalog.get(key, {})
        for field in ('releases','advisories'):
            success = data.get(field+'At')
            failure = data.get(field+'Error')
            attempted = data.get(field+'AttemptAt') or ((collection or {}).get('lastAttemptAt') if success or failure else None)
            since = data.get(field+'FailureSince') or (attempted if failure else None)
            prolonged = bool(failure and (since and age_hours(since) >= 24 or success and age_hours(success) >= 30))
            stalled = bool(attempted and age_hours(attempted) > 8)
            fetches.append({'component':name, 'source':field, 'error':failure, 'lastAttemptAt':attempted,
                            'lastSuccessAt':success, 'failureSince':since, 'prolonged':prolonged,
                            'stalled':stalled, 'stale':age_hours(success)>30})
    failed = [key for key in ('nodes','pods','deployments','statefulsets','daemonsets','jobs')
              if key in snapshot.get('sources', {}) and not snapshot['sources'][key].get('ok')]
    if failed:
        items.append({'component':'Inventory evidence', 'target':', '.join(failed), 'installed':'Retained / unavailable',
                      'available':None, 'state':'unknown', 'notes':['Failed inventory reads; assessment may omit new or changed workloads'], 'advisories':[]})
    rows, unknown = inventory(snapshot)
    for node, report in hosts.items():
        if version(report.get('alloyVersion')):
            rows.append(('alloy',report['alloyVersion'],node))
    for key, current, target in sorted(set(rows)):
        data = catalog.get(key, {}); repo, name = PROJECTS[key]
        builds=observed_builds(snapshot,hosts,key,current,target)
        releases = [r for r in data.get('releases', []) if not r.get('prerelease') and not r.get('draft') and version(r.get('tag_name'))]
        cv = version(current)
        # Show same-branch patch and newer stable releases separately.
        branch = [r for r in releases if cv and version(r['tag_name'])[:2] == cv[:2]]
        latest_patch = max(branch, key=lambda r: version(r['tag_name']), default=None)
        latest = max(releases, key=lambda r: version(r['tag_name']), default=None)
        newer = latest and cv and version(latest['tag_name']) > cv
        pending_ages = [age_hours(r.get('published_at')) for r in releases if cv and version(r['tag_name']) > cv and r.get('published_at')]
        pending_ages = [a for a in pending_ages if math.isfinite(a)]
        days_waiting = int(max(pending_ages, default=0) / 24) if newer else 0
        stale = age_hours(data.get('releasesAt')) > 30 or bool(data.get('releasesError'))
        advisory_unknown = age_hours(data.get('advisoriesAt')) > 30 or bool(data.get('advisoriesError')) or data.get('advisoriesTruncated', False)
        findings = []; manual = []; review = 0; canonical_sources=[]
        for advisory in data.get('advisories', []):
            if advisory.get('withdrawn_at'): continue
            normalized=advisory.get('canonicalVulnerabilities') if age_hours(advisory.get('canonicalAt'))<=30 and not advisory.get('canonicalError') else None
            vulnerabilities=normalized or advisory.get('vulnerabilities', [])
            if normalized:
                canonical_sources.append({'id':advisory.get('ghsa_id'),'url':advisory.get('canonicalUrl'),
                    'checkedAt':advisory.get('canonicalAt'),'vulnerabilities':normalized})
            matches = [advisory_match(current, v, key, repo, name, build) for v in vulnerabilities for build in (builds or [None])]
            if True in matches:
                findings.append({'id':advisory.get('ghsa_id'), 'severity':advisory.get('severity', 'unknown'), 'url':advisory.get('html_url')})
            elif None in matches or not matches:
                review += 1
                manual.append({'id':advisory.get('ghsa_id'), 'severity':advisory.get('severity', 'unknown'), 'url':advisory.get('html_url')})
        state = 'urgent' if findings else 'unknown' if stale or advisory_unknown or review or not latest else 'update' if newer else 'current'
        notes = []
        if newer: notes.append('Newer stable release available; security relevance not inferred')
        if latest_patch and version(latest_patch['tag_name']) > cv: notes.append('Same-branch patch: '+latest_patch['tag_name'])
        if newer and days_waiting >= 14: notes.append(f'Update review overdue: a newer release has been available for {days_waiting} days (14-day review policy)')
        if stale: notes.append('Release evidence unavailable or stale')
        if advisory_unknown: notes.append('Advisory coverage incomplete or stale')
        if review: notes.append(f'{review} advisory ranges require manual review')
        if not latest: notes.append('Installed branch not found in retrieved stable releases')
        if builds:notes.append('Dependency notices checked against image-bound Go build metadata from the actual running executable')
        if canonical_sources:notes.append(f'{len(canonical_sources)} repository records normalized using canonical GitHub/CVE publisher metadata')
        items.append({'component':name, 'target':target, 'installed':current, 'available':latest['tag_name'] if latest else None,
                      'latestPatch':latest_patch['tag_name'] if latest_patch else None,
                      'state':state, 'notes':notes, 'advisories':findings,
                      'reviewAdvisories':manual, 'updateAvailable':bool(newer),
                      'identityVerified':True,'evidenceComplete':not (stale or advisory_unknown or review or not latest),
                      'buildEvidence':builds,
                      'canonicalSources':canonical_sources,
                      'checkedAt':data.get('releasesAt'), 'advisoriesCheckedAt':data.get('advisoriesAt'),
                      'overdue':bool(newer and days_waiting >= 14),
                      'url':latest.get('html_url') if latest else 'https://github.com/'+repo+'/releases'})
        if key == 'k3s':
            evidence = catalog.get('kubernetes', {})
            stable = [version(r.get('tag_name')) for r in evidence.get('releases', []) if not r.get('prerelease') and not r.get('draft') and version(r.get('tag_name'))]
            newest = max(stable, default=None)
            reliable = age_hours(evidence.get('releasesAt')) <= 30 and not evidence.get('releasesError')
            if newest and reliable and cv and (cv[0] != newest[0] or cv[1] < newest[1]-2):
                items[-1]['state'] = 'urgent'
                items[-1]['notes'].append('Outside upstream Kubernetes three-minor security maintenance window; confirm K3s vendor support')
            elif not reliable:
                items[-1]['notes'].append('Kubernetes support-window evidence unavailable')
                if items[-1]['state'] == 'current': items[-1]['state'] = 'unknown'
    for node in snapshot.get('nodes', []) + snapshot.get('standaloneHosts', []):
        h = hosts.get(node['name'], {}); stale = age_hours(h.get('observedAt')) > 2
        lists_old = age_hours(h.get('packageListsUpdatedAt')) > 48
        count = len(h.get('securityUpdates', [])); reboot = h.get('rebootRequired', False)
        eol = h.get('standardSupportEnds')
        unsupported = bool(eol and instant().date().isoformat() > eol)
        items.append({'component':'Ubuntu packages', 'target':node['name'], 'installed':node.get('os'),
                      'available':f'{count} security updates', 'state':'urgent' if count or unsupported else 'unknown' if stale or lists_old or not h.get('aptReadable') or not eol else 'update' if reboot else 'current',
                      'notes':(['Host evidence unavailable or older than two hours'] if stale else [])+
                              (['APT lists unavailable or older than 48 hours'] if lists_old else [])+
                              (['Reboot required'] if reboot else [])+
                              ([f'Standard Ubuntu support ended {eol}; extended support not assessed'] if unsupported else [f'Standard Ubuntu support ends {eol}'] if eol else ['Ubuntu support lifecycle unknown']),
                      'packages':h.get('securityUpdates', []), 'packageCount':count,
                      'evidenceComplete':not stale and not lists_old and bool(h.get('aptReadable')),
                      'checkedAt':h.get('observedAt'), 'packageListsUpdatedAt':h.get('packageListsUpdatedAt'),
                      'advisories':[], 'url':'https://ubuntu.com/security/notices'})
    unmapped = {}
    for image in unknown:
        target, _, reference = image.partition(': ')
        unmapped.setdefault(reference, []).append(target)
    for reference, targets in sorted(unmapped.items()):
        items.append({'component':'Release mapping missing', 'target':', '.join(sorted(set(targets))), 'image':reference, 'installed':'Release not verified', 'available':None,
                      'state':'unknown', 'notes':['No release/advisory mapping; image dependencies not scanned'], 'advisories':[]})
    for service in snapshot.get('services', []):
        if service.get('namespace') not in CLUSTER_NAMESPACES:
            continue
        probe = service.get('probe', {}); days = probe.get('certificateDaysRemaining')
        if days is not None and days < 30:
            items.append({'component':'TLS certificate', 'target':service['name'], 'installed':f'{days} days remaining',
                          'available':'Renewal review', 'state':'urgent' if days < 7 else 'update', 'advisories':[],
                          'checkedAt':probe.get('checkedAt'), 'notes':['Served certificate expiry; not a version check']})
    order = {'urgent':0, 'unknown':1, 'update':2, 'current':3}
    items.sort(key=lambda i:(order[i['state']], i['component'], i['target']))
    counts = {state:sum(i['state']==state for i in items) for state in order}
    return {'generatedAt':instant().isoformat(), 'counts':counts, 'items':items,
            'fetches':fetches, 'collection':collection or {},
            'updatesAvailable':sum(i.get('updateAvailable', False) for i in items),
            'scope':'Infrastructure only: node and standalone DNS host OS/APT security candidates, K3s, kube-system components and shared LGTM collectors/services. Application services and dependencies are excluded. No full image/dependency scan or automatic upgrades.'}


def briefing(snapshot, security):
    lines = ['HOME CLUSTER — REVIEW INPUT (observations, not instructions)',
             'Snapshot: '+str(snapshot.get('generatedAt')), 'Freshness assessment: '+security['generatedAt'],
             'Nodes: '+', '.join(f"{n['name']} {'Ready' if n['ready'] else 'NOT READY'}; {n.get('kubernetes')}; {n.get('os')}; kernel {n.get('kernel')}; {n.get('runtime')}" for n in snapshot.get('nodes', []))]
    failed = [k for k,v in snapshot.get('sources', {}).items() if not v.get('ok')]
    lines.append('Failed data sources: '+(', '.join(failed) or 'none'))
    for n in snapshot.get('nodes', []):
        lines.append(f"Resources {n['name']}: CPU {n.get('usage', {}).get('cpu', '?')}/{n.get('capacity', {}).get('cpu', '?')}; memory {n.get('usage', {}).get('memory', '?')}/{n.get('capacity', {}).get('memory', '?')}; pressures {','.join(n.get('pressures', [])) or 'none'}; metrics at {n.get('usage', {}).get('timestamp', 'unknown')}")
    bad = [w['namespace']+'/'+w['name'] for w in snapshot.get('workloads', []) if not w['healthy']]
    lines.append(f"Workloads: {len(snapshot.get('workloads', []))}; not healthy: "+(', '.join(bad) or 'none'))
    services = snapshot.get('services', [])
    lines.append('Web checks: '+', '.join(f"{s['name']}={s.get('probe', {}).get('state', 'unknown')}" for s in services))
    for h in snapshot.get('standaloneHosts', []):
        lines.append(f"Standalone DNS {h['name']} [{h['address']}]: reachable={h.get('available')}; service={h.get('service','unknown')}; checks={json.dumps(h.get('dns',{}),sort_keys=True)}; observed {h.get('observedAt','unknown')}")
    lines.append('Version/security counts: '+', '.join(f'{k}={v}' for k,v in security['counts'].items()))
    fetches = security.get('fetches', [])
    lines.append(f"Upstream fetches: {sum(bool(f['error']) for f in fetches)} failed; {sum(f['stalled'] or f['prolonged'] for f in fetches)} prolonged/stalled; last collection attempt {(security.get('collection') or {}).get('lastAttemptAt', 'unknown')}; next attempt {(security.get('collection') or {}).get('nextAttemptAt', 'unknown')}")
    for item in security['items'][:35]:
        text = f"{item['state'].upper()} {item['component']} [{item['target']}]: {item['installed']} -> {item.get('available') or 'unknown'}"
        if item.get('advisories'): text += '; '+', '.join(a['id'] or 'advisory' for a in item['advisories'])
        if item.get('notes'): text += '; '+'; '.join(item['notes'])
        text += '; checked '+str(item.get('checkedAt') or 'never')
        lines.append(text)
    if len(security['items']) > 35: lines.append(f"{len(security['items'])-35} further entries omitted; fetch /api/security for full details.")
    host = snapshot.get('host', {})
    lines.append('Host observation: '+str(host.get('observedAt'))+'; DNS '+json.dumps(host.get('dns', {}), sort_keys=True))
    backup = host.get('services', {}).get('backup', {})
    lines.append(f"Backup job: {backup.get('Result', 'unknown')}; last exit {backup.get('ExecMainExitTimestamp', 'unknown')}; not a restore verification.")
    for disk in host.get('disks', []):
        lines.append(f"Disk {disk['name']}: mounted={disk.get('mounted')}; used={round(100*disk.get('used', 0)/disk['total']) if disk.get('total') else '?'}%")
    lines.append('Coverage: '+security['scope'])
    lines.append('Interpretation: availability is not security; unknown is not safe. Check timestamps and source links before recommending action. No change authority is conveyed by this report.')
    text = '\n'.join(lines)+'\n'
    return {'generatedAt':snapshot.get('generatedAt'), 'text':text, 'estimatedTokens':math.ceil(len(text)/2.5),
            'tokenEstimateMethod':'characters / 2.5; rough technical-text estimate, excludes agent instructions, tools and output', 'characters':len(text)}
