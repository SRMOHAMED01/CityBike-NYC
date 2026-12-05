# Optional GCP deployment

Use an authorized project, Application Default Credentials with deployment
permissions, and enabled Compute Engine, IAM and IAP services. Configure a copy
of the variable example with the deployment project and location. Validate with
`terraform fmt -check -recursive`, `terraform init -backend=false` and
`terraform validate`. Infrastructure changes require separate authorization.

The VM has no public IP. IAP SSH requires the operator to have IAP tunnel and
OS Login permissions. Cloud NAT provides outbound public API and registry
access. Use SSH local forwarding for the dashboard, which binds to loopback.
Provision Docker Engine and Compose, mount the attached data disk before using
it for persistent Docker data, and follow the repository README. Supply
organizer data access separately from infrastructure credentials.

Instance time, persistent disks, Cloud NAT, network transfer, and optional
backup objects all incur charges. Retain database backups before teardown and
confirm retention requirements for the disk and backup bucket.
