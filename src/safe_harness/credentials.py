"""Windows Credential Manager storage for the local LLM API key."""
from __future__ import annotations

import ctypes
import os
from typing import Protocol


DEFAULT_CREDENTIAL_TARGET = "SafeCodingAgentHarness/OpenAIAPIKey"
_CRED_TYPE_GENERIC = 1
_CRED_PERSIST_LOCAL_MACHINE = 2
_ERROR_NOT_FOUND = 1168
_DWORD = ctypes.c_uint32
_BOOL = ctypes.c_int


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", _DWORD), ("dwHighDateTime", _DWORD)]


class CredentialStoreError(RuntimeError):
    """A safe credential-store failure that never includes secret material."""


class _CredentialApi(Protocol):
    def read(self, target: str) -> str | None: ...

    def write(self, target: str, secret: str) -> None: ...

    def delete(self, target: str) -> bool: ...


class _CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", _DWORD),
        ("Type", _DWORD),
        ("TargetName", ctypes.c_wchar_p),
        ("Comment", ctypes.c_wchar_p),
        ("LastWritten", _FILETIME),
        ("CredentialBlobSize", _DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", _DWORD),
        ("AttributeCount", _DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", ctypes.c_wchar_p),
        ("UserName", ctypes.c_wchar_p),
    ]


class _WindowsCredentialApi:
    def __init__(self) -> None:
        if os.name != "nt":
            raise CredentialStoreError(
                "Windows Credential Manager is unavailable on this platform"
            )
        advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self._read = advapi32.CredReadW
        self._read.argtypes = [
            ctypes.c_wchar_p,
            _DWORD,
            _DWORD,
            ctypes.POINTER(ctypes.POINTER(_CREDENTIALW)),
        ]
        self._read.restype = _BOOL
        self._write = advapi32.CredWriteW
        self._write.argtypes = [ctypes.POINTER(_CREDENTIALW), _DWORD]
        self._write.restype = _BOOL
        self._delete = advapi32.CredDeleteW
        self._delete.argtypes = [ctypes.c_wchar_p, _DWORD, _DWORD]
        self._delete.restype = _BOOL
        self._free = advapi32.CredFree
        self._free.argtypes = [ctypes.c_void_p]
        self._free.restype = None

    def read(self, target: str) -> str | None:
        credential = ctypes.POINTER(_CREDENTIALW)()
        if not self._read(target, _CRED_TYPE_GENERIC, 0, ctypes.byref(credential)):
            error = ctypes.get_last_error()
            if error == _ERROR_NOT_FOUND:
                return None
            raise CredentialStoreError("Windows Credential Manager read failed")
        try:
            size = credential.contents.CredentialBlobSize
            if size == 0:
                return ""
            raw = ctypes.string_at(credential.contents.CredentialBlob, size)
            return raw.decode("utf-16-le")
        except (UnicodeDecodeError, ValueError) as exc:
            raise CredentialStoreError(
                "Windows Credential Manager returned invalid credential data"
            ) from exc
        finally:
            self._free(credential)

    def write(self, target: str, secret: str) -> None:
        encoded = secret.encode("utf-16-le")
        blob = (ctypes.c_ubyte * len(encoded)).from_buffer_copy(encoded)
        credential = _CREDENTIALW()
        credential.Type = _CRED_TYPE_GENERIC
        credential.TargetName = target
        credential.CredentialBlobSize = len(encoded)
        credential.CredentialBlob = ctypes.cast(
            blob, ctypes.POINTER(ctypes.c_ubyte)
        )
        credential.Persist = _CRED_PERSIST_LOCAL_MACHINE
        credential.UserName = "safe-harness"
        if not self._write(ctypes.byref(credential), 0):
            raise CredentialStoreError("Windows Credential Manager write failed")

    def delete(self, target: str) -> bool:
        if self._delete(target, _CRED_TYPE_GENERIC, 0):
            return True
        error = ctypes.get_last_error()
        if error == _ERROR_NOT_FOUND:
            return False
        raise CredentialStoreError("Windows Credential Manager delete failed")


class WindowsCredentialStore:
    """Store one API key as a Windows generic credential."""

    def __init__(
        self,
        target: str = DEFAULT_CREDENTIAL_TARGET,
        api: _CredentialApi | None = None,
    ) -> None:
        if not target.strip():
            raise CredentialStoreError("credential target must not be empty")
        self.target = target
        self._api = api if api is not None else _WindowsCredentialApi()

    def read_api_key(self) -> str | None:
        value = self._api.read(self.target)
        return value if value else None

    def write_api_key(self, secret: str) -> None:
        if not isinstance(secret, str) or not secret.strip():
            raise CredentialStoreError("API key must not be empty")
        if "\n" in secret or "\r" in secret:
            raise CredentialStoreError("API key must be a single line")
        self._api.write(self.target, secret)

    def clear_api_key(self) -> bool:
        return self._api.delete(self.target)


def read_default_api_key() -> str | None:
    """Read the default key, returning no value on unsupported platforms."""
    if os.name != "nt":
        return None
    return WindowsCredentialStore().read_api_key()
