#!/usr/bin/env python3
"""Read only DMZ KV v2 records and report names, never field values."""

import argparse
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import stat
import sys


HOST = "vault.local.4hoff.com"
ROOT = "/v1/base-infra/data/dmz_host"
MAX_RESPONSE = 1024 * 1024
SCOPES = {
    "unifi": {"unifi_api_key"},
    "proxmox": {"pve_api_key", "pve_api_id"},
    "proxmox/runner-plan": {"pve_api_key", "pve_api_id"},
    "forgejo/runner-registration": {"registration_token"},
    "cloudflare": {"cf_token"},
    "state/unifi": {"pg_username", "pg_password", "tofu_encryption_passphrase"},
    "state/proxmox": {"pg_username", "pg_password", "tofu_encryption_passphrase"},
    "state/cloudflare": {"pg_username", "pg_password", "tofu_encryption_passphrase"},
    "connector": {"tunnel_token"},
    "recovery": {"backup_encryption_password"},
    "apps/app1/deploy": {"docker_ssh_id_private"},
    "apps/app2/deploy": {"docker_ssh_id_private"},
    "apps/app3/deploy": {"docker_ssh_id_private"},
}
PVE_TOKEN_ID = re.compile(r"[^\s@=!:]+@[^\s@=!:]+![^\s@=!:]+", re.ASCII)
PVE_TOKEN_SECRET = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")


def read_token(path):
    if path is None:
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        if not runtime or not Path(runtime).is_absolute():
            raise ValueError("XDG_RUNTIME_DIR is unavailable. Supply --token-file.")
        path = Path(runtime) / "vault-agent/token"
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as token_file:
        info = os.fstat(token_file.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("Vault token file must be private, regular and owned by the current user.")
        token = token_file.read(8193).strip().decode("ascii")
    if not token or len(token) > 8192 or any(not 33 <= ord(char) <= 126 for char in token):
        raise ValueError("Vault token file has an invalid format.")
    return token


def read_record(context, token, path):
    connection = http.client.HTTPSConnection(HOST, context=context, timeout=8)
    try:
        connection.request("GET", path, headers={"X-Vault-Token": token})
        response = connection.getresponse()
        if response.status == 403:
            return "denied", None
        if response.status == 404:
            return "no current record (HTTP 404)", None
        if response.status != 200:
            return f"unverified (HTTP {response.status})", None
        body = response.read(MAX_RESPONSE + 1)
        if len(body) > MAX_RESPONSE:
            return "unverified (response too large)", None
        response_data = json.loads(body)
        if isinstance(response_data, dict):
            envelope = response_data.get("data")
            if isinstance(envelope, dict) and isinstance(envelope.get("data"), dict):
                return "readable", envelope["data"]
        return "unverified (unexpected KV v2 response)", None
    except (OSError, http.client.HTTPException, ValueError):
        return "unverified (DNS, HTTPS, or response error)", None
    finally:
        connection.close()


def proxmox_field_error(record):
    if "pve_api_key" in record or "pve_api_id" in record or "pve_api" not in record:
        token_id = record.get("pve_api_id")
        secret = record.get("pve_api_key")
        if not all(isinstance(value, str) and value.strip() for value in (token_id, secret)):
            return "Supply both pve_api_key and pve_api_id as nonblank string fields."
        token_id = token_id.strip()
        secret = secret.strip()
    else:
        value = record["pve_api"]
        if not isinstance(value, str) or not value.strip():
            return "Supply both pve_api_key and pve_api_id as nonblank string fields."
        token_id, separator, secret = value.strip().partition("=")
        if not separator:
            secret = value.strip()
            token_id = record.get("pve_api_token_id")
            if not isinstance(token_id, str) or not token_id.strip():
                return "Supply pve_api_token_id with the legacy pve_api secret."
            token_id = token_id.strip()
    if not PVE_TOKEN_ID.fullmatch(token_id) or not all(33 <= ord(char) <= 126 for char in token_id):
        return "The Proxmox token ID must use the user@realm!token-id format."
    if token_id.casefold().startswith("root@"):
        return "Use a privilege-separated Proxmox token owned by a non-root account."
    if not PVE_TOKEN_SECRET.fullmatch(secret):
        return "The Proxmox token secret must be a UUID."
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--token-file", type=Path, help="private token sink, defaults to the Arch Vault Agent sink")
    parser.add_argument("--ca-file", type=Path, help="CA certificate bundle if the workstation trust store needs one")
    parser.add_argument("--scope", action="append", choices=SCOPES, help="check a scoped record instead of the supplied parent record, repeatable")
    args = parser.parse_args()
    try:
        token = read_token(args.token_file)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        if args.ca_file:
            context.load_verify_locations(cafile=args.ca_file)
        else:
            context.load_default_certs()
    except (OSError, UnicodeError):
        print("Could not load a Vault identity or TLS trust bundle.", file=sys.stderr)
        return 2
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2

    if not args.scope:
        status, record = read_record(context, token, ROOT)
        print(f"{ROOT}: {status}")
        if record is None:
            return 2
        print("Field names: " + json.dumps(sorted(record), ensure_ascii=True))
        return 0

    result = 0
    for scope in dict.fromkeys(args.scope):
        path = f"{ROOT}/{scope}"
        status, record = read_record(context, token, path)
        print(f"{path}: {status}")
        if record is None:
            result = 2
            continue
        incomplete = set()
        for field in SCOPES[scope]:
            value = record.get(field)
            if not isinstance(value, str) or not value.strip():
                incomplete.add(field)
        error = None
        if scope in ("proxmox", "proxmox/runner-plan"):
            error = proxmox_field_error(record)
        elif incomplete:
            error = "Missing, blank, or non-string fields: " + ", ".join(sorted(incomplete))
        if error:
            print(error)
            if result == 0:
                result = 1
        else:
            print("Expected fields are present and nonblank.")
    return result


if __name__ == "__main__":
    sys.exit(main())
