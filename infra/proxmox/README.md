# Proxmox DMZ host

This OpenTofu root manages `dmz-docker-01`. It clones an approved Debian 13 template, allocates 2 vCPUs, 4 GiB RAM and a 64 GiB boot disk, and starts the VM with its NIC disconnected. After verifying the VLAN trunk, gateway rules and host firewall through the [DMZ runbook](../../docs/network-and-recovery.md), select the reviewed uplink bridge and set `connect_dmz_network = true` to attach the tagged NIC.

## Deployment inputs

- Use a certificate-verified Proxmox API endpoint. Reserve the target VM ID and pool, verify the node supports `x86-64-v2-AES`, and select the storage and bridge for the isolated VLAN. Make sure the reviewed template has a single NIC, a cloud-init drive, and a `scsi0` boot disk no larger than 64 GiB.
- Verify the Debian 13 cloud image against Debian's official checksum, then use [the template preparation script](prepare-debian-template.sh) with `virt-customize -a <scratch-image> --run prepare-debian-template.sh`. It installs the guest agent and rootless Docker, configures key-only SSH and denies external egress by default. Tag the verified Proxmox template `debian-13`. Verify these settings and add the reviewed egress allowances through the console before connecting the NIC. Cloud-Init provisions the supplied administrator public keys for `dmz-admin`. Use separate per-app credentials for deployments.
- The provider uses the Proxmox API. The privilege-separated apply token and its owning user need clone permission on the source template and the relevant VM, pool, datastore, and network permissions for the target. Use the separate audit token for a scoped runner plan. See the [project Vault inventory and roles](../../README.md#runner-credential-replacement).
- Configure an isolated PostgreSQL state database with a dedicated login and certificate-verified TLS. If the reviewed backup-job privileges exceed the VM role, leave `backup` unset and have a Proxmox operator schedule the VM-only snapshot job. Verify guest-agent quiescing and an isolated restore. Back up app data separately.

## Validate or plan

For a local configuration check, use `tofu init -backend=false -input=false` and `tofu validate` from this directory. For a live plan, create an ignored `terraform.tfvars` based on `terraform.tfvars.example`, with the reserved IDs, public keys and approved network values.

Inject these values through the trusted operator session or the scoped Vault role. Keep the values out of variable files, command arguments and Git.

| Environment variable | Source |
| --- | --- |
| `PROXMOX_VE_API_TOKEN` | `pve_api_id=pve_api_key`, using the two fields from `base-infra/dmz_host/proxmox` |
| `TF_VAR_state_encryption_passphrase` | `tofu_encryption_passphrase` from `base-infra/dmz_host/state/proxmox` |
| `PGUSER`, `PGPASSWORD` | `pg_username` and `pg_password` from the same state record |
| `PGHOST`, `PGPORT`, `PGDATABASE`, `PGSSLMODE`, `PGSSLROOTCERT` | Approved state server host, port, isolated database, `verify-full`, and the matching CA bundle |

Run `tofu init -input=false` against the configured backend and save a plan with `tofu plan -input=false -out=proxmox.tfplan`. Review it from the trusted operator session with `tofu show proxmox.tfplan`. Apply only the reviewed encrypted plan with state locking and the same encryption passphrase. Bind approval to the plan checksum, exact Git commit and expiry as described in the [project plan](../../README.md#implementation-sequence).
