# Docker DMZ discovery and implementation plan

`/home/arch/projects/docker_dmz` is the project root for the DMZ platform. The sibling `base-infra` checkout is a reference for existing Vault and recovery conventions. The Vault mount is named `base-infra`.

Discovery was completed on December 1, 2026. This folder contains the initial preflight checks, Vault ACLs and role templates. The scoped Vault records and the Forgejo registration token are ready for bootstrap. Production provisioning and application delivery are pending.

The [Proxmox OpenTofu root](infra/proxmox/) defines `dmz-docker-01` and documents the template, placement, and state inputs required for a live plan.

DMZ deployments require Debian for VM guests and a Debian base for container images. The operator approved an Alpine container for Dive Conditions revision `6235ec6455d72b1ba28a774541fede9d397044ef`.

Use only features and allowances included in Cloudflare Free for both the `4hoff.com` zone and Cloudflare Zero Trust. Get the operator's approval for the exact proposed Cloudflare rule before committing or applying it.

The [Dive Conditions deployment](apps/dive-conditions/) uses a private container origin. The [Cloudflare OpenTofu root](infra/cloudflare/) defines the tunnel ingress for `dive-conditions.4hoff.com` and stages the public DNS record after the connector is healthy.

## Discovery

| System | Finding |
| --- | --- |
| base-infra reference | The sibling checkout tracks Compose stacks, Vault OIDC and AppRole configuration, Forgejo JWT setup instructions, and encrypted recovery tooling. |
| OCI | The separate `oci-server` checkout is clean. It has a pinned provider, host deployment safeguards and an operator-dispatched workflow. Its OpenTofu root declares no remote backend. |
| Existing state | `seclab/lab-infra` documents an operating TLS PostgreSQL backend with advisory locking and encrypted backups. It also implements checksum-bound Terraform plan delivery to disposable VMs. Reuse those patterns. Reuse the server only after confirming that its owner authorizes new isolated databases and that it is reachable by the intended DMZ operator and runners. |
| Vault | The Arch Agent uses the `arch-workstation` AppRole with `base-infra-read-change` and `default`. The operator token can read, create, update, and patch Vault records in the `base-infra` KV mount. DMZ automation uses its separate exact-path roles. |
| Forgejo | The landing page reports 17.0.1. The discovery endpoint advertises the expected `https://forgejo.local.4hoff.com/api/actions` issuer. Proxmox guest administration reaches Forgejo VM 5200. The private `pyhoff/docker_dmz` repository is published. A full Vault JWT exchange and isolated runner test are still required. |
| UniFi | Traefik terminates TLS at `https://unifi.local.4hoff.com`. The certificate validated from Arch, and the Vault key authenticated to the official Integration API. UniFi Network reports `10.6.109`. The visible site has VLANs 1, 70 and 172, with no VLAN 110 or overlap between `172.16.10.0/24` and the three configured IPv4 networks. There are six firewall zones and 103 policies. The existing `DMZ` zone already has one network reference. Check upstream VLANs, routed/VPN prefixes, gateway version and policy order before approval. |
| Proxmox | The pinned SSH profile for `10.0.40.25` reaches node `pve` on PVE 9.2.26. Template 300 is Debian 13. The four existing Linux bridges report VLAN filtering disabled. The authenticated DMZ token has no effective VM allocation or clone privilege. Reserve the DMZ VM ID and confirm the approved VLAN attachment, template and storage before assigning provisioning permissions. |

## Provider compatibility

These are exact candidate pins. A backend-disabled OpenTofu initialization installed all three, and the provider schemas expose the expected network, firewall, VM, backup, tunnel, DNS and ruleset resources. OpenTofu verified the Proxmox and Cloudflare package signatures. The registry lacked a signing key for BadgerOps, so the Linux amd64 package checksum was also checked against the publisher's GitHub release metadata. Verify the installed API versions and permissions before a live plan. Generate and retain root-specific OpenTofu lockfiles for the workstation and runner platforms. [BadgerOps release](https://github.com/BadgerOps/terraform-provider-unifi/releases/tag/v0.5.5)

| Component | Candidate and decision |
| --- | --- |
| UniFi | `badgerops/unifi = 0.5.5` is the leading candidate for networks, custom zones and policies through the official Integration API. That release documents a 10.6.106 API snapshot, an existing zone-based firewall prerequisite and sensitivity around ordering. Its DHCP reservation and port forwarding resources use legacy endpoints and are excluded. Use the UI procedure for any missing or unsafe zone-policy operation, especially ordering an existing zone pair. [Pinned provider documentation](https://registry.terraform.io/providers/BadgerOps/unifi/0.5.5/docs) · [UniFi official API guidance](https://help.ui.com/hc/en-us/articles/30076656117655-Getting-Started-with-the-Official-UniFi-API) |
| UniFi alternatives | `pjsalty/unifi` 0.6.2 targets the official API on compatible UniFi OS platforms and documents an internal API exception for device radio settings. Review its coverage against the installed version if the leading provider fails. `alienchow/unitf` supports local official endpoints but documents list limitations in proxy mode. Both need proof of network, zone and ordered firewall support before selection. [PjSalty provider and releases](https://github.com/PjSalty/terraform-provider-unifi/releases) · [UniTF provider](https://github.com/alienchow/unitf) |
| Proxmox | `bpg/proxmox = 0.123.1` targets PVE 9.x and documents limited support for PVE 8.x. Use a validated Debian 13 template and API-only VM provisioning. A reviewed pre-staged cloud-init snippet or hardened template avoids giving automation Proxmox node SSH access. Confirm VM ACL scope and `proxmox_backup_job` permissions. A Proxmox operator can create the VM-specific backup job if the relevant job API requires broader privileges. [Proxmox provider](https://registry.terraform.io/providers/bpg/proxmox/0.123.1/docs) · [Backup job schema](https://registry.terraform.io/providers/bpg/proxmox/latest/docs/resources/backup_job) |
| Cloudflare | `cloudflare/cloudflare = 5.29.0` is the current v5 candidate. Provision a remotely managed tunnel, v5 tunnel ingress and proxied CNAMEs to its tunnel ID. Scope the API token to this account for Tunnel Edit and `4hoff.com` for DNS Edit. Verify the existing zone rules before touching WAF or redirect settings. Free supports the Free Managed Ruleset and one rate-limit rule with limited match fields. Keep an existing zone-wide ruleset intact, and use the available rule only when the expression can be scoped to the approved traffic. [Official provider](https://developers.cloudflare.com/api/terraform/) · [Tunnel configuration and permissions](https://developers.cloudflare.com/tunnel/get-started/) · [Free WAF limits](https://developers.cloudflare.com/waf/) · [Rate-limit match fields](https://developers.cloudflare.com/waf/rate-limiting-rules/) |
| Forgejo | Use job-level OIDC on protected, manually dispatched workflows with literal Vault claim restrictions. Confirm each signed claim on the installed instance. Forgejo documents manual dispatch, which can also be triggered through the API. Use a human-controlled apply command tied to a reviewed saved plan if an enforceable required-reviewer gate cannot be demonstrated. [OIDC claims](https://forgejo.org/docs/latest/user/actions/security-openid-connect/) · [Workflow dispatch reference](https://forgejo.org/docs/latest/user/actions/reference/#onworkflow_dispatch) |

## Vault inventory

The supplied KV v2 record is `/v1/base-infra/data/dmz_host`. It was readable and contained these nonblank fields.

| Field names | Planned use |
| --- | --- |
| `unifi_api_key`, `unifi_url`, `unifi_ip` | The existing key and Traefik hostname passed the official API read check. Use `https://unifi.local.4hoff.com` with client certificate verification. Keep the controller IP as operator inventory. |
| `cf_token` | Reuse only after confirming the token is dedicated to this platform and has the required account and zone scope. |
| `pve_api_key`, `pve_api_id` | The pair authenticated over verified HTTPS and was copied into the scoped Proxmox record. |
| `pve_api_runner_key`, `pve_api_runner_is` | The second pair authenticated over verified HTTPS and was copied into `pve_api_key` and `pve_api_id` respectively in the scoped runner record. |
| `docker_ssh_id_private`, `docker_ssh_id_public` | The key pair matched and was copied into the app 1 deployment record. Confirm it is dedicated to that deployment identity before authorizing it on the DMZ host. |
| `backup_encryption_password` | Keep with the recovery custodian. Confirm the backup format and recovery procedure before reusing it. |
| `home_ip` | Existing WAN information. Inbound management is authorized by trusted private source addresses. |

Vault ACLs grant read access to a whole KV v2 record. Deployment roles use individual records underneath `dmz_host`, with exact-path ACLs. The initial records were populated with create-only writes. The parent record still has its original values. [Vault KV v2 ACLs](https://docs.hashicorp.com/vault/docs/secrets/kv/kv-v2/setup)

| Path relative to `/v1/base-infra/data/dmz_host/` | Field names | Status |
| --- | --- | --- |
| `unifi` | `unifi_api_key` | Existing key copied. Official API read access was verified. |
| `proxmox` | `pve_api_key`, `pve_api_id` | Verified pair copied. Scoped provisioning grants are pending. |
| `proxmox/runner-plan` | `pve_api_key`, `pve_api_id` | Verified runner pair copied. Scoped audit grants are pending. |
| `forgejo/runner-registration` | `registration_token` | Generated for `pyhoff/docker_dmz`. Limit access to the operator bootstrapping the runner. |
| `cloudflare` | `cf_token` | Existing token copied. Verify its account and zone scope before use. |
| `state/unifi`, `state/proxmox`, `state/cloudflare` | `pg_username`, `pg_password`, `tofu_encryption_passphrase` | Separate login names, strong random passwords, and distinct passphrases are staged in Vault. The databases and login roles still need to be created on the state backend. |
| `apps/app1/deploy` | `docker_ssh_id_private`, `docker_ssh_id_public` | Existing key pair copied and verified to match. |
| `apps/app2/deploy`, `apps/app3/deploy` | `docker_ssh_id_private` | Add separate keys only when those slots are in use. |
| `apps/app1/runtime`, `apps/app2/runtime`, `apps/app3/runtime` | Application-specific | Add only when a deployed app declares a need. Use the runtime policy only for that app. |
| `connector` | `tunnel_token` | Populate after the reviewed tunnel creation. Fetch the token separately through the trusted control plane. |
| `recovery` | `backup_encryption_password` | Existing password copied. Restrict access to the recovery custodian. |

Put original credentials into Vault through the authorized operator session. The application host receives only its connector and application runtime secrets over pinned SSH. Connector, backup and provider credentials stay outside the app deployment roles. OIDC clients, JWTs, AppRole Secret IDs and unseal material remain in their existing authentication and recovery mechanisms.

The inventory checker reads the current record directly over TLS using the Arch Agent token. It reports names and status only. The normal parent check exits 0 when readable. Scoped checks exit 1 for incomplete fields and 2 for missing access, missing current records or other unverified results.

```zsh
python3 scripts/vault-inventory.py
python3 scripts/vault-inventory.py --scope proxmox --scope state/proxmox
python3 scripts/vault-inventory.py --scope proxmox/runner-plan --scope forgejo/runner-registration
```

## Implementation sequence

1. **Inventory and reserve.** Use the verified Traefik HTTPS route for UniFi. Confirm the gateway version, affected zone IDs, existing routed/VPN prefixes and switch trunk path. Reserve the PVE pool, VM ID, template, storage and backup destination. Confirm the runner source IPv4, approved DNS/NTP endpoints, public hostnames, Cloudflare account and zone IDs and zone entitlements. These are deployment inputs. Obtain the current details from the respective operator consoles.
2. **Set up scoped identities and state.** Keep three OpenTofu roots and three separately authorized PostgreSQL state databases. Require hostname-verified TLS, database-native advisory locks and encrypted, backed-up storage. Set OpenTofu AES-GCM state and saved-plan encryption with a distinct Vault-supplied passphrase per root and enforce encryption. Inject provider and backend credentials into the trusted process environment. Use an operator-controlled directory for decrypted plan inspection. Retain only encrypted plans with restricted permissions and short expiry. [OpenTofu PostgreSQL backend](https://opentofu.org/docs/language/settings/backends/pg/) · [OpenTofu state and plan encryption](https://opentofu.org/docs/language/state/encryption/)
3. **Deliver the DMZ network first.** Validate the proposed network against the review inventory below. Verify the current UniFi backup and prepare rollback access before generating a production plan. Review address and VLAN collisions, affected object IDs, policy positions and the exact plan checksum. After explicit approval, apply only the saved plan. Complete manual policies as required, test segregation, then allow the VM to attach. [Network and firewall runbook](docs/network-and-recovery.md)
4. **Build the Proxmox root and VM.** Configure `dmz-docker-01` using Debian 13, 2 vCPU, 4 GB RAM, 64 GB disk, static address, guest agent and automatic startup. Enable key-only SSH, disable root SSH, validate source limits on the gateway and host, and install signed security updates. Use a dedicated rootless Docker account with cgroup v2 and systemd delegation. Verify CPU and memory limits are enforced. Schedule Proxmox backups and a separate app-data restore test. [Docker rootless resource limits](https://docs.docker.com/engine/security/rootless/tips/#limiting-resources)
5. **Build the Cloudflare root.** Use direct container routing on one internal Compose network per published app. Keep a separate egress network for cloudflared. Each exact hostname maps to a local container alias and port. The unmatched ingress rule returns `http_status:404`. Provision the connector after the VM firewall and pinned host SSH key are verified. Pass the connector token as a restricted file using cloudflared `--token-file`. [Docker internal networks](https://docs.docker.com/compose/how-tos/networking/#internal-networks) · [Cloudflared token-file parameter](https://developers.cloudflare.com/tunnel/reference/run-parameters/#token-file)
6. **Add infrastructure workflows.** Run fmt, backend-disabled init, validate and IaC scanning on a runner without deployment access. Run production plans only on a dedicated trusted workstation or disposable internal runner using reviewed source, verified workload auth and narrowly scoped credentials. Separate Forgejo plan and apply workflows and identities if applying in Forgejo. Require infrastructure work to pass policy checks for resource scope and destructive changes. For every root, approve the plan checksum, commit and expiry, retain state locking, and apply the reviewed artifact. Where Forgejo lacks enforceable approval, keep apply credentials in the workstation AppRole and apply the reviewed plan from Arch. Replan and reapprove on drift, expiry or any change in inputs.
7. **Add application workflows.** Test and check dependencies, build once, tag by commit SHA, generate a Syft SBOM and gate both Trivy and Grype at high/critical severity. Pin tools and base images. Record each accepted exception by vulnerability, package and expiry. Use isolated build and deployment runners, exact protected-branch OIDC claims and a per-app pinned-SSH forced command. Require an image digest and transfer checksum. Transfer the approved image archive from the runner over SSH to the host. Snapshot the app's current digest and runtime config, take a consistent data backup before schema-changing deploys, check Compose and HTTPS health, and restore the prior release on a failed validation. Keep CI and registry traffic on the trusted side.
8. **Verify and test recovery.** Verify network rules, three-app capacity and no inbound forwards. Test both permitted SSH sources, blocked same-zone and cross-zone initiation, public HTTPS, a failed rollout and an isolated VM/data restore. [Verification and recovery runbook](docs/network-and-recovery.md)

The preflight rejects missing VLAN and route inventory, overlaps, invalid SSH sources and more than three public hostnames. It validates the candidate against the supplied inventory. Check the official controller for actual zone assignment, policy ordering and existing resources before requesting approval.

```zsh
cp config/network.example.json config/network.local.json
vim config/network.local.json
python3 scripts/check-network.py config/network.local.json
```

## Vault role installation prerequisites

The ACLs in [vault/policies](vault/policies) are read-only and match exact paths. The AppRole example follows the existing Arch Vault Agent's token and Secret ID lifetime conventions while scoping access to Proxmox and its state. Create separate role instances for the other infrastructure roots from the same pattern, using only their own provisioning and state ACLs. Do not give an infrastructure role recovery, connector or app policies.

The [Forgejo app role template](vault/roles/forgejo-app.example.json) binds to the immutable repository and operator IDs, protected branch, exact subject, workflow path and manual event. Render a role per deployed application after verifying the live signed claims and selecting the matching app policies. Omit the runtime policy for apps that do not use its record. Validate login success and test refusal for a different repository, branch, workflow, audience, actor and pull request. A protected branch alone does not establish runner isolation. Restrict protected deployment runners to repositories that accept only trusted workflow authors and test that arbitrary PR jobs cannot select those runners. [Forgejo Actions security](https://forgejo.org/docs/latest/user/actions/security/) · [Vault JWT role API](https://developer.hashicorp.com/vault/api-docs/auth/jwt)

## Runner credential replacement

- **Proxmox API tokens.** Both tokens authenticated and both had zero effective permissions at the time of review. They are privilege-separated and have different owning users. Grant each token only the reviewed access for its job. For the Terraform apply token, grant clone access to the source template, VM privileges for the reserved DMZ ID or pool, and required access to the selected storage and network attachment. Verify the owning user has matching permissions on each path. For a plan runner, grant only the audit access required to read the DMZ resources. Store the runner credential at `base-infra/data/dmz_host/proxmox/runner-plan`. Application and validation runners require no Proxmox API token. [Proxmox API tokens](https://github.com/proxmox/pve-docs/blob/master/pveum.adoc#limited-api-token-for-monitoring)
- **Forgejo runner registration.** Use the `pyhoff/docker_dmz` repository scope for the new registration. Retrieve `registration_token` from `base-infra/data/dmz_host/forgejo/runner-registration` during runner bootstrap. Verify the runner resolves to the intended repository, label and network before enabling jobs. Use Forgejo OIDC for the job's Vault login. [Forgejo runner registration](https://forgejo.org/docs/latest/admin/actions/registration/)

The Arch Vault Agent can store new DMZ credentials using `base-infra-read-change`. The SSH operator session is available for provisioning credentials. Runtime identities use their own minimal permissions. The AppRole JSON in the `base-infra` reference checkout still names `base-infra-read`, so check the live policy before reapplying that file.
