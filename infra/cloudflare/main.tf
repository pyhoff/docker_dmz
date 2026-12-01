variable "publish_dive_conditions" {
  description = "Create the approved public DNS record after verifying the origin and tunnel."
  type        = bool
  nullable    = false
  default     = false
}

data "cloudflare_zone" "public" {
  filter = {
    name   = "4hoff.com"
    status = "active"
  }

  lifecycle {
    postcondition {
      condition     = self.name == "4hoff.com" && try(self.plan.price == 0, false)
      error_message = "The deployment requires the active 4hoff.com zone on Cloudflare Free."
    }
  }
}

resource "cloudflare_zero_trust_tunnel_cloudflared" "dmz" {
  account_id = data.cloudflare_zone.public.account.id
  name       = "dmz-docker-01"
  config_src = "cloudflare"

  lifecycle {
    prevent_destroy = true
  }
}

resource "cloudflare_zero_trust_tunnel_cloudflared_config" "dmz" {
  account_id = data.cloudflare_zone.public.account.id
  tunnel_id  = cloudflare_zero_trust_tunnel_cloudflared.dmz.id
  config = {
    ingress = [
      {
        hostname = "dive-conditions.4hoff.com"
        service  = "http://dive-conditions:8080"
      },
      {
        service = "http_status:404"
      },
    ]
  }
}

resource "cloudflare_dns_record" "dive_conditions" {
  count = var.publish_dive_conditions ? 1 : 0

  zone_id = data.cloudflare_zone.public.id
  name    = "dive-conditions.4hoff.com"
  type    = "CNAME"
  content = "${cloudflare_zero_trust_tunnel_cloudflared_config.dmz.tunnel_id}.cfargotunnel.com"
  proxied = true
  ttl     = 1

  lifecycle {
    precondition {
      condition     = cloudflare_zero_trust_tunnel_cloudflared.dmz.status == "healthy"
      error_message = "Verify that the dedicated tunnel is healthy before publishing the DNS record."
    }
  }
}

output "tunnel_id" {
  description = "The dedicated tunnel UUID for connector provisioning."
  value       = cloudflare_zero_trust_tunnel_cloudflared.dmz.id
}
