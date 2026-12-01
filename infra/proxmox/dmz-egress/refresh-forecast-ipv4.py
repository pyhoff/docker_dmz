#!/usr/bin/env python3
"""Refresh the firewall set for the DNS names required by Dive Conditions."""

from ipaddress import IPv4Address
import socket
import subprocess


FORECAST_HOSTS = (
    "api.open-meteo.com",
    "api.tidesandcurrents.noaa.gov",
    "forecast.weather.gov",
    "marine-api.open-meteo.com",
    "www.ndbc.noaa.gov",
)


def get_public_addresses(host):
    records = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    return {address for _, _, _, _, (address, _) in records if IPv4Address(address).is_global}


def main():
    addresses = set()
    for host in FORECAST_HOSTS:
        try:
            addresses.update(get_public_addresses(host))
        except socket.gaierror:
            continue

    if not addresses:
        raise SystemExit("No forecast addresses resolved. Existing firewall entries will expire.")

    elements = ", ".join(sorted(addresses, key=IPv4Address))
    changes = (
        "flush set inet dmz_host forecast_ipv4\n"
        f"add element inet dmz_host forecast_ipv4 {{ {elements} }}\n"
    )
    subprocess.run(["/usr/sbin/nft", "-f", "-"], input=changes, text=True, check=True)


if __name__ == "__main__":
    main()
