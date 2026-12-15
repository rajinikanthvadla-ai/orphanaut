### What's new in 2.3

Safer deletes:

- Running VMs, attached disks and associated IPs are hidden until you tick **Show in-use resources**, so **Select all** can't reach them
- Tag a resource `orphanaut:keep` or `DoNotDelete` and Orphanaut will never delete it (AWS: EC2, EBS, snapshots, Elastic IPs, RDS, S3, DynamoDB)
- EC2 termination protection and RDS, DynamoDB and load balancer deletion protection are detected during the scan
- RDS databases get a final snapshot before delete, unless you untick it
- Deleting 5 or more items, or anything that holds data, asks you to type `DELETE`
- Every delete is recorded in `~/Orphanaut/audit.log`

Fixes:

- S3 buckets are emptied in batches of 1,000 objects instead of one at a time. Buckets with Object Lock are refused before anything is deleted
- Elastic IPs attached to a NAT gateway or load balancer are no longer shown as unassociated

Security:

- The in-app updater checks every installer against the release's `SHA256SUMS.txt` before running it
- Installers are built from hash-pinned dependencies, checked with pip-audit, and carry a build provenance attestation (`gh attestation verify <file> -R rajinikanthvadla-ai/orphanaut`)

### Downloads

- Windows: `Orphanaut-Setup-Windows.exe` or `Orphanaut-Windows-Portable.zip`
- Mac (Apple Silicon): `Orphanaut-macOS-AppleSilicon.dmg`
- Mac (Intel): `Orphanaut-macOS-Intel.dmg` (best effort; built with an older cryptography library)

If you're on 2.1.2 or later, the app will offer this update on its own.
