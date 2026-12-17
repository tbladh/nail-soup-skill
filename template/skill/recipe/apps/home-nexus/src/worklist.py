"""Deterministic findings + persistent agent workflow. Workflow is never evidence.

Run the CLI inside the nexus container through authorized controller access.
The LAN API remains read-only. SQLite stores only derived findings and audit notes.
"""
import argparse
from contextlib import contextmanager
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import urllib.request

DB = Path(os.environ.get('PORTAL_WORKLIST_DB', '/cache/worklist.sqlite3'))


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def fresh(value, hours):
    try:
        delta = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(value.replace('Z', '+00:00'))).total_seconds()
        return -300 <= delta <= hours * 3600
    except (AttributeError, TypeError, ValueError):
        return False


def identity(component, target, node, package=''):
    return 'SEC-' + hashlib.sha256(json.dumps([component, target, node, package]).encode()).hexdigest()[:12].upper()


def candidates(snapshot, security):
    """One row per affected location/node/package, derived solely from observations."""
    rows = []
    source_ok = fresh(snapshot.get('generatedAt'), 45/3600) and bool(snapshot.get('sources')) and all(v.get('ok') for v in snapshot.get('sources', {}).values())
    for item in security.get('items', []):
        for target in item['target'].split(', '):
            placements = sorted({p['node'] for w in snapshot.get('workloads', [])
                                 if w['namespace']+'/'+w['name'] == target for p in w.get('pods', [])})
            if not placements:
                placements = [target if any(n['name'] == target for n in snapshot.get('nodes', []) + snapshot.get('standaloneHosts', [])) else '']
            packages = item.get('packages') or [None]
            for node in placements:
                for package in packages:
                    component = item['component']
                    package_name = package['package'] if package else ''
                    complete = item.get('evidenceComplete', item['state'] == 'current')
                    rows.append({'id': identity(component, target, node, package_name or item.get('image', '')),
                        'component': component, 'package': package_name, 'node': node, 'target': target,
                        'image':item.get('image'),'identityVerified':item.get('identityVerified',False),'evidenceComplete':complete,
                        'installed': package['installed'] if package else item.get('installed'),
                        'available': package['fixed'] if package else item.get('available'),
                        'latestPatch': item.get('latestPatch'),
                        'buildEvidence': item.get('buildEvidence', []),
                        'canonicalSources': item.get('canonicalSources', []),
                        'versionMeaning': 'APT security candidate (not upstream latest)' if package else 'Latest stable release / observed candidate',
                        'assessment': item['state'], 'checkedAt': item.get('checkedAt'),
                        'advisories': item.get('advisories', []),
                        'reviewAdvisories': item.get('reviewAdvisories', []),
                        'url': item.get('url'), 'notes': item.get('notes', []),
                        'nextStep': 'Inspect source evidence and coverage; plan an authorized update or repair the failing check. Verify after the change.',
                        'doneWhen': 'Automatically closes when fresh backend evidence verifies this finding is resolved.',
                        'evidenceOrigin': 'algorithmic',
                        'resolutionVerified': bool(source_ok and complete and item['state'] == 'current')})
    return rows


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, payload TEXT NOT NULL, status TEXT NOT NULL, assignee TEXT, blocker TEXT, verification TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY, task TEXT, at TEXT, actor TEXT, action TEXT, note TEXT)')
    try:
        with db:
            yield db
    finally:
        db.close()


def reconcile(snapshot, security, path=DB):
    # A rolling update can expose several versions under the same stable task ID.
    # Keep the strongest finding; a newer healthy revision cannot erase an old pod.
    observed={}
    severity={'urgent':0,'unknown':1,'update':2,'current':3}
    for row in candidates(snapshot,security):
        old=observed.get(row['id'])
        if old is None:
            observed[row['id']]=row
        else:
            winner=min((old,row),key=lambda r:severity[r['assessment']])
            observed[row['id']]={**winner,
                'resolutionVerified':old['resolutionVerified'] and row['resolutionVerified'],
                'installed':' / '.join(dict.fromkeys([old['installed'],row['installed']])),
                'notes':list(dict.fromkeys(old['notes']+row['notes']))}
    current_ids = set(observed)
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        existing = {row[0]: row for row in db.execute('SELECT id,payload,status,assignee,blocker,verification FROM tasks')}
        # A package disappearing from a fresh, complete APT report can be verified;
        # a missing node/workload or failed collection can never verify resolution.
        hosts = {(i['target']): i for i in security.get('items', []) if i['component'] == 'Ubuntu packages'}
        source_ok = fresh(snapshot.get('generatedAt'), 45/3600) and bool(snapshot.get('sources')) and all(v.get('ok') for v in snapshot.get('sources', {}).values())
        placement_ok=source_ok and all(snapshot.get('sources',{}).get(k,{}).get('ok') for k in ('nodes','pods','deployments','statefulsets','daemonsets'))
        for task_id, record in existing.items():
            if task_id in observed:
                continue
            previous = json.loads(record[1])
            host = hosts.get(previous['target'])
            resolved = bool(previous.get('package') and host and host.get('evidenceComplete') and source_ok
                            and previous['package'] not in {p['package'] for p in host.get('packages', [])})
            checked_at = host.get('checkedAt') if resolved else previous.get('checkedAt')
            reason = 'No longer pending in fresh complete APT evidence; installed version after remediation is not collected.'
            if previous['component']=='Ubuntu packages' and not previous.get('package') and host and source_ok and host.get('evidenceComplete'):
                resolved=True;checked_at=host.get('checkedAt')
                reason='Fresh complete host package evidence supersedes the former component summary; current package findings remain separate.'
            if previous['component'] == 'Inventory evidence':
                source = snapshot.get('sources', {}).get(previous['target'], {})
                resolved = bool(source_ok and source.get('ok') and fresh(source.get('observedAt'), 45/3600))
                checked_at = source.get('observedAt')
                reason = 'The previously failing inventory source now has a fresh successful backend observation.'
            elif previous['component'] == 'Release mapping missing':
                replacements = [r for key,r in observed.items() if key in current_ids and r['target']==previous['target'] and r['node']==previous['node']]
                resolved = bool(placement_ok and replacements and all(r.get('identityVerified') and r['component']!='Release mapping missing' for r in replacements))
                checked_at = snapshot.get('generatedAt') if resolved else previous.get('checkedAt')
                reason = 'The same observed workload/node now has mapped current component evidence and no unmapped image finding.'
            # Relocation is distinct from an absent workload. Require a live,
            # complete replacement, a Ready old node and no active old placement.
            workload=next((x for x in snapshot.get('workloads',[]) if x['namespace']+'/'+x['name']==previous['target']),None)
            old_node=next((n for n in snapshot.get('nodes',[]) if n['name']==previous['node']),{})
            replacement_rows=[r for key,r in observed.items() if key in current_ids and r['target']==previous['target']]
            active_placements=[p for p in (workload or {}).get('pods',[]) if p.get('phase') in ('Running','Unknown')]
            if not resolved and placement_ok and (old_node.get('ready') or not previous.get('node')) and active_placements and replacement_rows:
                same_component=previous['component']=='Release mapping missing' or all(r['component']==previous['component'] for r in replacement_rows)
                if same_component and all(r.get('identityVerified') and r['component']!='Release mapping missing' for r in replacement_rows) and not any(p['node']==previous['node'] for p in active_placements):
                    resolved=True;checked_at=snapshot.get('generatedAt')
                    reason='Fresh complete inventory confirms the former placement is absent and every active replacement has verified component identity; newer findings remain separate.'
            previous['resolutionEvidence']={'observedAt':checked_at,'reason':reason,'replacementTaskIds':[r['id'] for r in observed.values() if r['target']==previous['target'] and r['id']!=task_id]} if resolved else None
            previous.update(resolutionVerified=resolved, assessment='current' if resolved else 'unknown',
                            checkedAt=checked_at,
                            notes=[reason if resolved else 'Finding not present in the current inventory; resolution is not established.'])
            # Keep the last actually observed version, never invent the new version.
            previous['versionMeaning'] = 'Last observed installed / candidate; see resolution evidence'
            observed[task_id] = previous
        result = []
        for task_id, item in observed.items():
            record = existing.get(task_id)
            if not record and item['assessment'] == 'current':
                continue
            status, assignee, blocker, verification = record[2:] if record else ('open', None, None, None)
            if status == 'closed' and item['assessment'] != 'current':
                status = 'open'
                db.execute('INSERT INTO activity(task,at,actor,action,note) VALUES(?,?,?,?,?)',
                           (task_id, now(), 'backend', 'reopened', 'Finding returned or resolution coverage lost'))
            if item['resolutionVerified']:
                evidence=item.get('resolutionEvidence') or {'observedAt':item.get('checkedAt'),'reason':'Fresh complete backend evidence confirms this finding is current.'}
                item['resolutionEvidence']=evidence
                if status!='closed':
                    status='closed';blocker=None;verification=evidence['reason']+' Evidence time: '+str(evidence.get('observedAt'))
                    db.execute('INSERT INTO activity(task,at,actor,action,note) VALUES(?,?,?,?,?)',
                               (task_id,now(),'backend','auto-closed',verification))
                item['nextStep'] = ('No action; continue backend monitoring.' if status=='closed' else
                                    'Review the backend resolution evidence, then explicitly close this work item.')
            db.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?,?)',
                       (task_id, json.dumps(item), status, assignee, blocker, verification))
            history = [{'at':r[0], 'actor':r[1], 'action':r[2], 'note':r[3],
                        'origin':'backend' if r[1]=='backend' else 'controller-authored workflow'} for r in db.execute(
                'SELECT at,actor,action,note FROM activity WHERE task=? ORDER BY id', (task_id,))]
            result.append({**item, 'status':status, 'assignee':assignee, 'blocker':blocker,
                           'verification':verification, 'workflowOrigin':'controller-authored workflow' if any(h['origin']!='backend' for h in history) else 'backend created',
                           'activity':history})
    order = {'urgent':0, 'unknown':1, 'update':2, 'current':3}
    return sorted(result, key=lambda r:(r['status']=='closed', order[r['assessment']], r['component'], r['node'], r['package']))


def transition(task_id, action, actor, note, live, path=DB):
    if not fresh(live.get('generatedAt'), 45/3600) or live.get('stale'):
        raise ValueError('Fresh backend observation required; retry after collector recovery.')
    with connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        record = db.execute('SELECT status,assignee,payload FROM tasks WHERE id=?', (task_id,)).fetchone()
        if not record:
            raise ValueError('Unknown task ID; tasks must originate from backend findings.')
        if record[0] == 'closed' and action not in ('reopen','close'):
            raise ValueError('Task is closed; use explicit reopen before changing its workflow.')
        if action == 'claim' and record[0] == 'in-progress' and record[1] != actor:
            raise ValueError('Already claimed by another actor.')
        if action == 'close':
            item = next((i for i in live.get('workItems', []) if i['id'] == task_id), None)
            if not item or not item['resolutionVerified'] or not json.loads(record[2]).get('resolutionVerified'):
                raise ValueError('Backend has not verified resolution. Agent notes cannot override evidence.')
        status = {'claim':'in-progress', 'block':'blocked', 'close':'closed', 'reopen':'open'}[action]
        db.execute('UPDATE tasks SET status=?,assignee=?,blocker=?,verification=? WHERE id=?',
                   (status, actor, note if action=='block' else None, note if action=='close' else None, task_id))
        db.execute('INSERT INTO activity(task,at,actor,action,note) VALUES(?,?,?,?,?)', (task_id,now(),actor,action,note))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['list','claim','block','close','reopen'])
    parser.add_argument('id', nargs='?')
    parser.add_argument('--actor')
    parser.add_argument('--note')
    args = parser.parse_args()
    with urllib.request.urlopen('http://127.0.0.1:8090/api/security', timeout=10) as response:
        live = json.load(response)
    if args.action == 'list':
        print(json.dumps(live.get('workItems', []), indent=2))
        return
    if not args.id or not args.actor or not args.note:
        parser.error('Transitions require an existing ID, --actor and --note.')
    try:
        transition(args.id, args.action, args.actor, args.note, live)
    except ValueError as error:
        parser.exit(1, str(error)+'\n')
    print('Workflow recorded. Observed evidence is unchanged; visible after the next collection.')


if __name__ == '__main__':
    main()
