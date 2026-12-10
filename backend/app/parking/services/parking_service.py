"""Business logic for the parking module."""

from collections.abc import Sequence
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.engine import RowMapping

from app.core.enums.spot_status import SpotStatusSlug
from app.core.unit_of_work import UnitOfWork
from app.models import ParkingLot
from app.parking.repositories import ParkingRepository
from app.parking.schemas import ParkingSpotReservationSchema, SpotStatusSchema


class ParkingService:
    def __init__(
        self,
        repository: Annotated[ParkingRepository, Depends(ParkingRepository)],
        uow: Annotated[UnitOfWork, Depends(UnitOfWork)],
    ) -> None:
        self._repository = repository
        self._uow = uow

    def get_parking_lots(self) -> Sequence[ParkingLot]:
        return self._repository.get_parking_lots()

    def get_parking_lot(self, parking_lot_id: int) -> ParkingLot:
        parking_lot = self._repository.get_parking_lot(parking_lot_id)
        if parking_lot is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Parking lot not found",
            )

        return parking_lot

    def reserve_parking_spot(self, parking_spot_id: int) -> ParkingSpotReservationSchema:
        """Mark a free spot as pending.

        The spot row is locked first, so concurrent reservations of the same spot
        run one after another and only the first one sees it as free.
        """
        try:
            spot = self._repository.lock_parking_spot(parking_spot_id)
            if spot is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Parking spot not found",
                )

            latest_status = self._repository.get_latest_status(spot.id)
            if latest_status is None or latest_status.slug != SpotStatusSlug.FREE.value:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Parking spot is not free",
                )

            pending = self._repository.get_spot_status(SpotStatusSlug.PENDING)
            self._repository.add_spot_status(spot.id, pending.id)
        except Exception:
            self._uow.rollback()
            raise
        self._uow.commit()

        return ParkingSpotReservationSchema(
            parking_spot_id=spot.id,
            parking_lot_id=spot.parking_lot_id,
            number=spot.number,
            level=spot.level,
            status=SpotStatusSchema.model_validate(pending),
        )

    def get_parking_availability(self, level: int | None = None, parking_lot_name: str | None = None) -> Sequence[RowMapping]:
        """Return free, taken and pending counts by lot and level."""
        return self._repository.get_parking_availability(level, self._resolve_lot_id(parking_lot_name))

    def _resolve_lot_id(self, name: str | None) -> int | None:
        if name is None:
            return None
        lots = self._repository.find_parking_lots_by_name(name)
        if not lots:
            raise HTTPException(status_code=404, detail="Parking lot not found")
        if len(lots) > 1:
            raise HTTPException(status_code=409, detail="Parking lot name is ambiguous")
        return lots[0].id
