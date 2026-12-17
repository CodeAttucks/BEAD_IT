from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from bead_api.config import settings
from bead_api.security import Actor, get_current_actor


engine = create_engine(
    settings.database_url, pool_pre_ping=True, pool_size=5, max_overflow=5,
    pool_timeout=3, pool_recycle=1800, hide_parameters=True,
    connect_args={"connect_timeout": 5, "options": "-c statement_timeout=10000 -c lock_timeout=3000 -c idle_in_transaction_session_timeout=15000"},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_tenant_session(
    actor: Annotated[Actor, Depends(get_current_actor)],
) -> Iterator[Session]:
    try:
        with SessionLocal() as session:
            with session.begin():
                session.execute(
                    text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
                    {"tenant_id": str(actor.tenant_id)},
                )
                yield session
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database temporarily unavailable") from None
