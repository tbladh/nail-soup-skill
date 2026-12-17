# Storage and recovery

Select the backup device by verified filesystem identity. Preserve data and inspect
mount state before configuration. Register application data explicitly; volumes and
backups on one device share a physical failure domain.

- `backup.yml`: configure encrypted snapshots for the selected backup filesystem.
- `backup-k3s.sh`: capture the datastore and matching server token together.
- `verify-k3s-backup.py`: validate a recovery snapshot in an isolated environment.
- `usb-volume.yml`: configure an explicitly selected node-local workload volume.
- `wikipedia-volume.yml`: allocate isolated replaceable dataset storage when selected.

Review quotas, capacity and ownership before applying. Persistent-volume deletion
requires exact-target approval and recoverable backups; service rollback must not
silently delete data. Verify actual restoration before depending on backups.
