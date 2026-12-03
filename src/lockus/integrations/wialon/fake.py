"""Synthetic, offline Wialon client."""

import json
from importlib.resources import files
from typing import cast

from lockus.integrations.wialon.client import ALLOWED_SERVICES, ReadOnlyViolation


class FakeWialonClient:
    def __init__(self) -> None:
        self._data = json.loads(
            files("lockus.integrations.wialon")
            .joinpath("fake_data.json")
            .read_text(encoding="utf-8")
        )

    def login(self) -> dict[str, object]:
        return cast(dict[str, object], self._data["login"])

    def login_with_token(self, token: str) -> dict[str, object]:
        if token != "synthetic-user-token":
            raise ValueError("Invalid Wialon login response")
        return self.login()

    def login_with_auth_hash(self, auth_hash: str) -> dict[str, object]:
        if auth_hash != "synthetic-user-hash":
            raise ValueError("Invalid Wialon login response")
        return self.login()

    def close(self) -> None:
        pass

    def request(self, svc: str, params: dict[str, object]) -> dict[str, object]:
        if svc not in ALLOWED_SERVICES:
            raise ReadOnlyViolation("Wialon service is not allowed")
        if svc == "core/use_auth_hash":
            return self.login_with_auth_hash(str(params.get("authHash", "")))
        if svc == "token/login":
            return self.login()
        if svc != "core/search_items":
            return {"_synthetic": True}
        spec = cast(dict[str, object], params.get("spec", {}))
        item_type = spec.get("itemsType")
        items = self._data.get(str(item_type), [])
        if item_type in ("avl_resource", "avl_unit") and not (
            int(cast(int, params.get("flags", 0))) & 0x4
        ):
            items = [
                {key: value for key, value in item.items() if key not in {"bact", "bpact", "crt"}}
                for item in items
            ]
        start = int(cast(int, params.get("from", 0)))
        end = int(cast(int, params.get("to", start + 99)))
        return {"_synthetic": True, "items": items[start : end + 1], "totalItemsCount": len(items)}
