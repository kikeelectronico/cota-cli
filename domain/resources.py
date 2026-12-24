from typing import Any
import uuid

from domain.api import handle
from domain.errors import EXIT_NOT_FOUND, EXIT_USAGE, CotaError
from domain.session import State


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True


def resolve_resource(client, endpoint: str, value: str, resource_name: str) -> str:
    """Resolve a resource UUID or its exact human-readable name."""
    if _is_uuid(value):
        return value

    resources = handle(client.get(endpoint))
    matches = [
        resource for resource in resources
        if str(resource.get("name", "")).casefold() == value.casefold()
    ]

    if not matches:
        raise CotaError(
            f"No existe {resource_name} con el nombre {value!r}.",
            EXIT_NOT_FOUND,
        )
    if len(matches) > 1:
        ids = ", ".join(str(resource["id"]) for resource in matches)
        raise CotaError(
            f"El nombre {value!r} no es único para {resource_name}. UUIDs: {ids}",
            EXIT_USAGE,
        )

    return str(matches[0]["id"])


def resolve_channel(client, value: str) -> str:
    return resolve_resource(client, "/channels", value, "el canal")


def resolve_firmware(client, value: str) -> str:
    return resolve_resource(client, "/firmwares", value, "el firmware")


def _complete(endpoint: str, incomplete: str) -> list[str]:
    try:
        resources: list[dict[str, Any]] = handle(State().client.get(endpoint))
    except Exception:
        # Completion must never make the command fail when there is no session,
        # network, or keyring available.
        return []

    prefix = incomplete.casefold()
    return [
        str(resource["name"])
        for resource in resources
        if str(resource.get("name", "")).casefold().startswith(prefix)
    ]


def complete_channels(incomplete: str) -> list[str]:
    return _complete("/channels", incomplete)


def complete_firmwares(incomplete: str) -> list[str]:
    return _complete("/firmwares", incomplete)
