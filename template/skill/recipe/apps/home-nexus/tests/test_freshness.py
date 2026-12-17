import datetime as dt
import unittest
from unittest.mock import patch
import freshness as f


def catalog(releases=None, advisories=None):
    now = f.instant().isoformat()
    return {'releases':releases or [{'tag_name':'v1.2.3', 'html_url':'https://example.test/release'}],
            'releasesAt':now, 'advisoriesAt':now, 'advisoriesSchema':4, 'advisories':advisories or []}


class Freshness(unittest.TestCase):
    def test_advisory_prereleases_and_distribution_build_bounds(self):
        self.assertFalse(f.affected('3.8.1','>= v3.8.0-rc.1, <= v3.8.0-rc.3'))
        self.assertTrue(f.affected('3.8.0-rc.2','>= v3.8.0-rc.1, <= v3.8.0-rc.3'))
        self.assertFalse(f.affected('v1.37.3+k3s1','<=v1.35.2+k3s1'))
        self.assertFalse(f.affected('v1.37.3+k3s1','<=v1.33.9+k3s'))
        self.assertIsNone(f.affected('v1.33.9+k3s1','<=v1.33.9+k3s'))
        self.assertIsNone(f.affected('1.21.1','<=1.21.2, <=1.20.9'))
        self.assertFalse(f.affected('1.27.4','<=1.21.2, <=1.20.9'))

    def test_dependency_notices_require_actual_build_evidence(self):
        vulnerability={'package':{'name':'golang.org/x/oauth2/jws'},'vulnerable_version_range':'< v0.27.0'}
        self.assertIsNone(f.advisory_match('3.8.1',vulnerability,'traefik','traefik/traefik','Traefik'))
        build={'modules':{'golang.org/x/oauth2':'v0.30.0'},'modulesComplete':True,'goVersion':'go1.27.4'}
        self.assertFalse(f.advisory_match('3.8.1',vulnerability,'traefik','traefik/traefik','Traefik',build))
        build['modules']['golang.org/x/oauth2']='v0.26.0'
        self.assertTrue(f.advisory_match('3.8.1',vulnerability,'traefik','traefik/traefik','Traefik',build))

    def test_legacy_k3s_metadata_excludes_only_versions_above_all_explicit_bounds(self):
        vulnerability={'package':{'name':''},'vulnerable_version_range':'<= v1.19.12+k3s1, v1.20.8+k3s1, v1.21.2+k3s1'}
        self.assertFalse(f.advisory_match('v1.37.3+k3s1',vulnerability,'k3s','k3s-io/k3s','K3s'))
        self.assertIsNone(f.advisory_match('v1.20.0+k3s1',vulnerability,'k3s','k3s-io/k3s','K3s'))

    def test_canonical_reviewed_metadata_is_retained_with_original_evidence(self):
        advisory={'ghsa_id':'GHSA-abcd-efgh-1234','vulnerabilities':[{'package':{'name':''},'vulnerable_version_range':'<1.0.0'}]}
        canonical={'ghsa_id':advisory['ghsa_id'],'type':'reviewed','vulnerabilities':[{'package':{'name':'github.com/example/project'},'vulnerable_version_range':'<1.0.0','first_patched_version':'1.0.0'}]}
        with patch.object(f,'fetch',return_value=canonical):result=f.enrich_advisories([advisory])[0]
        self.assertEqual(result['vulnerabilities'][0]['package']['name'],'')
        self.assertEqual(result['canonicalVulnerabilities'][0]['patched_versions'],'1.0.0')

    def test_tempo_foreign_os_notice_requires_image_bound_os_evidence(self):
        v={'package':{'name':'apk-tools','ecosystem':'cpe:/o:alpine:alpine_linux:3.10'},'vulnerable_version_range':'2.10.4-r2'}
        self.assertIsNone(f.advisory_match('3.1.2',v,'tempo','grafana/tempo','Grafana Tempo'))
        self.assertFalse(f.advisory_match('3.1.2',v,'tempo','grafana/tempo','Grafana Tempo',{'imageOsId':'debian'}))
        self.assertIsNone(f.advisory_match('3.1.2',v,'tempo','grafana/tempo','Grafana Tempo',{'imageOsId':'alpine'}))

    def test_publisher_feature_range_and_cve_bounds_remain_specific(self):
        self.assertFalse(f.affected('13.4.0','6.3.0-beta1 - 9.3.1'))
        self.assertTrue(f.affected('9.3.1','6.3.0-beta1 - 9.3.1'))
        raw={'ghsa_id':'GHSA-test','html_url':'https://github.com/grafana/grafana/security/advisories/GHSA-test','vulnerabilities':[{'package':{'name':'SAML'},'vulnerable_version_range':'6.3.0-beta1 - 9.3.1'}]}
        enriched=f.enrich_advisories([raw],'grafana/grafana')[0]
        v=enriched['canonicalVulnerabilities'][0]
        self.assertFalse(f.advisory_match('13.4.0',v,'grafana','grafana/grafana','Grafana'))
        self.assertTrue(f.advisory_match('9.3.1',v,'grafana','grafana/grafana','Grafana'))

    def test_publisher_cve_identity_and_minor_bounds(self):
        import io,json
        record={'cveMetadata':{'cveId':'CVE-2022-23552','state':'PUBLISHED'},'containers':{'cna':{'affected':[{'vendor':'grafana','product':'grafana','versions':[{'version':'>= 9.3, < 9.3.4','status':'affected'}]}]}}}
        def response(*args,**kwargs):return io.BytesIO(json.dumps(record).encode())
        with patch.object(f.urllib.request,'urlopen',side_effect=response):
            values,url=f.cve_product_ranges({'cve_id':'CVE-2022-23552'},'grafana/grafana')
            self.assertFalse(f.affected('13.4.0',values[0]['vulnerable_version_range']))
            self.assertTrue(f.affected('9.3.3',values[0]['vulnerable_version_range']))
            self.assertIn('CVEProject/cvelistV5',url)
            self.assertFalse(f.cve_product_ranges({'cve_id':'CVE-2022-11111'},'grafana/grafana')[0])

    def test_advisory_cursor_pagination_does_not_repeat_page_one(self):
        now=f.instant().isoformat();old={key:catalog() for key in f.PROJECTS}
        old['traefik']['advisoriesAt']='2000-01-01T00:00:00Z'
        first=f.ApiPage([{'ghsa_id':'GHSA-one','vulnerabilities':[]}],'repositories/42/security-advisories?after=cursor')
        second=f.ApiPage([{'ghsa_id':'GHSA-two','vulnerabilities':[]}])
        with patch.object(f,'fetch',side_effect=[first,second]) as fetch:
            result=f.update_catalog(old)
        self.assertEqual(fetch.call_args_list[1].args[0],'repositories/42/security-advisories?after=cursor')
        self.assertEqual(len(result['traefik']['advisories']),2)
        self.assertFalse(result['traefik']['advisoriesTruncated'])
        self.assertEqual(result['traefik']['advisoriesSchema'],f.ADVISORY_SCHEMA)

    def test_build_evidence_requires_the_running_pod_and_image_digest(self):
        now=f.instant().isoformat()
        pod={'name':'traefik-live','namespace':'kube-system','node':'node','phase':'Running',
             'images':['docker.io/library/traefik:v3.8.1@sha256:index'],
             'imageIDs':['docker.io/library/traefik@sha256:index']}
        snapshot={'workloads':[{'name':'traefik','namespace':'kube-system','pods':[pod]}]}
        host={'observedAt':now,'builds':[{'component':'traefik','pod':'traefik-live',
            'imageID':'sha256:config','imageIDs':['sha256:config','docker.io/library/traefik@sha256:index'],
            'goVersion':'go1.27.4','modules':{'golang.org/x/oauth2':'v0.38.0'}}]}
        self.assertEqual(len(f.observed_builds(snapshot,{'node':host},'traefik','3.8.1','kube-system/traefik')),1)
        pod['imageIDs']=['sha256:different']
        self.assertFalse(f.observed_builds(snapshot,{'node':host},'traefik','3.8.1','kube-system/traefik'))
        pod['imageIDs']=['sha256:index'];host['observedAt']='2000-01-01T00:00:00+00:00'
        self.assertFalse(f.observed_builds(snapshot,{'node':host},'traefik','3.8.1','kube-system/traefik'))

    def test_application_images_are_excluded_even_when_using_known_core_images(self):
        s={'workloads':[{'name':'app','namespace':'example-product','kind':'Deployment',
                         'images':['rancher/klipper-lb:v0.4.18','python@sha256:test']} ]}
        self.assertEqual(f.inventory(s), ([], []))

    def test_servicelb_uses_its_own_release_stream(self):
        s={'workloads':[{'name':'svclb-traefik-test','namespace':'kube-system','kind':'DaemonSet',
                         'images':['rancher/klipper-lb:v0.4.18']} ]}
        rows, unknown=f.inventory(s)
        self.assertEqual(rows[0][:2], ('klipper-lb','v0.4.18'))
        self.assertFalse(unknown)

    def test_removed_application_sources_are_not_polled_or_retained(self):
        old={key:catalog() for key in f.PROJECTS}
        old['application']={'releasesError':'Unavailable'}
        with patch.object(f,'fetch',side_effect=AssertionError('Unexpected source polling')):
            new=f.update_catalog(old)
        self.assertNotIn('application',new)

    def test_failed_sources_observe_one_hour_backoff(self):
        old={key:catalog() for key in f.PROJECTS}
        old['coredns'].update(releasesError='Unavailable',releasesAttemptAt=f.instant().isoformat())
        with patch.object(f,'fetch',side_effect=AssertionError('Retry too soon')) as fetch:
            f.update_catalog(old)
        fetch.assert_not_called()

    def test_ranges_are_conservative_and_k3s_builds_compare(self):
        self.assertTrue(f.affected('1.2.3', '>= 1.0.0, < 1.2.4'))
        self.assertFalse(f.affected('1.2.4', '< 1.2.4'))
        self.assertIsNone(f.affected('1.2.3', '~1.2'))
        self.assertGreater(f.version('v1.35.11+k3s2'), f.version('v1.35.11+k3s1'))

    def test_unknown_digests_are_not_assigned_versions_by_workload_name(self):
        rows, unknown = f.inventory({'workloads':[{'name':'traefik','namespace':'kube-system','kind':'Deployment','images':['example@sha256:new']} ]})
        self.assertFalse(rows)
        self.assertEqual(len(unknown), 1)

    def test_running_old_pod_is_not_hidden_by_new_controller_image(self):
        workload={'name':'dns','namespace':'kube-system','kind':'Deployment',
                  'images':['rancher/mirrored-coredns-coredns:1.15.0'],
                  'pods':[{'phase':'Running','images':['rancher/mirrored-coredns-coredns:1.14.0']}]}
        rows, _=f.inventory({'workloads':[workload]})
        self.assertEqual({row[1] for row in rows}, {'1.15.0','1.14.0'})

    def test_inconsistent_advisory_fix_metadata_needs_review(self):
        v = {'package':{'name':'traefik'}, 'vulnerable_version_range':'>= 1.86.0', 'patched_versions':'1.86.3'}
        self.assertIsNone(f.advisory_match('1.112.3', v, 'traefik', 'traefik/traefik', 'Traefik'))

    def test_updates_are_visible_even_when_advisory_coverage_is_unknown(self):
        c=catalog([{'tag_name':'v1.2.4','html_url':'https://example.test/release'}]); c['advisoriesError']='Unavailable'
        with patch.object(f, 'inventory', return_value=([('traefik','1.2.3','ai/proxy')], [])):
            result=f.assess({}, {'traefik':c}, {})
        self.assertEqual(result['counts']['unknown'], 1)
        self.assertEqual(result['updatesAvailable'], 1)

    def test_old_evidence_cannot_report_current(self):
        c = catalog(); c['releasesAt'] = '2000-01-01T00:00:00+00:00'
        with patch.object(f, 'inventory', return_value=([('traefik','1.2.3','ai/proxy')], [])):
            result = f.assess({}, {'traefik':c}, {})
        self.assertEqual(result['counts']['unknown'], 1)

    def test_recent_successful_sources_are_not_polled_again(self):
        old={key:catalog() for key in f.PROJECTS}
        with patch.object(f, 'fetch', side_effect=AssertionError('Unexpected source polling')):
            new=f.update_catalog(old)
        self.assertEqual(new, old)

    def test_failure_age_persists_and_success_clears_it(self):
        start='2026-01-01T00:00:00+00:00'
        old={key:catalog() for key in f.PROJECTS}
        old['coredns'].update(releasesError='Unavailable', releasesFailureSince=start)
        with patch.object(f,'fetch',side_effect=OSError('private diagnostic')):
            failed=f.update_catalog(old)
        self.assertEqual(failed['coredns']['releasesFailureSince'], start)
        self.assertTrue(failed['coredns']['releasesAttemptAt'])
        failed['coredns']['releasesAttemptAt']=start
        with patch.object(f,'fetch',return_value=[]):
            recovered=f.update_catalog(failed)
        self.assertIsNone(recovered['coredns']['releasesError'])
        self.assertNotIn('releasesFailureSince', recovered['coredns'])

    def test_old_failures_are_distinct_from_new_failures(self):
        old={'coredns':{'releasesError':'Unavailable','releasesFailureSince':'2000-01-01T00:00:00+00:00'}}
        result=f.assess({},old,{}, {'lastAttemptAt':f.instant().isoformat()})
        row=next(r for r in result['fetches'] if r['component']=='CoreDNS' and r['source']=='releases')
        self.assertTrue(row['prolonged'])
        self.assertIsNone(row['lastSuccessAt'])

    def test_identical_unmapped_images_are_grouped_without_losing_locations(self):
        s={'workloads':[{'name':name,'namespace':'kube-system','kind':'Deployment','images':['python@sha256:test']} for name in ('portal','relay')]}
        result=f.assess(s,{}, {})
        self.assertEqual(len(result['items']),1)
        self.assertIn('kube-system/portal',result['items'][0]['target'])
        self.assertIn('kube-system/relay',result['items'][0]['target'])

    def test_unrelated_package_range_does_not_confirm_a_vulnerability(self):
        advisory = {'ghsa_id':'GHSA-test','vulnerabilities':[{'package':{'name':'other-package'},'vulnerable_version_range':'< 9.0.0'}]}
        with patch.object(f, 'inventory', return_value=([('traefik','1.2.3','ai/proxy')], [])):
            result = f.assess({}, {'traefik':catalog(advisories=[advisory])}, {})
        self.assertEqual(result['counts']['urgent'], 0)
        self.assertEqual(result['counts']['unknown'], 1)

    def test_matching_advisory_survives_feed_failure_as_retained_finding(self):
        advisory = {'ghsa_id':'GHSA-test','severity':'high','vulnerabilities':[{'package':{'name':'traefik'},'vulnerable_version_range':'< 1.2.4'}]}
        c = catalog(advisories=[advisory]); c['advisoriesError'] = 'Unavailable'
        with patch.object(f, 'inventory', return_value=([('traefik','1.2.3','ai/proxy')], [])):
            result = f.assess({}, {'traefik':c}, {})
        self.assertEqual(result['counts']['urgent'], 1)

    def test_stale_apt_lists_and_missing_host_reports_are_unknown(self):
        snapshot = {'nodes':[{'name':'node','os':'Ubuntu'}]}
        host = {'observedAt':f.instant().isoformat(), 'aptReadable':True, 'standardSupportEnds':'2030-01-01', 'packageListsUpdatedAt':'2000-01-01T00:00:00+00:00'}
        with patch.object(f, 'inventory', return_value=([], [])):
            self.assertEqual(f.assess(snapshot, {}, {'node':host})['counts']['unknown'], 1)
            self.assertEqual(f.assess(snapshot, {}, {})['counts']['unknown'], 1)

    def test_standalone_dns_has_os_evidence_without_becoming_a_cluster_node(self):
        s = {'standaloneHosts':[{'name':'pi','address':'192.0.2.11','os':'Ubuntu','available':False}]}
        rows, unknown = f.inventory(s)
        self.assertEqual((rows, unknown), ([], []))
        assessment = f.assess(s, {}, {})
        self.assertEqual(len(assessment['items']), 1)
        self.assertEqual(assessment['items'][0]['component'], 'Ubuntu packages')
        self.assertEqual(assessment['items'][0]['state'], 'unknown')
        self.assertIn('reachable=False', f.briefing(s, assessment)['text'])

    def test_briefing_keeps_failure_and_coverage_disclosures(self):
        s = {'generatedAt':f.instant().isoformat(), 'sources':{'nodes':{'ok':False}}}
        b = f.briefing(s, f.assess(s, {}, {}))
        self.assertIn('Failed data sources: nodes', b['text'])
        self.assertIn('No full image/dependency scan', b['text'])
        self.assertGreater(b['estimatedTokens'], 0)


if __name__ == '__main__': unittest.main()
