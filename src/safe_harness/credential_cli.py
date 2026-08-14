"""Hidden-input management command for the local API key."""
from __future__ import annotations

import argparse
import getpass
import sys
from collections.abc import Callable, Sequence
from typing import TextIO

from .credentials import CredentialStoreError, WindowsCredentialStore


def run(
    argv: Sequence[str] | None = None,
    *,
    store: WindowsCredentialStore | None = None,
    secret_reader: Callable[[str], str] = getpass.getpass,
    output: TextIO | None = None,
) -> int:
    parser = argparse.ArgumentParser(
        description="Manage the Safe Harness API key in Windows Credential Manager."
    )
    parser.add_argument("command", choices=("set", "status", "clear"))
    args = parser.parse_args(argv)
    stream = output if output is not None else sys.stdout
    try:
        credential_store = store if store is not None else WindowsCredentialStore()
        if args.command == "set":
            credential_store.write_api_key(secret_reader("API key (input hidden): "))
            print("API key stored in Windows Credential Manager.", file=stream)
        elif args.command == "status":
            status = (
                "configured"
                if credential_store.read_api_key() is not None
                else "not configured"
            )
            print(f"Secure API key status: {status}.", file=stream)
        else:
            removed = credential_store.clear_api_key()
            result = "cleared" if removed else "already absent"
            print(f"Secure API key: {result}.", file=stream)
    except CredentialStoreError as exc:
        print(f"Credential operation failed: {exc}", file=stream)
        return 2
    return 0


def main() -> int:
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
