"""Bounded synthetic spatial assets and tenant-scoped map queries."""
import json
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from bead_api.grants import Reader, Writer, DB, check_project
from bead_api.completion import human
from bead_api.models import AuditEvent

router = APIRouter(prefix="/api/v1/projects")

class Asset(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    label: str = Field(min_length=1, max_length=200)
    kind: Literal["bsl","cai","tower","fiber"]
    coordinates: list[tuple[float,float]] = Field(min_length=1,max_length=500)
    synthetic: Literal[True] = True

    @model_validator(mode="after")
    def validate_geometry(self):
        if any(not (-180 <= x <= 180 and -90 <= y <= 90) for x,y in self.coordinates):
            raise ValueError("Coordinates outside WGS84")
        if self.kind == "fiber":
            if len(set(self.coordinates)) < 2:
                raise ValueError("Fiber requires two distinct points")
        elif len(self.coordinates) != 1:
            raise ValueError("Point asset requires one coordinate")
        return self

@router.post("/{project_id}/spatial-assets",status_code=201)
def create_asset(project_id: UUID, asset: Asset, actor: Writer, session: DB):
    human(actor)
    check_project(project_id,actor,session)
    identifier=uuid4()
    geometry={"type":"LineString" if asset.kind=="fiber" else "Point",
              "coordinates":asset.coordinates if asset.kind=="fiber" else asset.coordinates[0]}
    session.execute(text("""INSERT INTO spatial_assets(id,tenant_id,project_id,label,kind,geom)
        VALUES (:id,:tenant,:project,:label,:kind,ST_SetSRID(ST_GeomFromGeoJSON(:geometry),4326))"""),
        {"id":identifier,"tenant":actor.tenant_id,"project":project_id,"label":asset.label,
         "kind":asset.kind,"geometry":json.dumps(geometry)})
    session.add(AuditEvent(tenant_id=actor.tenant_id,actor_subject=actor.subject,
        action="spatial.created",resource_type="spatial_asset",resource_id=identifier,details={"kind":asset.kind}))
    return {"id":identifier}

@router.get("/{project_id}/spatial-assets")
def list_assets(project_id: UUID, actor: Reader, session: DB,
    west: float=Query(-180,ge=-180,le=180), south: float=Query(-90,ge=-90,le=90),
    east: float=Query(180,ge=-180,le=180), north: float=Query(90,ge=-90,le=90),
    limit: int=Query(500,ge=1,le=500)):
    check_project(project_id,actor,session)
    if west>=east or south>=north:
        raise HTTPException(422,"Invalid bounding box")
    rows=session.execute(text("""SELECT id,label,kind,ST_AsGeoJSON(geom) AS geometry
        FROM spatial_assets WHERE tenant_id=:tenant AND project_id=:project
        AND ST_Intersects(geom,ST_MakeEnvelope(:west,:south,:east,:north,4326))
        ORDER BY id LIMIT :limit"""),{"tenant":actor.tenant_id,"project":project_id,
        "west":west,"south":south,"east":east,"north":north,"limit":limit}).mappings()
    return {"type":"FeatureCollection","features":[{"type":"Feature","id":str(row["id"]),
        "properties":{"label":row["label"],"kind":row["kind"]},
        "geometry":json.loads(row["geometry"])} for row in rows]}
