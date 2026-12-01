terraform {
  required_version = ">= 1.11, < 2.0"

  required_providers {
    proxmox = {
      source  = "bpg/proxmox"
      version = "= 0.123.1"
    }
  }

  backend "pg" {}

  encryption {
    key_provider "pbkdf2" "proxmox" {
      passphrase = var.state_encryption_passphrase
    }

    method "aes_gcm" "proxmox" {
      keys = key_provider.pbkdf2.proxmox
    }

    state {
      method   = method.aes_gcm.proxmox
      enforced = true
    }

    plan {
      method   = method.aes_gcm.proxmox
      enforced = true
    }
  }
}

provider "proxmox" {
  endpoint = var.proxmox_endpoint
  insecure = false
}
