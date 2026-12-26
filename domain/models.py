from pathlib import Path
from typing import Any, Optional, Union

from pydantic import BaseModel, ConfigDict, field_validator

FirmwareVersion = Union[str, int, None]

_FLOAT_MSG = (
    "Usa comillas para definir el código. Por ejemplo: '1.10'"
)


def _reject_float(v: Any) -> Any:
    if isinstance(v, float):
        raise ValueError(_FLOAT_MSG)
    return v


class DeviceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    sn: str
    channel: str
    firmware_version: FirmwareVersion = None
    config: Optional[dict[str, Any]] = None

    _chk = field_validator("firmware_version", mode="before")(_reject_float)


class DeviceUpdateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    channel: str
    firmware_version: FirmwareVersion = None
    config: Optional[dict[str, Any]] = None

    _chk = field_validator("firmware_version", mode="before")(_reject_float)


class DevicePatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    channel: Optional[str] = None
    firmware_version: FirmwareVersion = None
    config: Optional[dict[str, Any]] = None
    public_key: Optional[str] = None

    _chk = field_validator("firmware_version", mode="before")(_reject_float)


class ChannelCreateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    description: str
    device_type: str
    config: dict[str, Any]
    firmware_id: Optional[str] = None
    firmware_release_code: Optional[str] = None


class ChannelUpdateModel(ChannelCreateModel):
    pass


class ChannelPatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    description: Optional[str] = None
    device_type: Optional[str] = None
    firmware_id: Optional[str] = None
    firmware_release_code: Optional[str] = None
    config: Optional[dict[str, Any]] = None


class UserCreateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str
    password: str
    name: str


class UserUpdateModel(UserCreateModel):
    pass


class UserPatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Optional[str] = None
    password: Optional[str] = None
    name: Optional[str] = None


class ServiceAccountCreateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str


class ServiceAccountUpdateModel(ServiceAccountCreateModel):
    pass


class ServiceAccountPatchModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None


class FirmwareCreateModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    device_type: str

    _chk = field_validator("name", "device_type", mode="before")(_reject_float)


class FirmwareReleaseUploadModel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_code: str
    checksum_sha256: Optional[str] = None
    bin: Path

    _chk = field_validator("version_code", mode="before")(_reject_float)
