"""Transaction control for service operations sharing a database session."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db


class UnitOfWork:
    def __init__(self, session: Annotated[Session, Depends(get_db)]) -> None:
        self._session = session

    def commit(self) -> None:
        try:
            self._session.commit()
        except SQLAlchemyError:
            self.rollback()
            raise

    def rollback(self) -> None:
        self._session.rollback()
