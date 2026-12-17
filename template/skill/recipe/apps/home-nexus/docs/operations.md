# Release and recovery

Application-owned code/web/manifests live here; platform controller entry points
remain in `bootstrap/`. Runtime images are digest-pinned in `deploy/workload.yaml.j2`
and the relay template. There are no third-party runtime Python/Node packages.
Review image support, licences and advisories when changing pins.

Run local [checks](testing.md), then use the selected site's inventory and controller:

```bash
ansible-playbook -i <site-inventory> bootstrap/nexus/nexus-preview.yml
ansible-playbook -i <site-inventory> bootstrap/nexus/nexus-ui.yml
python3 apps/home-nexus/tools/verify.py --url <site-nexus-origin> --ca <site-public-ca-file>
```

`deploy/tasks.yml` builds the allowlisted snapshot, applies only application resources,
waits for readiness and previous-pod draining, then updates the application's Service.
This gives post-rollout catalogue/source checks one active revision. It does not update CA
or credentials. Host observer installation is a separate platform operation.
Readiness requires initial snapshot/catalogue availability, not healthy cluster
findings; liveness is a process check. Unhealthy observations must remain viewable.

For rollback, restore a known-good application revision and apply the same owning
entry point. Preserve the existing worklist/cache PVC, retained evidence, trust and
independent controller access. Schema changes require compatible backups/recovery;
image/source rollback alone may be insufficient. Never recouple Nexus with CA for
a routine rollback. Detailed shared [operations](../../../docs/nexus.md),
[CA isolation](../../../docs/ca-downloads.md) and
[evidence backup](../../../docs/observability.md) remain canonical platform guides.
