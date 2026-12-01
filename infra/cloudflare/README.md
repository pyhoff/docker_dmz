# Cloudflare Free tunnel for Dive Conditions

This root defines the dedicated tunnel `dmz-docker-01`, the exact ingress route `dive-conditions.4hoff.com` to `http://dive-conditions:8080`, a 404 fallback, and one proxied CNAME with automatic TTL. Apply only in the Cloudflare account that owns the Free `4hoff.com` zone. Get operator approval for the proposed rules before committing or applying them.

Use an isolated PostgreSQL state database with certificate-verified TLS. Set `CLOUDFLARE_API_TOKEN` from the scoped Cloudflare record in Vault. Use Account **Cloudflare Tunnel → Edit** for the owning account and Zone **DNS → Edit** and **Zone → Read** for `4hoff.com`. Set `TF_VAR_state_encryption_passphrase`, `PGUSER`, and `PGPASSWORD` from the Cloudflare state record in Vault.

After the VM and app are verified, apply the reviewed tunnel and ingress plan with `publish_dive_conditions = false`. Obtain the connector token separately and supply it to the connector through a private token file. Attach the connector to the app's `dmz-dive-conditions-origin` network and to a separate egress network. Once the connector is healthy, verify the origin again, then review the plan with `publish_dive_conditions = true` to add the CNAME. Verify the public HTTPS pages and forecast API after the DNS change.
