#!/usr/bin/env python3
"""Check proposed DMZ settings against a reviewed VLAN and route inventory."""

import argparse
from ipaddress import IPv4Address, IPv4Network
import json
from pathlib import Path
import re
import sys


PRIVATE_RANGES = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
KNOWN_LANS = tuple(map(IPv4Network, ("10.0.40.0/24", "10.0.60.0/24", "172.16.3.0/24")))
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def valid_vlan(value):
    return type(value) is int and 1 <= value <= 4094


def ipv4(value, field, parser):
    if isinstance(value, str):
        try:
            return parser(value)
        except ValueError:
            pass
    raise ValueError(f"{field} must contain a valid IPv4 {'CIDR' if parser is IPv4Network else 'address'}.")


def public_hostname(name):
    return (
        isinstance(name, str)
        and len(name) <= 253
        and (name == "4hoff.com" or name.endswith(".4hoff.com"))
        and name != "local.4hoff.com"
        and not name.endswith(".local.4hoff.com")
        and all(LABEL.fullmatch(label) for label in name.split("."))
    )


def check(config):
    if not isinstance(config, dict):
        raise ValueError("The configuration must be a JSON object.")
    name = config.get("network_name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Set the new network_name.")
    vlan = config.get("vlan_id")
    if not valid_vlan(vlan):
        raise ValueError("vlan_id must be an integer between 1 and 4094.")
    existing_vlans = config.get("existing_vlan_ids")
    if not isinstance(existing_vlans, list) or not all(map(valid_vlan, existing_vlans)):
        raise ValueError("Provide the reviewed existing VLAN IDs, including VLANs on the trunk path.")
    if vlan in existing_vlans:
        raise ValueError("The proposed VLAN ID is already in the inventory.")

    cidrs = config.get("existing_routed_cidrs")
    if not isinstance(cidrs, list) or not cidrs:
        raise ValueError("Provide the reviewed existing IPv4 routes and connected networks.")
    routes = [ipv4(value, "existing_routed_cidrs", IPv4Network) for value in cidrs]
    if not any(route.prefixlen for route in routes):
        raise ValueError("Provide the reviewed existing IPv4 routes beyond the default route.")
    proposed = ipv4(config.get("subnet"), "subnet", IPv4Network)
    if not any(proposed.subnet_of(private) for private in PRIVATE_RANGES):
        raise ValueError("The DMZ subnet must be contained in an RFC 1918 range.")
    for route in (*KNOWN_LANS, *routes):
        if route.prefixlen and proposed.overlaps(route):
            raise ValueError(f"The DMZ subnet overlaps {route}.")

    gateway = ipv4(config.get("gateway_ipv4"), "gateway_ipv4", IPv4Address)
    docker = ipv4(config.get("docker_ipv4"), "docker_ipv4", IPv4Address)
    for address in (gateway, docker):
        if not proposed.network_address < address < proposed.broadcast_address:
            raise ValueError("Gateway and Docker IPv4 addresses must be usable inside the DMZ subnet.")
    if gateway == docker:
        raise ValueError("The gateway and Docker VM require different addresses.")

    arch = ipv4(config.get("arch_ipv4"), "arch_ipv4", IPv4Address)
    runner = ipv4(config.get("runner_ipv4"), "runner_ipv4", IPv4Address)
    if arch == runner or any(address in proposed for address in (arch, runner)):
        raise ValueError("Arch and the dedicated runner require distinct addresses outside the DMZ.")
    if any(not any(address in network for network in PRIVATE_RANGES) for address in (arch, runner)):
        raise ValueError("SSH management sources must be private IPv4 addresses.")

    hostnames = config.get("public_hostnames")
    if not isinstance(hostnames, list) or len(hostnames) > 3 or not all(map(public_hostname, hostnames)):
        raise ValueError("Configure up to three exact public hostnames under 4hoff.com.")
    if len(hostnames) != len(set(hostnames)):
        raise ValueError("Public hostnames must be distinct.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args()
    try:
        check(json.loads(args.config.read_text()))
    except (OSError, UnicodeError, json.JSONDecodeError):
        print("Could not read the JSON network configuration.", file=sys.stderr)
        return 2
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    print("DMZ inputs passed the supplied VLAN, route, SSH source, and hostname checks.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
