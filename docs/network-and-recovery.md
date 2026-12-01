# DMZ network and recovery runbook

## Topology

~~~text
Internet clients → Cloudflare HTTPS → Cloudflare Tunnel ← outbound cloudflared
                                                              ├─ app1 internal network
                                                              ├─ app2 internal network
                                                              └─ app3 internal network

Arch 10.0.40.15/32 ─────┐
                        ├─ SSH → UniFi gateway → DMZ VLAN → dmz-docker-01
Deployment runner /32 ──┘
~~~

UniFi routes the `Public-DMZ` network on VLAN 110 with gateway `172.16.10.1/24`. VM 6100 uses `172.16.10.10/24` on the VLAN-aware Proxmox bridge `vmbr2`, whose uplink is `ens4f1`. The dedicated `Docker-DMZ-110` firewall zone contains only `Public-DMZ`. Its default-deny policies permit workstation SSH, gateway DNS, Cloudflare Tunnel egress and the five Dive Conditions forecast services. Keep IPv6 disabled and keep the uplink's native VLAN unchanged.

The [guest firewall and static NIC configuration](../infra/proxmox/dmz-egress/) enforce the reviewed traffic allowances on VM 6100. The forecast address set expires automatically and is refreshed through the gateway DNS resolver.

The runner has a static, verified source address. Its SSH key is bound to a per-app forced command with forwarding, PTY and interactive shell disabled. The host owns reviewed Compose definitions and accepts an image plus bounded release metadata. Grant the deployment front end only the operations needed to update its slot. Use pinned host keys from the Proxmox console. A rootless Docker socket still gives control over the applications on that daemon. Give only the trusted local deployment service socket access.

Each web app has its own Compose project and internal network. The connector joins the three approved origin networks and its own egress network. Each project uses a unique service alias and port. Application containers run as non-root with all capabilities dropped, no new privileges, a read-only root filesystem where supported, explicit writable volumes or tmpfs, health and resource limits, and bounded logs. App egress requires an explicit scoped network and firewall allowance.

## Firewall rules

Use the order below within each applicable zone pair. Review the live controller's effective order, including built-in and existing rules. Apply both outside-in and inside-out restrictions. Keep disabled or ambiguous policy changes out of the production plan. [UniFi zone firewall guide](https://help.ui.com/hc/en-us/articles/115003173168-Zone-Based-Firewalls-in-UniFi)

| Source | Destination | Match | Action |
| --- | --- | --- | --- |
| Any affected pair | Return direction | Established and related states | Allow replies to approved flows. Drop invalid connections where configurable. |
| INFRA_LAN | DMZ Docker host only | Source 10.0.40.15/32, destination TCP 22 | Allow with stateful replies. |
| Runner's zone | DMZ Docker host only | Verified runner /32, destination TCP 22 | Allow with stateful replies. |
| DMZ Docker host | Approved recursive DNS endpoint | Destination TCP and UDP 53 | Allow. If using gateway DNS, scope only to that port and interface, and restrict internal-zone resolution as appropriate. |
| DMZ Docker host | Approved time service | Destination UDP 123 | Allow. |
| DMZ Docker host | Published Cloudflare Tunnel edge destinations | Destination TCP and UDP 7844 | Allow. Keep the official destination list current. |
| DMZ Docker host | Approved Debian security repositories and explicitly required app endpoints | Reviewed destination/protocol allowlist | Allow only the documented traffic. Stage Docker and approved images from the trusted side when egress permissions are unavailable. |
| DMZ | Internal, VPN, gateway services, management and other protected destinations | New connections outside listed exceptions | Deny, including Vault, Forgejo, authentik, Proxmox and UniFi management. Include private and management addresses reachable through other zone pairs. |
| LAN, VPN, IoT, other private zones and External | DMZ | New connections outside the two SSH exceptions | Deny. |
| DMZ | All other destinations and same-zone peers | New connections outside listed exceptions | Deny. Keep the dedicated VLAN single-purpose and enforce same-L2 isolation at the switch or host where routing rules cannot see it. |

Maintain the matching host firewall for SSH, outbound allowlists and default-deny inbound. Verify how rootless Docker egress appears in host filters before enabling apps. Keep WAN port forwarding, UPnP/NAT-PMP mappings, public origin IP records and tunnel private-network routes absent for the DMZ. Use proxied tunnel CNAMEs, and verify HTTP-to-HTTPS behavior on the approved hostnames only. [Cloudflare egress destinations and ports](https://developers.cloudflare.com/tunnel/configuration/#firewall)

## UniFi fallback and change approval

1. From the trusted workstation, use the certificate-verified Traefik route at `https://unifi.local.4hoff.com`. The official API base is `/proxy/network/integration/v1`. The live check confirmed Network `10.6.109` and directly configured VLANs and IPv4 networks. Review gateway version, VPN and static routes, the trunk path, and firewall order using the official API or the controller UI. Make sure VLAN 110 is available along the complete path to the selected PVE uplink. [UniFi official API guidance](https://help.ui.com/hc/en-us/articles/30076656117655-Getting-Started-with-the-Official-UniFi-API)
2. Before making changes, create a fresh UniFi configuration backup in the console or Network application. Store it in encrypted operator storage and verify it is downloadable and decodable through the supported restore workflow. Record its version and date, keep local console access, and record the exact zone and each relevant policy order. [UniFi backup and restore](https://help.ui.com/hc/en-us/articles/360008976393-Backups-and-Migration-in-UniFi)
3. Present the route and policy changes and obtain explicit approval. If using OpenTofu, bind approval to the encrypted saved plan's checksum, exact Git commit and expiry. Keep the DMZ VM disconnected. Leave a global zone-based firewall migration for a separate approved maintenance change if the feature is currently disabled.
4. In UniFi Network **Settings → Networks**, create only the proposed routed DMZ VLAN with the approved gateway. Leave DHCP unavailable unless intentionally required. From **Settings → Zones** or **Policy Table**, use a dedicated, uniquely named zone for the new VLAN because the existing `DMZ` zone already has a network reference. Scope the rules to the new zone and explicit source and destination objects. Configure stateful return traffic. Restrict the runner's IP to the actual source the gateway sees. Add the DMZ tag to the selected path using the applicable port settings after reviewing the resulting changes.
5. Read back rule order and test the gateway positions before enabling the WAN connector. Keep console-managed fields outside the OpenTofu resource's ownership until safe import and a drift-free plan are demonstrated. If automation cannot express the correct match or order, record the controlling zone, object identity and rule position for manual review. [BadgerOps zone behavior](https://registry.terraform.io/providers/BadgerOps/unifi/0.5.5/docs/guides/zone-based-firewall)

## Deployment acceptance

- Verify Vault authentication for the trusted Arch and Forgejo workflows. Check the selected role can read each exact path it needs and receives a denial for the parent, other stacks' records and privileged Vault paths.
- Test SSH from Arch and the runner using their pinned keys. Confirm the same port is denied from an unrelated LAN source. Verify host password authentication, root SSH and port forwarding are disabled. Test that app keys cannot open an interactive session, forward ports or select another slot.
- From a trusted console in the DMZ, try normal connection checks to the authorized test endpoints. Confirm DNS, NTP and required Cloudflare Tunnel routes work. Confirm initiation to known internal management addresses and unused WAN destinations fails. Review the effective firewall and flow counters. Validate same-L2 behavior and IPv6 state.
- Confirm the connector is healthy and no host ports are published. From an external network, verify TLS, each approved application and an explicit negative check for unmatched ingress. Confirm internal DNS names and IPs are absent from public routes and DNS changes.
- Force a failed app health check in staging. Verify rollback restores the recorded image, runtime configuration and public health. Repeat a concurrent deployment attempt and verify that the host lock serializes changes.

## Backup and recovery

1. **UniFi.** If a policy or VLAN change fails, disconnect the DMZ VM first from the Proxmox console, disable its public connector and restore the exact affected policy entries or remove the new DMZ-only objects. Verify trusted networks before reconnecting the VM. Use a full controller backup only if targeted rollback cannot recover the configuration and the operator approves the broader restore.
2. **State.** Back up each PostgreSQL database and the corresponding Vault encryption key version. Restrict backups and protect encryption keys separately from the database. Test a restore to an isolated database, verify advisory locking and confirm OpenTofu reads its encrypted state with the expected key. Validate lineage, serial and the plan before pointing any operation to a recovered backend. Preserve original state and never apply against a fresh empty database as a recovery shortcut.
3. **VM.** Schedule snapshot backups to the approved PVE datastore with reviewed retention and verify QEMU guest agent quiescing. Separately take application-consistent backups of databases and volumes. Keep a recovery copy outside the VM and test restores. Restore a candidate VM using a distinct ID on an isolated network, then validate sshd, firewall, Docker and data before attaching to production.
4. **Connector.** Fetch or rotate the token on the trusted side, update only the connector runtime file and verify the replacement connects before retiring the old credential. If a token may be exposed through a restored VM image or backup, rotate it before attaching the restored VM.
5. **Application.** Hold the deployment lock, select the last known healthy image by digest, restore matching Compose and runtime configuration, and verify local and public health. Recover application data from its consistent snapshot if an incompatible migration ran. Keep the prior image and data until the rollback window expires.
