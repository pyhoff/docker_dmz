#!/bin/sh
# Run inside the Ubuntu 24.04 image with virt-customize, before attaching a NIC.
set -eu

. /etc/os-release
test "$ID" = ubuntu
test "$VERSION_CODENAME" = noble
test "$(dpkg --print-architecture)" = amd64

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y upgrade
apt-get -y install --no-install-recommends ca-certificates curl gnupg

install -d -m 0755 /etc/apt/keyrings
curl --fail --silent --show-error --location --proto '=https' \
  https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
docker_signer=$(gpg --batch --show-keys --with-colons /etc/apt/keyrings/docker.asc |
  awk -F: '$1 == "fpr" && !seen++ { print $10 }')
test "$docker_signer" = 9DC858229FC7DD38854AE2D88D81803C0EBFCD88
chmod 0644 /etc/apt/keyrings/docker.asc
cat > /etc/apt/sources.list.d/docker.sources <<'EOF'
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: noble
Components: stable
Architectures: amd64
Signed-By: /etc/apt/keyrings/docker.asc
EOF
apt-get update
apt-get -y install --no-install-recommends \
  qemu-guest-agent nftables uidmap dbus-user-session slirp4netns fuse-overlayfs \
  docker-ce docker-ce-cli containerd.io docker-compose-plugin docker-ce-rootless-extras
systemctl mask docker.service docker.socket containerd.service

install -d -m 0755 /etc/ssh/sshd_config.d /etc/systemd/system/user@.service.d
cat > /etc/ssh/sshd_config.d/00-dmz.conf <<'EOF'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
DisableForwarding yes
PermitTunnel no
EOF
cat > /etc/sysctl.d/99-dmz-ipv6.conf <<'EOF'
net.ipv6.conf.all.disable_ipv6 = 1
net.ipv6.conf.default.disable_ipv6 = 1
EOF
# Start with no external egress. Add reviewed destinations before cutover.
cat > /etc/nftables.conf <<'EOF'
#!/usr/sbin/nft -f
flush ruleset
table inet dmz_host {
    chain input {
        type filter hook input priority filter; policy drop;
        iifname "lo" accept
        ct state established,related accept
        ip saddr 10.0.40.15 tcp dport 22 accept
    }
    chain forward {
        type filter hook forward priority filter; policy drop;
    }
    chain output {
        type filter hook output priority filter; policy drop;
        oifname "lo" accept
        ct state established,related accept
    }
}
EOF
systemctl enable nftables.service

cat > /etc/systemd/system/user@.service.d/delegate.conf <<'EOF'
[Service]
Delegate=cpu cpuset io memory pids
EOF
if ! id dmz-docker >/dev/null 2>&1; then
  useradd --create-home --user-group --shell /usr/sbin/nologin dmz-docker
fi
unit_dir=/home/dmz-docker/.config/systemd/user
install -d -o dmz-docker -g dmz-docker -m 0755 "$unit_dir/default.target.wants"
cat > "$unit_dir/docker.service" <<'EOF'
[Unit]
Description=Rootless Docker Engine

[Service]
ExecStart=/usr/bin/dockerd-rootless.sh
Delegate=yes
KillMode=mixed
Restart=on-failure
RestartSec=2
Type=notify
NotifyAccess=all

[Install]
WantedBy=default.target
EOF
ln -sfn ../docker.service "$unit_dir/default.target.wants/docker.service"
chown -R dmz-docker:dmz-docker /home/dmz-docker/.config
install -d -m 0755 /var/lib/systemd/linger
install -m 0644 /dev/null /var/lib/systemd/linger/dmz-docker

test -x /usr/bin/dockerd-rootless.sh
grep -q '^dmz-docker:' /etc/subuid
grep -q '^dmz-docker:' /etc/subgid
install -d -m 0755 /run/sshd
verification_dir=$(mktemp -d)
trap 'rm -rf -- "$verification_dir"' EXIT
ssh-keygen -q -t ed25519 -N "" -f "$verification_dir/host_key"
/usr/sbin/sshd -t -h "$verification_dir/host_key"
apt-get clean
cloud-init clean --logs --machine-id
