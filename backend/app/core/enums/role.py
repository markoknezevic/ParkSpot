"""Role slugs stored in the roles table."""

from enum import Enum


class RoleSlug(str, Enum):
    CUSTOMER = "customer"
    ADMIN = "admin"
