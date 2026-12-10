"""HTTP routes for individual parking spots."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.auth import require_registered_user
from app.parking.schemas import ParkingSpotReservationSchema
from app.parking.services import ParkingService

router = APIRouter(tags=["parking"])


@router.post(
    "/parking-spots/{parking_spot_id}/reserve",
    response_model=ParkingSpotReservationSchema,
    dependencies=[Depends(require_registered_user)],
    responses={
        status.HTTP_404_NOT_FOUND: {"description": "Parking spot not found"},
        status.HTTP_409_CONFLICT: {"description": "Parking spot is not free"},
    },
)
def reserve_parking_spot(
    parking_spot_id: int,
    service: Annotated[ParkingService, Depends(ParkingService)],
) -> ParkingSpotReservationSchema:
    """Reserve a free parking spot by setting its status to pending."""

    return service.reserve_parking_spot(parking_spot_id)
