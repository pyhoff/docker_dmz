# Cloudflare Free tunnel for the dive report

This root defines the approved dedicated tunnel `dmz-docker-01`, the exact ingress route `dive-report.4hoff.com` to `http://dive-report:8080`, a 404 fallback, and one proxied CNAME with automatic TTL. Apply only in the Cloudflare account that owns the Free `4hoff.com` zone. Future rule changes require separate operator approval.

Use an isolated PostgreSQL state database with certificate-verified TLS. Set `CLOUDFLARE_API_TOKEN` from the scoped Cloudflare record in Vault. Use Account **Cloudflare Tunnel → Edit** for the owning account and Zone **DNS → Edit** and **Zone → Read** for `4hoff.com`. Set `TF_VAR_state_encryption_passphrase`, `PGUSER`, and `PGPASSWORD` from the Cloudflare state record in Vault.

After the VM and app are verified, apply the reviewed tunnel and ingress plan with `publish_dive_report = false`. Obtain the connector token separately and supply it to the connector through a private token file. Attach the connector to the app's `dmz-dive-report-origin` network and to a separate egress network. Once the connector is healthy, verify the origin again, then review the plan with `publish_dive_report = true` to add the CNAME. Verify the public HTTPS pages and forecast API after the DNS change.
