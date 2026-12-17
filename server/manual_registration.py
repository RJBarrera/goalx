"""Registro administrativo de partidos en el histórico PostgreSQL."""

import logging
import re
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

logger = logging.getLogger(__name__)

MAX_STAT = 2_147_483_647
MAX_FIXTURE_ID = 9_007_199_254_740_991
Stat = Annotated[StrictInt, Field(ge=0, le=MAX_STAT)]


class ManualMatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    fixture_id: Annotated[StrictInt, Field(gt=0, le=MAX_FIXTURE_ID)]
    date: date
    referee: Annotated[str, Field(max_length=200)] = "Desconocido"
    home_team: Annotated[str, Field(min_length=1, max_length=200)]
    away_team: Annotated[str, Field(min_length=1, max_length=200)]
    home_goals: Stat
    away_goals: Stat
    home_corners: Stat
    away_corners: Stat
    home_cards: Stat
    away_cards: Stat
    home_sont: Stat
    away_sont: Stat
    home_shots_total: Stat
    away_shots_total: Stat

    @field_validator("date", mode="before")
    @classmethod
    def validate_date_format(cls, value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError("La fecha debe tener el formato AAAA-MM-DD.")
        return value

    @model_validator(mode="after")
    def validate_statistics(self):
        if self.home_team.casefold() == self.away_team.casefold():
            raise ValueError("Los equipos deben ser diferentes.")
        if self.home_sont > self.home_shots_total or self.away_sont > self.away_shots_total:
            raise ValueError("Los tiros a puerta no pueden superar los tiros totales.")
        if self.home_corners + self.away_corners > MAX_STAT:
            raise ValueError("El total de córners excede el límite permitido.")
        if self.home_cards + self.away_cards > MAX_STAT:
            raise ValueError("El total de tarjetas excede el límite permitido.")
        return self

    def history_row(self):
        row = self.model_dump()
        row["date"] = self.date.isoformat()
        row["referee"] = self.referee or "Desconocido"
        row["total_corners"] = self.home_corners + self.away_corners
        row["total_cards"] = self.home_cards + self.away_cards
        row["home_shots_off"] = self.home_shots_total - self.home_sont
        row["away_shots_off"] = self.away_shots_total - self.away_sont
        return row


FIELD_GROUPS = (
    ("identification", (("fixture_id", "number"), ("date", "date"), ("referee", "text"))),
    ("teams", (("home_team", "team"), ("away_team", "team"), ("home_goals", "number"), ("away_goals", "number"))),
    ("corners", (("home_corners", "number"), ("away_corners", "number"))),
    ("cards", (("home_cards", "number"), ("away_cards", "number"))),
    ("shots", (("home_sont", "number"), ("away_sont", "number"), ("home_shots_total", "number"), ("away_shots_total", "number"))),
)

FIELDS = [
    {"name": name, "type": field_type, "required": name != "referee", "group": group}
    for group, fields in FIELD_GROUPS
    for name, field_type in fields
]
DERIVED_FIELDS = [
    {"name": name, "type": "number", "group": group}
    for group, name in (
        ("corners", "total_corners"),
        ("cards", "total_cards"),
        ("shots", "home_shots_off"),
        ("shots", "away_shots_off"),
    )
]


def create_manual_matches_router(runtime_provider, require_admin, ensure_models_fresh):
    router = APIRouter(prefix="/api/admin/matches")

    def admin_dependency(request: Request):
        return require_admin(request)

    def require_json(content_type: str = Header(default="")):
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            raise HTTPException(status_code=415, detail="Se requiere application/json.")

    def get_runtime(competition):
        runtime = runtime_provider(competition)
        if runtime.history_service.history_backend != "postgres":
            raise HTTPException(
                status_code=503,
                detail="El registro manual requiere el histórico PostgreSQL.",
            )
        return runtime

    def get_teams(runtime):
        ensure_models_fresh(runtime.competition["id"])
        return list(runtime.state["equipos"])

    @router.get("/form", dependencies=[Depends(admin_dependency)])
    def match_form(competition: str = Query(min_length=1)):
        runtime = get_runtime(competition)
        return {
            "success": True,
            "competition": runtime.competition["id"],
            "teams": get_teams(runtime),
            "fields": FIELDS,
            "derivedFields": DERIVED_FIELDS,
        }

    @router.post(
        "",
        dependencies=[Depends(admin_dependency), Depends(require_json)],
        status_code=201,
    )
    def save_match(
        match: ManualMatch,
        competition: str = Query(min_length=1),
    ):
        runtime = get_runtime(competition)
        teams = {team.casefold(): team for team in get_teams(runtime)}
        home = teams.get(match.home_team.casefold())
        away = teams.get(match.away_team.casefold())
        if not home or not away:
            raise HTTPException(status_code=422, detail="Equipo no disponible en esta competición.")

        row = match.history_row()
        row["home_team"], row["away_team"] = home, away
        repository = runtime.history_service.postgres_repository
        try:
            inserted = repository.insert_finished_match(row)
        except repository.psycopg.Error as error:
            logger.exception("No se pudo insertar el partido en PostgreSQL")
            raise HTTPException(status_code=503, detail="No se pudo guardar el partido.") from error
        if not inserted:
            raise HTTPException(status_code=409, detail="El fixture_id ya existe.")

        marker_saved = True
        try:
            runtime.history_service.mark_dataset_dirty()
        except OSError:
            marker_saved = False
            logger.exception("Partido insertado, pero no se pudo marcar el histórico actualizado")

        return {
            "success": True,
            "fixture_id": row["fixture_id"],
            "refresh_pending": True,
            "refresh_marker_saved": marker_saved,
        }

    return router
