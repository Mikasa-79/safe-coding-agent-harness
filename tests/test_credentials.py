from __future__ import annotations

from io import StringIO

import pytest

from safe_harness.credential_cli import run
from safe_harness.credentials import CredentialStoreError, WindowsCredentialStore


class FakeWindowsCredentialApi:
    def __init__(self, value: str | None = None) -> None:
        self.value = value
        self.writes: list[tuple[str, str]] = []
        self.deletes: list[str] = []

    def read(self, target: str) -> str | None:
        return self.value

    def write(self, target: str, secret: str) -> None:
        self.writes.append((target, secret))
        self.value = secret

    def delete(self, target: str) -> bool:
        self.deletes.append(target)
        existed = self.value is not None
        self.value = None
        return existed


def test_windows_store_reads_writes_and_clears_one_generic_credential() -> None:
    api = FakeWindowsCredentialApi()
    store = WindowsCredentialStore(target="SafeHarness/Test", api=api)

    assert store.read_api_key() is None
    store.write_api_key("private-test-key")
    assert store.read_api_key() == "private-test-key"
    assert api.writes == [("SafeHarness/Test", "private-test-key")]
    assert store.clear_api_key() is True
    assert store.read_api_key() is None
    assert api.deletes == ["SafeHarness/Test"]


@pytest.mark.parametrize("value", ["", "   ", "line1\nline2", "line1\rline2"])
def test_windows_store_rejects_empty_or_multiline_secrets(value: str) -> None:
    store = WindowsCredentialStore(api=FakeWindowsCredentialApi())

    with pytest.raises(CredentialStoreError):
        store.write_api_key(value)


def test_credential_cli_set_uses_hidden_reader_and_never_echoes_secret() -> None:
    store = WindowsCredentialStore(api=FakeWindowsCredentialApi())
    output = StringIO()
    prompts: list[str] = []

    code = run(
        ["set"],
        store=store,
        secret_reader=lambda prompt: prompts.append(prompt) or "private-test-key",
        output=output,
    )

    assert code == 0
    assert prompts == ["API key (input hidden): "]
    assert store.read_api_key() == "private-test-key"
    assert "private-test-key" not in output.getvalue()
    assert "stored" in output.getvalue().lower()


def test_credential_cli_status_and_clear_never_reveal_secret() -> None:
    store = WindowsCredentialStore(api=FakeWindowsCredentialApi("private-test-key"))
    output = StringIO()

    assert run(["status"], store=store, output=output) == 0
    assert "configured" in output.getvalue().lower()
    assert "private-test-key" not in output.getvalue()

    output = StringIO()
    assert run(["clear"], store=store, output=output) == 0
    assert store.read_api_key() is None
    assert "private-test-key" not in output.getvalue()
