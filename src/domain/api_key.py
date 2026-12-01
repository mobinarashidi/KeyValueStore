from dataclasses import dataclass
from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    WRITER = "writer"
    READER = "reader"


class InvalidPrincipal(ValueError):
    pass


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: Role
    namespaces: frozenset[str]

    def __post_init__(self) -> None:
        if not self.user_id.strip() or any(not namespace.strip() for namespace in self.namespaces):
            raise InvalidPrincipal("User ID and namespaces must not be blank")
        if self.role is Role.ADMIN and self.namespaces:
            raise InvalidPrincipal("Admin keys have global access")
        if self.role is not Role.ADMIN and not self.namespaces:
            raise InvalidPrincipal("Reader and writer keys require at least one namespace")

    def permits(self, namespace: str, write: bool = False) -> bool:
        return self.role is Role.ADMIN or (
            namespace in self.namespaces and (not write or self.role is Role.WRITER)
        )


@dataclass(frozen=True)
class ApiKey:
    key_id: str
    digest: str
    principal: Principal
