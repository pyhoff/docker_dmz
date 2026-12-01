data "proxmox_vm" "debian_template" {
  id        = var.vm.template_id
  node_name = var.vm.node

  lifecycle {
    postcondition {
      condition     = self.template && try(contains(self.tags, "debian-13"), false)
      error_message = "The DMZ clone requires a verified Proxmox template tagged debian-13."
    }
  }
}

resource "proxmox_virtual_environment_vm" "dmz" {
  name        = "dmz-docker-01"
  description = "DMZ application host managed by OpenTofu"
  node_name   = var.vm.node
  vm_id       = var.vm.id
  pool_id     = var.vm.pool
  tags        = ["dmz", "opentofu"]
  on_boot     = true
  started     = true

  clone {
    vm_id        = data.proxmox_vm.debian_template.id
    datastore_id = var.vm.datastore
    full         = true
  }

  cpu {
    cores = 2
    type  = "x86-64-v2-AES"
  }

  memory {
    dedicated = 4096
  }

  disk {
    datastore_id = var.vm.datastore
    interface    = "scsi0"
    size         = 64
  }

  agent {
    enabled = true
    wait_for_ip {
      disabled = !var.connect_dmz_network
      ipv4     = var.connect_dmz_network
      ipv6     = false
    }
  }

  network_device {
    bridge       = var.dmz_network.bridge
    disconnected = !var.connect_dmz_network
    model        = "virtio"
    vlan_id      = var.connect_dmz_network ? var.dmz_network.vlan : null
  }

  initialization {
    datastore_id = var.vm.datastore

    dns {
      servers = var.dmz_network.dns_servers
    }

    ip_config {
      ipv4 {
        address = var.dmz_network.address
        gateway = var.dmz_network.gateway
      }
    }

    user_account {
      username = "dmz-admin"
      keys     = sort(tolist(var.admin_ssh_public_keys))
    }
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "proxmox_backup_job" "dmz" {
  count = var.backup == null ? 0 : 1

  id            = "dmz-docker-01"
  comment       = "Snapshot backup of dmz-docker-01"
  node          = var.vm.node
  vmid          = [tostring(proxmox_virtual_environment_vm.dmz.vm_id)]
  storage       = var.backup.datastore
  schedule      = var.backup.schedule
  prune_backups = var.backup.retention
  mode          = "snapshot"
  compress      = "zstd"
  enabled       = true
}

output "vm_id" {
  description = "Reserved Proxmox ID of dmz-docker-01."
  value       = proxmox_virtual_environment_vm.dmz.vm_id
}

output "ipv4_cidr" {
  description = "Configured static DMZ address, including its prefix."
  value       = var.dmz_network.address
}
