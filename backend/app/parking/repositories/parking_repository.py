"""Data access for the parking module."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends
from sqlalchemy import case, func, select
from sqlalchemy.engine import RowMapping
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.enums.spot_status import SpotStatusSlug
from app.models import ParkingLot, ParkingSpot, ParkingSpotStatus, SpotStatus


class ParkingRepository:
    def __init__(self, session: Annotated[Session, Depends(get_db)]) -> None:
        self._session = session

    def get_parking_lots(self) -> Sequence[ParkingLot]:
        """Return all parking lots in a stable order."""

        statement = select(ParkingLot).order_by(ParkingLot.id)
        return self._session.scalars(statement).all()

    def get_parking_lot(self, parking_lot_id: int) -> ParkingLot | None:
        """Return a parking lot with the relationships needed by the response."""

        statement = (
            select(ParkingLot)
            .options(
                joinedload(ParkingLot.parking_spots)
                .joinedload(ParkingSpot.latest_history)
                .joinedload(ParkingSpotStatus.status)
            )
            .where(ParkingLot.id == parking_lot_id)
        )
        return self._session.execute(statement).unique().scalar_one_or_none()

    def get_parking_availability(self, level: int | None = None, parking_lot_id: int | None = None) -> Sequence[RowMapping]:
        """Count latest statuses by lot and level. Groups without spots are omitted."""
        free = func.count(case((SpotStatus.slug == SpotStatusSlug.FREE.value, 1)))
        taken = func.count(case((SpotStatus.slug == SpotStatusSlug.TAKEN.value, 1)))
        pending = func.count(case((SpotStatus.slug == SpotStatusSlug.PENDING.value, 1)))
        statement = (
            select(
                ParkingLot.id.label("parking_lot_id"),
                ParkingLot.name.label("parking_lot_name"),
                ParkingSpot.level,
                free.label("free"),
                taken.label("taken"),
                pending.label("pending"),
            )
            .select_from(ParkingSpot)
            .join(ParkingSpot.parking_lot)
            .outerjoin(ParkingSpot.latest_history)
            .outerjoin(ParkingSpotStatus.status)
            .group_by(ParkingLot.id, ParkingLot.name, ParkingSpot.level)
            .order_by(ParkingLot.id, ParkingSpot.level.asc().nulls_last())
        )
        if parking_lot_id is not None:
            statement = statement.where(ParkingLot.id == parking_lot_id)
        if level is not None:
            statement = statement.where(ParkingSpot.level == level)
        return self._session.execute(statement).mappings().all()

    def lock_parking_spot(self, parking_spot_id: int) -> ParkingSpot | None:
        """Lock a spot's row (SELECT ... FOR UPDATE) until the transaction ends."""

        statement = select(ParkingSpot).where(ParkingSpot.id == parking_spot_id).with_for_update()
        return self._session.scalars(statement).one_or_none()

    def get_latest_status(self, parking_spot_id: int) -> SpotStatus | None:
        """Read the spot's current status straight from the database."""

        statement = (
            select(SpotStatus)
            .join(ParkingSpotStatus, ParkingSpotStatus.spot_status_id == SpotStatus.id)
            .where(ParkingSpotStatus.parking_spot_id == parking_spot_id)
            .order_by(ParkingSpotStatus.created_at.desc(), ParkingSpotStatus.id.desc())
            .limit(1)
        )
        return self._session.scalars(statement).first()

    def get_spot_status(self, slug: SpotStatusSlug) -> SpotStatus:
        """Return a status lookup row. Raises if the seeded status is missing."""

        return self._session.scalars(select(SpotStatus).where(SpotStatus.slug == slug.value)).one()

    def add_spot_status(self, parking_spot_id: int, spot_status_id: int) -> ParkingSpotStatus:
        """Append a status history row. Old rows are never updated."""

        history = ParkingSpotStatus(parking_spot_id=parking_spot_id, spot_status_id=spot_status_id)
        self._session.add(history)
        self._session.flush()
        return history

    def find_parking_lots_by_name(self, name: str) -> Sequence[ParkingLot]:
        """Match a full lot name case-insensitively without interpreting wildcards."""
        statement = select(ParkingLot).where(func.lower(ParkingLot.name) == name.strip().lower())
        return self._session.scalars(statement).all()
