"""Verify a Wialon identity and read visible units with that identity's token."""

from contextlib import suppress
from dataclasses import dataclass
from typing import Protocol

from lockus.integrations.wialon.client import WialonClient, search_pages


class UserTokenClient(WialonClient, Protocol):
    def login_with_token(self, token: str) -> dict[str, object]: ...

    def login_with_auth_hash(self, auth_hash: str) -> dict[str, object]: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class UserInventory:
    external_id: str
    name: str
    account_external_id: str
    visible_units: frozenset[str]
    account_name: str | None = None


def read_user_inventory(
    client: UserTokenClient, credential: str, *, use_auth_hash: bool = False
) -> UserInventory | None:
    try:
        login = (
            client.login_with_auth_hash(credential)
            if use_auth_hash
            else client.login_with_token(credential)
        )
        try:
            user = login.get("user")
            if not isinstance(user, dict):
                return None
            identifier, name, account = user.get("id"), user.get("nm"), user.get("bact")
            if type(identifier) is not int or not isinstance(name, str) or type(account) is not int:
                return None
            units: set[str] = set()
            for page in search_pages(client, "avl_unit", 1):
                items = page.get("items")
                if not isinstance(items, list):
                    return None
                for item in items:
                    if not isinstance(item, dict) or type(item.get("id")) is not int:
                        return None
                    units.add(str(item["id"]))
            account_name = None
            if use_auth_hash:
                with suppress(Exception):
                    resource = client.request("core/search_item", {"id": account, "flags": 1})
                    item = resource.get("item")
                    if isinstance(item, dict) and isinstance(item.get("nm"), str):
                        account_name = item["nm"].strip() or None
            return UserInventory(
                str(identifier), name, str(account), frozenset(units), account_name
            )
        finally:
            with suppress(Exception):
                client.request("core/logout", {})
    except Exception:  # noqa: BLE001 - Wialon errors may include request data.
        return None
    finally:
        with suppress(Exception):
            client.close()
