variable "proxmox_endpoint" {
  description = "Certificate-verified Proxmox API base URL without /api2/json."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^https://[A-Za-z0-9.-]+(:[0-9]+)?/?$", var.proxmox_endpoint))
    error_message = "Use an HTTPS Proxmox origin with a hostname or IPv4 address and optional port."
  }
}

variable "state_encryption_passphrase" {
  description = "The dedicated OpenTofu encryption passphrase from the Proxmox state record in Vault."
  type        = string
  nullable    = false
  sensitive   = true
  ephemeral   = true

  validation {
    condition     = length(var.state_encryption_passphrase) >= 16
    error_message = "The encryption passphrase must contain at least 16 characters."
  }
}

variable "vm" {
  description = "Reserved VM ID, approved Ubuntu 24.04 template and approved Proxmox placement."
  type = object({
    id          = number
    template_id = number
    node        = string
    pool        = string
    datastore   = string
  })
  nullable = false

  validation {
    condition = try(
      var.vm.id != var.vm.template_id &&
      alltrue([for id in [var.vm.id, var.vm.template_id] : id >= 100 && id <= 999999999 && floor(id) == id]) &&
      alltrue([for name in [var.vm.node, var.vm.pool, var.vm.datastore] : can(regex("^[A-Za-z0-9][A-Za-z0-9._-]*$", name))]),
      false
    )
    error_message = "Supply distinct integer VM and template IDs, plus the node, pool and datastore."
  }
}

variable "dmz_network" {
  description = "Reviewed PVE bridge, DMZ VLAN, static guest address, gateway and DNS."
  type = object({
    bridge      = string
    vlan        = number
    address     = string
    gateway     = string
    dns_servers = list(string)
  })
  nullable = false

  validation {
    condition = try(
      can(regex("^[A-Za-z0-9][A-Za-z0-9._-]*$", var.dmz_network.bridge)) &&
      var.dmz_network.vlan >= 1 && var.dmz_network.vlan <= 4094 &&
      floor(var.dmz_network.vlan) == var.dmz_network.vlan &&
      tonumber(split("/", var.dmz_network.address)[1]) >= 1 &&
      tonumber(split("/", var.dmz_network.address)[1]) <= 30 &&
      can(cidrnetmask(var.dmz_network.address)) &&
      cidrcontains(var.dmz_network.address, var.dmz_network.gateway) &&
      !contains(
        [cidrhost(var.dmz_network.address, 0), cidrhost(var.dmz_network.address, -1)],
        var.dmz_network.gateway,
      ) &&
      !contains(
        [cidrhost(var.dmz_network.address, 0), cidrhost(var.dmz_network.address, -1), var.dmz_network.gateway],
        split("/", var.dmz_network.address)[0],
      ) &&
      length(var.dmz_network.dns_servers) > 0 &&
      alltrue([for ip in var.dmz_network.dns_servers : can(cidrnetmask("${ip}/32"))]),
      false
    )
    error_message = "Supply a bridge, VLAN 1–4094, distinct usable IPv4 guest and gateway addresses in the same subnet, and at least one approved IPv4 DNS server."
  }
}

variable "connect_dmz_network" {
  description = "Connect the VM after verifying the DMZ VLAN, trunk, and gateway and host firewall policies."
  type        = bool
  default     = false
  nullable    = false
}

variable "admin_ssh_public_keys" {
  description = "Public administrator SSH keys for the guest's dmz-admin account."
  type        = set(string)
  nullable    = false

  validation {
    condition = length(var.admin_ssh_public_keys) > 0 && alltrue([
      for key in var.admin_ssh_public_keys : can(regex("^(ssh-ed25519|ssh-rsa|ecdsa-sha2-nistp(256|384|521)) [A-Za-z0-9+/]+=*( [^\r\n]*)?$", key))
    ])
    error_message = "Supply at least one OpenSSH public key on a single line."
  }
}

variable "backup" {
  description = "Optional VM-only snapshot job on the reviewed backup datastore with an approved schedule and retention."
  type = object({
    datastore = string
    schedule  = string
    retention = map(string)
  })
  default = null

  validation {
    condition = var.backup == null ? true : try(
      can(regex("^[A-Za-z0-9][A-Za-z0-9._-]*$", var.backup.datastore)) &&
      trimspace(var.backup.schedule) != "" &&
      length(var.backup.retention) > 0 &&
      alltrue([
        for period, count in var.backup.retention :
        contains(["keep-last", "keep-hourly", "keep-daily", "keep-weekly", "keep-monthly", "keep-yearly"], period) &&
        can(regex("^[1-9][0-9]*$", count))
      ]),
      false
    )
    error_message = "Supply a backup datastore, a nonempty schedule and at least one positive keep-* retention setting."
  }
}
