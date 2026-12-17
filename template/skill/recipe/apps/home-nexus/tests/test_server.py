import json
import unittest
from unittest.mock import patch, MagicMock
import server
import service_domains


def node(name):
    return {"metadata": {"name": name}, "status": {"conditions": [{"type": "Ready", "status": "True"}]}}


class Observations(unittest.TestCase):
    def test_denial_is_expected_only_for_explicitly_network_restricted_route(self):
        connection = MagicMock()
        connection.getresponse.return_value.status = 403
        with patch.object(server.http.client, 'HTTPConnection', return_value=connection):
            self.assertEqual(server.probe('http://auth.apps.home.arpa/')['state'], 'down')
            observed = server.probe('http://auth.apps.home.arpa/', network_restricted=True)
            self.assertEqual(observed['state'], 'protected')
            self.assertFalse(observed['applicationResponseVerified'])

    def test_api_without_head_support_is_probed_with_get(self):
        connection = MagicMock()
        connection.getresponse.side_effect = [MagicMock(status=405), MagicMock(status=200)]
        with patch.object(server.http.client, 'HTTPConnection', return_value=connection):
            self.assertEqual(server.probe('http://llm.apps.home.arpa/')['state'], 'up')
        self.assertEqual([call.args[0] for call in connection.request.call_args_list], ['HEAD', 'GET'])

    def test_nodes_added_removed_and_failed_reads_are_distinguished(self):
        nodes = [node("first")]
        def read(path):
            return list(nodes) if path == server.RESOURCES["nodes"] else []
        cache, sources = {}, {}
        with patch.object(server, "kube", side_effect=read):
            self.assertEqual(len(server.collect(cache, sources)["nodes"]), 1)
            nodes.append(node("new-worker"))
            self.assertEqual(len(server.collect(cache, sources)["nodes"]), 2)
            nodes.clear()
            self.assertEqual(server.collect(cache, sources)["nodes"], [])
            nodes.append(node("retained"))
            good = server.collect(cache, sources)
        with patch.object(server, "kube", side_effect=OSError("sensitive raw failure")):
            failed = server.collect(cache, sources)
        self.assertEqual(failed["nodes"], good["nodes"])
        self.assertFalse(failed["sources"]["nodes"]["ok"])
        self.assertEqual(failed["sources"]["nodes"]["observedAt"], good["sources"]["nodes"]["observedAt"])
        self.assertNotIn("sensitive raw failure", json.dumps(failed))

    def test_workload_projection_does_not_publish_env_or_annotations(self):
        workload = {"metadata": {"name": "worker", "namespace": "app", "generation": 3,
                                 "annotations": {"private": "do-not-publish"}},
                    "spec": {"replicas": 1, "selector": {"matchLabels": {"app": "worker"}},
                             "template": {"spec": {"containers": [{"image": "app@sha256:example", "env": [{"value": "secret-marker"}]}]}}},
                    "status": {"readyReplicas": 1, "observedGeneration": 2}}
        projected = server.project_workload(workload, "Deployment", [])
        self.assertFalse(projected["healthy"], "A prior generation must not pass a new rollout")
        self.assertNotIn("secret-marker", json.dumps(projected))
        self.assertNotIn("do-not-publish", json.dumps(projected))

    def test_routes_group_aliases_and_select_https_application_url(self):
        def route(host, secure):
            return {"metadata": {"namespace": "ops", "annotations": {"traefik.ingress.kubernetes.io/router.entrypoints": "websecure" if secure else "web"}},
                    "spec": {"rules": [{"host": host, "http": {"paths": [{"path": "/", "backend": {"service": {"name": "headlamp"}}}]}}]}}
        routes = [route("headlamp.local", True), route("headlamp.apps.home.arpa", False), route("headlamp.apps.home.arpa", True), route("example.com", True)]
        with patch.object(server, "probe", return_value={"state": "protected"}):
            projected = server.project_services(routes, [])
        self.assertEqual(len(projected), 1)
        self.assertEqual(projected[0]["primaryUrl"], "https://headlamp.apps.home.arpa/")
        self.assertEqual(len(projected[0]["urls"]), 3)
        self.assertTrue(projected[0]["authenticated"])

    def test_selected_site_discovery_excludes_other_sites_and_suffix_impostors(self):
        def route(host):
            return {'metadata': {'namespace': 'ops', 'annotations': {'traefik.ingress.kubernetes.io/router.entrypoints': 'websecure'}},
                    'spec': {'rules': [{'host': host, 'http': {'paths': [{'path': '/', 'backend': {'service': {'name': 'grafana'}}}]}}]}}
        for origin, expected in [('https://home.apps.lab.test', 'grafana.apps.lab.test'),
                                 ('https://portal.apps.other.home.arpa', 'grafana.apps.other.home.arpa')]:
            domains = service_domains.for_origin(origin)
            routes = [route(expected), route('grafana.apps.home.arpa'), route('grafana.evil'+domains[0]),
                      route(expected+'.attacker.test'), route('grafana.local'), route('*.careless.test')]
            with patch.object(server, 'SERVICE_DOMAINS', domains), patch.object(server, 'probe', return_value={'state': 'up'}) as probe:
                result = server.project_services(routes, [])
            self.assertEqual(result[0]['urls'], ['https://'+expected+'/', 'https://grafana.local/'])
            self.assertEqual(probe.call_args.args[0], 'https://'+expected+'/')

    def test_domain_configuration_rejects_unbounded_or_credential_bearing_inputs(self):
        for selected in ([], ['*'], ['https://apps.lab.test'], ['user@host.test'], ['127.0.0.1'],
                         ['test'], ['apps.lab.test', 'APPS.LAB.TEST'], ['apps.lab.test:443']):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                service_domains.for_origin('https://home.apps.lab.test', selected)


if __name__ == "__main__":
    unittest.main()
