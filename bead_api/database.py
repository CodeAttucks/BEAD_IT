from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from bead_api.config import settings
from bead_api.security import Actor, get_current_actor


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_tenant_session(
    actor: Annotated[Actor, Depends(get_current_actor)],
) -> Iterator[Session]:
    with SessionLocal() as session:
        with session.begin():
            session.execute(
                text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
                {"tenant_id": str(actor.tenant_id)},
            )
            yield session
