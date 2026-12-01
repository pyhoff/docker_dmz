terraform {
  required_version = ">= 1.11, < 2.0"

  required_providers {
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "= 5.29.0"
    }
  }

  backend "pg" {}

  encryption {
    key_provider "pbkdf2" "cloudflare" {
      passphrase = var.state_encryption_passphrase
    }

    method "aes_gcm" "cloudflare" {
      keys = key_provider.pbkdf2.cloudflare
    }

    state {
      method   = method.aes_gcm.cloudflare
      enforced = true
    }

    plan {
      method   = method.aes_gcm.cloudflare
      enforced = true
    }
  }
}

variable "state_encryption_passphrase" {
  description = "The dedicated OpenTofu encryption passphrase from the Cloudflare state record in Vault."
  type        = string
  nullable    = false
  sensitive   = true
  ephemeral   = true

  validation {
    condition     = length(var.state_encryption_passphrase) >= 16
    error_message = "The encryption passphrase must contain at least 16 characters."
  }
}
