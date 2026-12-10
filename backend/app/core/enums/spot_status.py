"""Spot status slugs stored in the spot_status table."""

from enum import Enum


class SpotStatusSlug(str, Enum):
    FREE = "free"
    PENDING = "pending"
    TAKEN = "taken"
