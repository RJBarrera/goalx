import json
import os
import shutil
import threading

from datetime import (
    datetime,
    timezone,
)

from pathlib import Path

import pandas as pd

from competition_config import (
    COMPETITION_EQUIVALENCES,
    DEFAULT_COMPETITION_ID,
    get_competition,
)

# RUTAS
SERVER_DIR = Path(__file__).resolve().parent
DEFAULT_COMPETITION = get_competition()
SEED_HISTORY_PATH = SERVER_DIR / DEFAULT_COMPETITION["seed_history_filename"]


# COLUMNAS DEL DATASET
HISTORY_COLUMNS = [
    "fixture_id",
    "date",
    "referee",
    "home_team",
    "away_team",
    "home_goals",
    "away_goals",
    "home_corners",
    "away_corners",
    "total_corners",
    "home_cards",
    "away_cards",
    "total_cards",
    "home_sont",
    "away_sont",
    "home_shots_off",
    "away_shots_off",
    "home_shots_total",
    "away_shots_total",
]

SHOT_COLUMNS = [
    "home_sont",
    "away_sont",
    "home_shots_off",
    "away_shots_off",
    "home_shots_total",
    "away_shots_total",
]

# ESTADOS FINALES
FINAL_STATUSES = {
    "FT",
    "AET",
    "PEN",
}

# ESTADO DEFAULT
DEFAULT_STATE = {
    "last_update": None,
    "last_fixture_id": None,
    "last_match": None,
    "last_result": None,
    "records_added_total": 0,
    "dataset_dirty": False,
    "model_last_refresh": None,
    "last_sync": None,
    "last_sync_status": None,
    "last_sync_message": None,
    "pending_fixtures": {},
}


# HELPERS
def _utc_now():

    return datetime.now(timezone.utc).isoformat()


def _fixture_key(
    value,
):

    if value is None:
        return ""

    try:

        if pd.isna(value):

            return ""

    except Exception:

        pass

    text = str(value).strip()

    # Pandas puede convertir 123456 -> 123456.0
    if text.endswith(".0") and text[:-2].isdigit():

        text = text[:-2]

    return text


def _to_int(
    value,
):

    if value is None:
        return None

    try:

        return int(float(value))

    except (
        TypeError,
        ValueError,
    ):

        return None


# SERVICIO
class MatchHistoryService:

    def __init__(
        self,
        competition=None,
    ):

        self.competition = (
            competition
            if isinstance(competition, dict)
            else get_competition(competition)
        )
        self.competition_id = self.competition["id"]

        # Cambiamos el consumo de CSV a PostgreSQL
        # Selector reversible: csv (anterior) o postgres (Railway).
        self.history_backend = (
            os.getenv("GOALX_HISTORY_BACKEND", "postgres").strip().lower()
        )
        if self.history_backend not in {"csv", "postgres"}:
            raise ValueError("GOALX_HISTORY_BACKEND debe ser csv o postgres")
        self.postgres_repository = None
        if self.history_backend == "postgres":
            from postgres_history_repository import PostgresHistoryRepository

            self.postgres_repository = PostgresHistoryRepository(self.competition_id)

        self.seed_history_path = SERVER_DIR / self.competition["seed_history_filename"]
        self.seed_highlights_path = (
            SERVER_DIR / self.competition["seed_highlights_filename"]
        )

        configured_history = None

        if self.competition_id == DEFAULT_COMPETITION_ID:
            configured_history = os.getenv("MATCHLAB_HISTORY_PATH")

        data_root = os.getenv("GOALX_DATA_ROOT", "").strip()

        if configured_history:
            self.history_path = Path(configured_history)
        elif data_root:
            self.history_path = (
                Path(data_root)
                / self.competition_id
                / self.competition["history_filename"]
            )
        elif self.competition_id == DEFAULT_COMPETITION_ID:
            self.history_path = self.seed_history_path
        else:
            self.history_path = (
                SERVER_DIR
                / "data"
                / self.competition_id
                / self.competition["history_filename"]
            )

        configured_state = None

        if self.competition_id == DEFAULT_COMPETITION_ID:
            configured_state = os.getenv("MATCHLAB_DATASET_STATE_PATH")

        if configured_state:
            self.state_path = Path(configured_state)
        else:
            self.state_path = self.history_path.parent / "dataset_state.json"

        self.highlights_path = (
            self.history_path.parent / self.competition["highlights_filename"]
        )

        self._lock = threading.RLock()
        self._initialize_storage()

    def normalize_team_name(
        self,
        value,
    ):
        cleaned = str(value or "").strip()
        mapping = COMPETITION_EQUIVALENCES.get(self.competition_id, {})
        return mapping.get(cleaned, cleaned)

    # INICIALIZAR STORAGE
    # Cambiamos el consumo de CSV a PostgreSQL
    def _initialize_storage(self):
        with self._lock:
            # JSON de estados, destacados y otros recursos siguen siendo independientes.
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            self.highlights_path.parent.mkdir(parents=True, exist_ok=True)

            if self.history_backend == "postgres":
                # Ni crea ni lee archivos CSV. Verifica la tabla al iniciar.
                self.postgres_repository.validate()
            else:
                self.history_path.parent.mkdir(parents=True, exist_ok=True)
                if not self.history_path.exists() and self.seed_history_path.exists():
                    if self.history_path.resolve() != self.seed_history_path.resolve():
                        shutil.copy2(self.seed_history_path, self.history_path)
                if not self.history_path.exists():
                    pd.DataFrame(columns=HISTORY_COLUMNS).to_csv(
                        self.history_path, index=False
                    )
                self._validate_schema()

            if not self.state_path.exists():
                self._write_state(DEFAULT_STATE.copy())

            if (
                not self.highlights_path.exists()
                and self.seed_highlights_path.exists()
                and self.highlights_path.resolve()
                != self.seed_highlights_path.resolve()
            ):
                shutil.copy2(self.seed_highlights_path, self.highlights_path)

            if not self.highlights_path.exists():
                self._write_highlights_state({"version": 1, "fixtures": {}})

    # VALIDAR CSV
    def _validate_schema(
        self,
    ):

        columns = pd.read_csv(
            self.history_path,
            nrows=0,
        ).columns.tolist()

        missing = [column for column in HISTORY_COLUMNS if column not in columns]
        missing_shots = [column for column in missing if column in SHOT_COLUMNS]
        missing_required = [column for column in missing if column not in SHOT_COLUMNS]

        if missing_required:

            raise RuntimeError(
                "El histórico no tiene la estructura "
                "esperada. Columnas faltantes: " + ", ".join(missing_required)
            )

        if missing_shots:
            df = pd.read_csv(self.history_path)

            for column in missing_shots:
                df[column] = pd.NA

            temp_path = self.history_path.with_suffix(".csv.tmp")
            df.to_csv(temp_path, index=False)
            os.replace(temp_path, self.history_path)

    # STATE
    def _read_state(
        self,
    ):

        try:

            with open(
                self.state_path,
                "r",
                encoding="utf-8",
            ) as file:

                data = json.load(file)

            return {
                **DEFAULT_STATE,
                **data,
            }

        except Exception:
            return DEFAULT_STATE.copy()

    def _write_state(
        self,
        state,
    ):

        temp_path = self.state_path.with_suffix(".json.tmp")

        with open(
            temp_path,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                state,
                file,
                ensure_ascii=False,
                indent=2,
            )

        os.replace(
            temp_path,
            self.state_path,
        )

    # Leer estado de destacados
    def _read_highlights_state(
        self,
    ):

        try:

            with open(
                self.highlights_path,
                "r",
                encoding="utf-8",
            ) as file:

                data = json.load(file)

            fixtures = data.get("fixtures") or {}

            if not isinstance(fixtures, dict):
                fixtures = {}

            return {
                "version": 1,
                "fixtures": fixtures,
            }

        except Exception:
            return {
                "version": 1,
                "fixtures": {},
            }

    # Guardar estado de destacados
    def _write_highlights_state(
        self,
        state,
    ):

        temp_path = self.highlights_path.with_suffix(".json.tmp")

        with open(
            temp_path,
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                state,
                file,
                ensure_ascii=False,
                indent=2,
            )

        os.replace(
            temp_path,
            self.highlights_path,
        )

    # Obtener periodo actual de la competición
    def _current_competition(
        self,
    ):

        now = datetime.now(timezone.utc)
        year = now.year
        mode = self.competition.get("season_mode", "calendar")

        if mode == "split_calendar":
            if now.month >= 7:
                season_type = "apertura"
                name = f"Apertura {year}"
                start = pd.Timestamp(f"{year}-07-01", tz="UTC")
                end = pd.Timestamp(f"{year + 1}-01-01", tz="UTC")
            else:
                season_type = "clausura"
                name = f"Clausura {year}"
                start = pd.Timestamp(f"{year}-01-01", tz="UTC")
                end = pd.Timestamp(f"{year}-07-01", tz="UTC")

            season = year

        elif mode == "european":
            season_type = "european"
            start_year = year if now.month >= 7 else year - 1
            end_year = start_year + 1
            name = f"{start_year}/{str(end_year)[-2:]}"
            start = pd.Timestamp(f"{start_year}-07-01", tz="UTC")
            end = pd.Timestamp(f"{end_year}-07-01", tz="UTC")
            season = start_year

        else:
            season_type = "calendar"
            name = str(year)
            start = pd.Timestamp(f"{year}-01-01", tz="UTC")
            end = pd.Timestamp(f"{year + 1}-01-01", tz="UTC")
            season = year

        return {
            "name": name,
            "type": season_type,
            "year": season,
            "start": start,
            "end": end,
        }

    # Guardar goles y asistencias del partido
    def _register_highlight_fixture(
        self,
        detail,
    ):

        fixture_id = detail.get("fixture_id") or detail.get("id")
        date = detail.get("date")

        if not fixture_id or not date:
            return

        home = detail.get("home") or {}
        away = detail.get("away") or {}

        home_name = str(home.get("name") or "").strip()
        away_name = str(away.get("name") or "").strip()
        players = {}

        def get_player(player_name, team_name):

            player_name = str(player_name or "").strip()
            team_name = str(team_name or "").strip()

            if not player_name:
                return None

            key = f"{team_name}|{player_name}".casefold()

            if key not in players:
                players[key] = {
                    "name": player_name,
                    "team": team_name,
                    "goals": 0,
                    "assists": 0,
                }

            return players[key]

        for event in detail.get("events") or []:

            if str(event.get("type") or "").strip() != "Goal":
                continue

            event_detail = str(event.get("detail") or "").casefold()

            if "missed penalty" in event_detail:
                continue

            team_name = str(event.get("team") or "").strip()
            player_name = event.get("player")
            assist_name = event.get("assist")

            if player_name and "own goal" not in event_detail:
                player = get_player(player_name, team_name)

                if player:
                    player["goals"] += 1

            if assist_name and "own goal" not in event_detail:
                assistant = get_player(assist_name, team_name)

                if assistant:
                    assistant["assists"] += 1

        state = self._read_highlights_state()
        fixtures = state.setdefault("fixtures", {})
        existing_fixture = fixtures.get(str(fixture_id)) or {}

        if existing_fixture.get("players") and not players:
            return

        fixtures[str(fixture_id)] = {
            "fixture_id": int(fixture_id),
            "date": date,
            "home": home_name,
            "away": away_name,
            "players": players,
        }

        self._write_highlights_state(state)

    # Cambiamos el consumo de CSV a PostgreSQL
    # Lectura única para CSV y PostgreSQL (misma interfaz pandas).
    def load_history(self):
        if self.history_backend == "postgres":
            return self.postgres_repository.load_history()
        return pd.read_csv(self.history_path)

    def _read_history(self):
        return self.load_history()

    def get_history_revision(self):
        if self.history_backend == "postgres":
            return self.postgres_repository.revision()
        return None

    # ES FINAL
    def is_finished(
        self,
        detail,
    ):

        status = detail.get(
            "status",
            {},
        ).get("short")

        return status in FINAL_STATUSES

    # PARTIDO EXISTE
    def has_fixture(
        self,
        fixture_id,
    ):

        fixture_id = _fixture_key(fixture_id)

        if not fixture_id:
            return False

        if self.history_backend == "postgres":
            return self.postgres_repository.has_fixture(fixture_id)

        with self._lock:
            df = self._read_history()

            existing = {
                _fixture_key(value) for value in df["fixture_id"].dropna().tolist()
            }

            return fixture_id in existing

    # EXTRAER ESTADISTICA
    def _stat(
        self,
        detail,
        side,
        name,
    ):

        values = (
            detail.get(
                "statistics",
                {},
            )
            .get(
                side,
                {},
            )
            .get(
                "values",
                {},
            )
        )

        if name not in values:

            return None

        return _to_int(values.get(name))

    # TARJETAS
    def _cards(
        self,
        detail,
        side,
    ):
        """
        IMPORTANTE:

        Esta función concentra la regla de tarjetas
        del histórico.

        Se contabiliza:

        Yellow Cards + (Red Cards * 2)

        Si tu extractor histórico original aplicaba
        otra regla, esta es la ÚNICA función que
        necesitarías ajustar.
        """

        yellow = self._stat(
            detail,
            side,
            "Yellow Cards",
        )

        # Yellow Cards sí debe existir.
        if yellow is None:

            return None

        red = self._stat(
            detail,
            side,
            "Red Cards",
        )

        # API-Football puede omitir Red Cards cuando es 0.
        if red is None:

            red = 0

        # Cambio: cada roja cuenta doble, igual que en la carga histórica.
        return yellow + (red * 2)

    # CONSTRUIR FILA
    def _build_row(
        self,
        detail,
    ):

        fixture_id = detail.get("fixture_id") or detail.get("id")
        date = detail.get("date")
        referee = str(detail.get("referee") or "Desconocido").strip()

        home = detail.get("home") or {}
        away = detail.get("away") or {}

        local = str(home.get("name") or "Desconocido").strip()

        visitante = str(away.get("name") or "Desconocido").strip()

        home_name = self.normalize_team_name(local)
        away_name = self.normalize_team_name(visitante)

        home_goals = _to_int(
            detail.get(
                "home",
                {},
            ).get("goals")
        )

        away_goals = _to_int(
            detail.get(
                "away",
                {},
            ).get("goals")
        )

        home_corners = self._stat(
            detail,
            "home",
            "Corner Kicks",
        )

        away_corners = self._stat(
            detail,
            "away",
            "Corner Kicks",
        )

        home_sont = self._stat(detail, "home", "Shots on Goal")
        away_sont = self._stat(detail, "away", "Shots on Goal")
        home_shots_total = self._stat(detail, "home", "Total Shots")
        away_shots_total = self._stat(detail, "away", "Total Shots")

        home_cards = self._cards(
            detail,
            "home",
        )

        away_cards = self._cards(
            detail,
            "away",
        )

        # VALIDACIONES
        missing = []

        if not fixture_id:
            missing.append("fixture_id")

        if not date:
            missing.append("date")

        if not home_name:
            missing.append("home_team")

        if not away_name:
            missing.append("away_team")

        if home_goals is None:
            missing.append("home_goals")

        if away_goals is None:
            missing.append("away_goals")

        if home_corners is None:
            missing.append("home_corners")

        if away_corners is None:
            missing.append("away_corners")

        if home_sont is None:
            missing.append("home_sont")

        if away_sont is None:
            missing.append("away_sont")

        if home_shots_total is None:
            missing.append("home_shots_total")

        if away_shots_total is None:
            missing.append("away_shots_total")

        if home_cards is None:
            missing.append("home_cards")

        if away_cards is None:
            missing.append("away_cards")

        if missing:

            return (
                None,
                missing,
            )

        # TOTALS
        total_corners = home_corners + away_corners
        total_cards = home_cards + away_cards
        home_shots_off = home_shots_total - home_sont
        away_shots_off = away_shots_total - away_sont
        row = {
            "fixture_id": int(fixture_id),
            "date": date,
            "referee": referee,
            "home_team": home_name,
            "away_team": away_name,
            "home_goals": home_goals,
            "away_goals": away_goals,
            "home_corners": home_corners,
            "away_corners": away_corners,
            "total_corners": total_corners,
            "home_cards": home_cards,
            "away_cards": away_cards,
            "total_cards": total_cards,
            "home_sont": home_sont,
            "away_sont": away_sont,
            "home_shots_off": home_shots_off,
            "away_shots_off": away_shots_off,
            "home_shots_total": home_shots_total,
            "away_shots_total": away_shots_total,
        }

        return (
            row,
            [],
        )

    # PARTIDOS PENDIENTE
    def _register_pending(
        self,
        fixture_id,
        detail,
        missing,
    ):

        state = self._read_state()
        key = _fixture_key(fixture_id)
        pending = state.get("pending_fixtures") or {}
        pending[key] = {
            "fixture_id": fixture_id,
            "home": detail.get(
                "home",
                {},
            ).get("name"),
            "away": detail.get(
                "away",
                {},
            ).get("name"),
            "missing": missing,
            "updated_at": _utc_now(),
        }

        state["pending_fixtures"] = pending
        state["last_sync_status"] = "pending"
        state["last_sync_message"] = (
            "Partido finalizado pero faltan " "datos para incorporarlo."
        )

        self._write_state(state)

    # GUARDAR PARTIDO
    def save_finished_match(
        self,
        detail,
    ):

        if not self.is_finished(detail):

            return {
                "action": "ignored",
                "reason": "not_finished",
            }

        fixture_id = detail.get("fixture_id") or detail.get("id")

        if not fixture_id:

            return {
                "action": "pending",
                "reason": "fixture_id_missing",
            }

        with self._lock:

            # Guardamos jugadores del partido
            self._register_highlight_fixture(detail)

            # NO DUPLICAR
            if self.has_fixture(fixture_id):
                return {
                    "action": "duplicate",
                    "fixture_id": fixture_id,
                }

            # CONSTRUIR
            (
                row,
                missing,
            ) = self._build_row(detail)

            if missing:

                self._register_pending(
                    fixture_id,
                    detail,
                    missing,
                )

                return {
                    "action": "pending",
                    "fixture_id": fixture_id,
                    "missing": missing,
                }
            # Cambiamos el consumo de CSV a PostgreSQL
            if self.history_backend == "postgres":
                # INSERT con ON CONFLICT: evita duplicados incluso entre procesos.
                inserted = self.postgres_repository.insert_finished_match(row)
                if not inserted:
                    return {"action": "duplicate", "fixture_id": fixture_id}
                records = self.postgres_repository.revision()[0]
            else:
                # Compatibilidad con el histórico CSV durante la migración.
                df = self._read_history()
                existing_columns = list(df.columns)
                new_row = {
                    column: row.get(column, pd.NA) for column in existing_columns
                }
                df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
                temp_path = self.history_path.with_suffix(".csv.tmp")
                df.to_csv(temp_path, index=False)
                os.replace(temp_path, self.history_path)
                records = len(df)

            # ESTADO
            state = self._read_state()
            state["last_update"] = _utc_now()
            state["last_fixture_id"] = int(fixture_id)
            state["last_match"] = f"{row['home_team']} " f"vs " f"{row['away_team']}"
            state["last_result"] = f"{row['home_goals']}" "-" f"{row['away_goals']}"
            state["records_added_total"] = (
                int(state.get("records_added_total") or 0) + 1
            )

            # MODELOS AHORA ESTÁN DESACTUALIZADOS
            state["dataset_dirty"] = True
            state["last_sync_status"] = "saved"
            state["last_sync_message"] = "Partido incorporado al histórico."

            # QUITAR PENDIENTE
            pending = state.get("pending_fixtures") or {}
            pending.pop(
                _fixture_key(fixture_id),
                None,
            )

            state["pending_fixtures"] = pending
            self._write_state(state)

            return {
                "action": "saved",
                "fixture_id": int(fixture_id),
                "row": row,
                "records": records,
            }

    # Obtener destacados de la competencia actual
    def get_season_highlights(
        self,
    ):

        competition = self._current_competition()
        start = competition["start"]
        end = competition["end"]

        with self._lock:
            df = self._read_history()
            highlights_state = self._read_highlights_state()

        season_df = df.copy()

        if not season_df.empty:
            season_df["_date"] = season_df["date"].apply(
                lambda value: pd.to_datetime(
                    value,
                    errors="coerce",
                    utc=True,
                )
            )

            season_df = season_df[
                (season_df["_date"] >= start) & (season_df["_date"] < end)
            ].copy()

        best_matches = []

        if not season_df.empty:
            season_df["_home_goals"] = pd.to_numeric(
                season_df["home_goals"],
                errors="coerce",
            )
            season_df["_away_goals"] = pd.to_numeric(
                season_df["away_goals"],
                errors="coerce",
            )

            season_df = season_df.dropna(
                subset=[
                    "_home_goals",
                    "_away_goals",
                ]
            )

            season_df["_total_goals"] = (
                season_df["_home_goals"] + season_df["_away_goals"]
            )
            season_df["_goal_difference"] = (
                season_df["_home_goals"] - season_df["_away_goals"]
            ).abs()

            season_df = season_df.sort_values(
                by=[
                    "_total_goals",
                    "_goal_difference",
                    "_date",
                ],
                ascending=[
                    False,
                    True,
                    False,
                ],
            ).head(4)

            for _, row in season_df.iterrows():
                fixture_key = _fixture_key(row.get("fixture_id"))

                best_matches.append(
                    {
                        "fixture_id": (
                            int(fixture_key) if fixture_key.isdigit() else fixture_key
                        ),
                        "date": (
                            row["_date"].isoformat()
                            if not pd.isna(row["_date"])
                            else None
                        ),
                        "home": {
                            "name": self.normalize_team_name(row.get("home_team")),
                            "goals": int(row["_home_goals"]),
                        },
                        "away": {
                            "name": self.normalize_team_name(row.get("away_team")),
                            "goals": int(row["_away_goals"]),
                        },
                        "total_goals": int(row["_total_goals"]),
                        "total_corners": _to_int(row.get("total_corners")),
                        "total_cards": _to_int(row.get("total_cards")),
                    }
                )

        aggregated = {}

        for fixture in (highlights_state.get("fixtures") or {}).values():
            fixture_date = pd.to_datetime(
                fixture.get("date"),
                errors="coerce",
                utc=True,
            )

            if pd.isna(fixture_date):
                continue

            if not start <= fixture_date < end:
                continue

            for player in (fixture.get("players") or {}).values():
                name = str(player.get("name") or "").strip()
                team = str(player.get("team") or "").strip()

                if not name:
                    continue

                key = f"{team}|{name}".casefold()

                if key not in aggregated:
                    aggregated[key] = {
                        "name": name,
                        "team": team,
                        "goals": 0,
                        "assists": 0,
                    }

                aggregated[key]["goals"] += int(player.get("goals") or 0)
                aggregated[key]["assists"] += int(player.get("assists") or 0)

        players = list(aggregated.values())
        players.sort(
            key=lambda item: (
                -item["goals"],
                -item["assists"],
                item["name"].casefold(),
            )
        )

        best_players = [
            {
                "name": player["name"],
                "team": {
                    "name": player["team"],
                },
                "goals": player["goals"],
                "assists": player["assists"],
                "contributions": (player["goals"] + player["assists"]),
            }
            for player in players[:4]
        ]

        slides = []
        total = max(
            len(best_players),
            len(best_matches),
        )

        for index in range(total):

            if index < len(best_players):
                slides.append(
                    {
                        "type": "player",
                        "badge": ("topScorer" if index == 0 else "featuredPlayer"),
                        "player": best_players[index],
                    }
                )

            if index < len(best_matches):
                slides.append(
                    {
                        "type": "match",
                        "badge": "featuredMatch",  # Enviamos clave y no texto
                        "match": best_matches[index],
                    }
                )

        return {
            "competition": self.competition["name"],
            "competition_id": self.competition_id,
            "season_name": competition["name"],
            "season_type": competition.get("type"),
            "season": competition["year"],
            "matches_count": len(best_matches),
            "players_count": len(best_players),
            "slides": slides,
            "count": len(slides),
        }

    # DATASET DIRTY
    # Cambiamos el consumo de CSV a PostgreSQL
    def is_dirty(self):
        with self._lock:
            state = self._read_state()
            if state.get("dataset_dirty"):
                return True
            if self.history_backend == "postgres":
                # Detectar inserciones directas en PostgreSQL, además de este servicio.
                return self.postgres_repository.revision() != state.get(
                    "postgres_revision"
                )
            return False

    def mark_dataset_dirty(self):
        with self._lock:
            state = self._read_state()
            state["dataset_dirty"] = True
            state["last_update"] = _utc_now()
            self._write_state(state)

    def mark_models_clean(self, expected_revision=None):
        with self._lock:
            state = self._read_state()
            if self.history_backend == "postgres":
                current = self.postgres_repository.revision()
                # Si llegaron registros mientras entrenábamos, dejar dirty.
                state["dataset_dirty"] = (
                    expected_revision is not None and current != expected_revision
                )
                state["postgres_revision"] = (
                    expected_revision if expected_revision is not None else current
                )
            else:
                state["dataset_dirty"] = False
            state["model_last_refresh"] = _utc_now()
            self._write_state(state)

    # ESTADO DEL DATASET
    def get_status(self):
        with self._lock:
            state = self._read_state()
            if self.history_backend == "postgres":
                summary = self.postgres_repository.stats()
                records, years = summary["records"], summary["years"]
                history_label = f"PostgreSQL: {self.postgres_repository.label}"
            else:
                df = self._read_history()
                records = len(df)
                history_label = str(self.history_path)
                years = []
                if "date" in df.columns and not df.empty:
                    parsed_dates = pd.to_datetime(df["date"], errors="coerce", utc=True)
                    years = sorted(
                        parsed_dates.dt.year.dropna().astype(int).unique().tolist()
                    )
            return {
                "competition_id": self.competition_id,
                "competition": self.competition["name"],
                "history_path": history_label,
                "history_backend": self.history_backend,
                "records": records,
                "years": years,
                "dataset_dirty": self.is_dirty(),
                "last_update": state.get("last_update"),
                "last_fixture_id": state.get("last_fixture_id"),
                "last_match": state.get("last_match"),
                "last_result": state.get("last_result"),
                "records_added_total": state.get("records_added_total", 0),
                "model_last_refresh": state.get("model_last_refresh"),
                "pending_fixtures": list(
                    (state.get("pending_fixtures") or {}).values()
                ),
            }

    # OBTENER PARTIDOS PENDIENTES
    def get_pending_fixture_ids(
        self,
    ):

        with self._lock:
            state = self._read_state()
            pending = state.get("pending_fixtures") or {}
            fixture_ids = []

            for item in pending.values():
                fixture_id = item.get("fixture_id")

                if fixture_id is None:
                    continue

                try:

                    fixture_ids.append(int(fixture_id))

                except (
                    TypeError,
                    ValueError,
                ):

                    continue

            return fixture_ids
