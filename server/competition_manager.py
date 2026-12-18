import threading
import time

import pandas as pd

from competition_config import (
    DEFAULT_COMPETITION_ID,
    get_competition,
    list_competitions,
    INACTIVE_TEAMS_BY_COMPETITION,
)
from dataset_sync_service import DatasetSyncService
from live_service import LiveFootballService
from match_history_service import MatchHistoryService
from prediccion_ligamx import (
    DixonColesModel,
    SpecialMarketsModel,
)
from ml_models import (
    preparar_features_al_vuelo,
    entrenar_xgboost_tarjetas,
    entrenar_xgboost_tarjetas_probabilidad,
    entrenar_xgboost_marcadores,
    entrenar_xgboost_goles,
    entrenar_xgboost_goles_mercados,
    entrenar_xgboost_corners,
    entrenar_xgboost_corners_mercados,
    entrenar_xgboost_1x2,
    entrenar_xgboost_tiros,
)
from cross_competition_form import CrossCompetitionForm

REQUIRED_DATASET_COLUMNS = [
    "home_team",
    "away_team",
    "referee",
    "home_goals",
    "away_goals",
    "home_corners",
    "away_corners",
    "total_corners",
    "home_cards",
    "away_cards",
    "total_cards",
    "date",
    "home_sont",
    "away_sont",
    "home_shots_off",
    "away_shots_off",
    "home_shots_total",
    "away_shots_total",
]


def _unique_values(series):
    values = {}

    for value in series:
        if pd.isna(value):
            continue

        text = str(value).strip()

        if not text:
            continue

        normalized = text.casefold()

        if normalized in {
            "nan",
            "null",
            "none",
            "n/a",
        }:
            continue

        if normalized not in values:
            values[normalized] = text

    result = list(values.values())
    result.sort(key=lambda item: item.casefold())

    return result


class CompetitionRuntime:
    def __init__(
        self,
        competition,
    ):
        self.competition = competition
        self.state = {
            "df": None,
            "dc_model": None,
            "spec_model": None,
            "xgb_tarjetas": None,
            "equipos": [],
            "arbitros": [],
            "model_ready": False,
            "dataset_records": 0,
            "model_min_matches": int(competition.get("model_min_matches", 1)),
            "model_message": "Motor estadístico pendiente de inicialización.",
        }
        self.model_lock = threading.RLock()
        self.initialized = False
        self.cross_competition_form = None
        self.cross_competition_history_sources = []

        self.live_service = LiveFootballService(
            competition=competition,
        )
        self.history_service = MatchHistoryService(
            competition=competition,
        )
        self.dataset_sync_service = DatasetSyncService(
            live_service=self.live_service,
            history_service=self.history_service,
            competition=competition,
        )


class CompetitionManager:
    def __init__(self):
        self._runtimes = {}
        self._lock = threading.RLock()

    def list_competitions(self):
        return list_competitions()

    def get_runtime(
        self,
        competition_id=None,
    ):
        competition = get_competition(competition_id)
        competition_id = competition["id"]

        with self._lock:
            runtime = self._runtimes.get(competition_id)

            if runtime is None:
                runtime = CompetitionRuntime(competition)
                self._runtimes[competition_id] = runtime

            return runtime

    @staticmethod
    def _history_file_signature(path):
        try:
            stat = path.stat()
        except FileNotFoundError:
            return None

        return stat.st_mtime_ns, stat.st_size

    @classmethod
    def _history_revision(cls, history_service):
        revision = history_service.get_history_revision()
        if revision is not None:
            return revision
        return cls._history_file_signature(history_service.history_path)

    def _load_cross_competition_form(self, target_competition):
        target_group = target_competition.get("team_context_group", "men")
        history_frames = []
        history_sources = []

        for item in self.list_competitions():
            competition_id = item["id"]
            if competition_id == target_competition["id"]:
                continue

            competition = get_competition(competition_id)
            if competition.get("team_context_group", "men") != target_group:
                continue

            source_runtime = self.get_runtime(competition_id)
            history_service = source_runtime.history_service
            revision = self._history_revision(history_service)
            history_sources.append((competition_id, history_service, revision))

            source_df = history_service.load_history()
            required = {
                "date",
                "home_team",
                "away_team",
                "home_goals",
                "away_goals",
            }
            missing = sorted(required.difference(source_df.columns))
            if missing:
                raise RuntimeError(
                    f"El histórico de {competition['name']} no contiene "
                    "las columnas requeridas para forma cruzada: "
                    + ", ".join(missing)
                )

            source_df["home_team"] = source_df["home_team"].apply(
                source_runtime.history_service.normalize_team_name
            )
            source_df["away_team"] = source_df["away_team"].apply(
                source_runtime.history_service.normalize_team_name
            )
            source_df["competition_id"] = competition_id
            history_frames.append(source_df)

        history = (
            pd.concat(history_frames, ignore_index=True)
            if history_frames
            else pd.DataFrame(
                columns=[
                    "date",
                    "home_team",
                    "away_team",
                    "home_goals",
                    "away_goals",
                    "competition_id",
                ]
            )
        )
        return CrossCompetitionForm(history), history_sources

    def _cross_competition_history_changed(self, runtime):
        for _, history_service, previous_revision in (
            runtime.cross_competition_history_sources
        ):
            if self._history_revision(history_service) != previous_revision:
                return True

        return False

    def initialize_models(
        self,
        competition_id=None,
        force=False,
    ):
        runtime = self.get_runtime(competition_id)

        with runtime.model_lock:
            if runtime.initialized and not force:
                return runtime.state

            history_path = runtime.history_service.history_path
            # Cambiamos el consumo de CSV a PostgreSQL
            source_name = (
                runtime.history_service.postgres_repository.label
                if runtime.history_service.history_backend == "postgres"
                else str(history_path)
            )
            revision_before_training = runtime.history_service.get_history_revision()

            print("\n" + "=" * 50)
            print(
                "⚽ GOALX - INICIANDO MOTOR ESTADÍSTICO",
                runtime.competition["name"],
            )
            print("=" * 50)
            # print(f"📂 CSV: {history_path}")

            # if not history_path.is_file():
            #     raise FileNotFoundError(f"No se encontró el CSV: {history_path}")
            print(f"📂 Histórico ({runtime.history_service.history_backend}): {source_name}")

            # df = pd.read_csv(history_path)
            df = runtime.history_service.load_history()

            missing = [
                column
                for column in REQUIRED_DATASET_COLUMNS
                if column not in df.columns
            ]

            if missing:
                raise RuntimeError(
                    "Faltan columnas obligatorias: " + ", ".join(missing)
                )

            if not df.empty:
                df["home_team"] = df["home_team"].apply(
                    runtime.history_service.normalize_team_name
                )
                df["away_team"] = df["away_team"].apply(
                    runtime.history_service.normalize_team_name
                )

                equipos = _unique_values(
                    pd.concat(
                        [
                            df["home_team"],
                            df["away_team"],
                        ],
                        ignore_index=True,
                    )
                )

                # --- Filtrado dinamico desde el backend ---
                # Buscamos la lista de exclusión correspondiente
                equipos_a_excluir = INACTIVE_TEAMS_BY_COMPETITION.get(
                    competition_id, set()
                )

                # Excluimos los equipos para que no lleguen al front
                equipos = [eq for eq in equipos if eq not in equipos_a_excluir]
                # ------------------------------------------

                arbitros = _unique_values(df["referee"])
                arbitros = [
                    referee
                    for referee in arbitros
                    if referee.casefold() != "desconocido"
                ]
                arbitros.insert(0, "Desconocido")
            else:
                equipos = []
                arbitros = ["Desconocido"]

            (
                runtime.cross_competition_form,
                runtime.cross_competition_history_sources,
            ) = self._load_cross_competition_form(runtime.competition)

            records = len(df)
            minimum = int(runtime.competition.get("model_min_matches", 1))

            runtime.state["df"] = df
            runtime.state["equipos"] = equipos
            runtime.state["arbitros"] = arbitros
            runtime.state["dataset_records"] = records
            runtime.state["model_min_matches"] = minimum
            runtime.state["dc_model"] = None
            runtime.state["spec_model"] = None
            runtime.state["model_ready"] = False

            print(f"✅ Partidos cargados: {records}")
            print(f"✅ Equipos disponibles: {len(equipos)}")
            print(f"✅ Árbitros disponibles: {len(arbitros)}")

            if records < minimum:
                missing_records = max(0, minimum - records)
                runtime.state["model_message"] = (
                    f"El histórico de {runtime.competition['name']} "
                    f"tiene {records} partidos. Se requieren al menos "
                    f"{minimum} para habilitar el motor estadístico. "
                    f"Faltan {missing_records}."
                )
                runtime.initialized = True
                runtime.history_service.mark_models_clean(
                    expected_revision=revision_before_training
                )

                print(
                    "🟡 MOTOR EN ESPERA:",
                    runtime.state["model_message"],
                )

                return runtime.state

            print("⚙️ Entrenando Dixon-Coles...")
            started = time.time()
            dc_model = DixonColesModel()
            dc_model.fit(df.copy())
            print(
                "   ✅ Dixon-Coles preparado en "
                f"{time.time() - started:.2f} segundos."
            )

            print("⚙️ Preparando mercados de córners y tarjetas...")
            started = time.time()
            spec_model = SpecialMarketsModel()
            spec_model.fit(df.copy())
            print(
                "   ✅ Mercados especiales preparados en "
                f"{time.time() - started:.2f} segundos."
            )

            print("⚙️ Preparando variables para XGBoost...")
            started = time.time()
            df_features = preparar_features_al_vuelo(df)
            df_goal_features = runtime.cross_competition_form.add_features(
                df_features,
                runtime.competition["id"],
            )
            print(
                "   ✅ Variables preparadas en "
                f"{time.time() - started:.2f} segundos."
            )

            print("⚙️ Entrenando modelo XGBoost para tarjetas...")
            started = time.time()
            xgb_model = entrenar_xgboost_tarjetas(
                df_goal_features,
                features_prepared=True,
            )
            xgb_clasificador = entrenar_xgboost_tarjetas_probabilidad(
                df_goal_features,
                features_prepared=True,
            )
            print(
                "   ✅ XGBoost de tarjetas preparado en "
                f"{time.time() - started:.2f} segundos."
            )

            print("⚙️ Entrenando modelo XGBoost para marcadores...")
            started = time.time()
            xgb_marcadores, le_marcadores = entrenar_xgboost_marcadores(
                df_goal_features,
                features_prepared=True,
            )
            print(
                f"   ✅ XGBoost de Marcadores preparado en {time.time() - started:.2f} seg."
            )

            print("⚙️ Entrenando modelos XGBoost para goles (xG)...")
            started = time.time()
            xgb_goles_home, xgb_goles_away = entrenar_xgboost_goles(
                df_goal_features,
                features_prepared=True,
            )
            print(
                f"   ✅ XGBoost de Goles preparado en {time.time() - started:.2f} seg."
            )

            print("⚙️ Entrenando modelos XGBoost para mercados de goles...")
            started = time.time()
            xgb_ou15, xgb_ou25, xgb_btts = entrenar_xgboost_goles_mercados(
                df_goal_features,
                features_prepared=True,
            )
            print(
                f"   ✅ XGBoost para mercados de goles preparado en {time.time() - started:.2f} seg."
            )

            print("⚙️ Entrenando modelos XGBoost para Córners...")
            started = time.time()
            xgb_corn_h, xgb_corn_a, xgb_corn_ou95 = entrenar_xgboost_corners(
                df_goal_features,
                features_prepared=True,
            )
            xgb_c_h45, xgb_c_h55, xgb_c_a35, xgb_c_a45 = (
                entrenar_xgboost_corners_mercados(
                    df_goal_features,
                    features_prepared=True,
                )
            )
            print(
                f"   ✅ XGBoost para Córners listo en {time.time() - started:.2f} seg."
            )

            print("⚙️ Entrenando modelo XGBoost para 1X2...")
            started = time.time()
            runtime.state["xgb_1x2"] = entrenar_xgboost_1x2(
                df_goal_features,
                features_prepared=True,
            )
            print(
                f"   ✅ XGBoost para 1X2 preparado en {time.time() - started:.2f} seg."
            )

            print("⚙️ Entrenando modelos XGBoost para Tiros (SOT y Totales)...")
            started = time.time()
            xgb_sot_home, xgb_sot_away, xgb_shots_home, xgb_shots_away = (
                entrenar_xgboost_tiros(
                    df_goal_features,
                    features_prepared=True,
                )
            )
            print(f"   ✅ XGBoost de Tiros listo en {time.time() - started:.2f} seg.")

            runtime.state["dc_model"] = dc_model
            runtime.state["spec_model"] = spec_model
            # Tarjetas (IA)
            runtime.state["xgb_tarjetas"] = xgb_model
            runtime.state["xgb_tarjetas_clasificador"] = xgb_clasificador
            # Marcadores (IA)
            runtime.state["xgb_marcadores"] = xgb_marcadores
            runtime.state["le_marcadores"] = le_marcadores
            # Goles (IA)
            runtime.state["xgb_goles_home"] = xgb_goles_home
            runtime.state["xgb_goles_away"] = xgb_goles_away
            runtime.state["xgb_ou15"] = xgb_ou15
            runtime.state["xgb_ou25"] = xgb_ou25
            runtime.state["xgb_btts"] = xgb_btts
            # Corners (IA)
            runtime.state["xgb_corners_home"] = xgb_corn_h
            runtime.state["xgb_corners_away"] = xgb_corn_a
            runtime.state["xgb_corners_ou95"] = xgb_corn_ou95
            runtime.state["xgb_c_h45"] = xgb_c_h45
            runtime.state["xgb_c_h55"] = xgb_c_h55
            runtime.state["xgb_c_a35"] = xgb_c_a35
            runtime.state["xgb_c_a45"] = xgb_c_a45

            # Tiros a Puerta (IA)
            runtime.state["xgb_sot_home"] = xgb_sot_home
            runtime.state["xgb_sot_away"] = xgb_sot_away
            # Tiros Totales (IA)
            runtime.state["xgb_shots_home"] = xgb_shots_home
            runtime.state["xgb_shots_away"] = xgb_shots_away

            runtime.state["model_ready"] = True
            runtime.state["model_message"] = (
                f"Motor estadístico de {runtime.competition['name']} listo."
            )
            runtime.initialized = True

            runtime.history_service.mark_models_clean(
                expected_revision=revision_before_training
            )

            print(f"🟢 MOTOR {runtime.competition['name']} LISTO\n")

            return runtime.state

    def ensure_models_fresh(
        self,
        competition_id=None,
    ):
        runtime = self.get_runtime(competition_id)

        if not runtime.initialized:
            self.initialize_models(runtime.competition["id"])
            return True

        if not runtime.history_service.is_dirty():
            if not self._cross_competition_history_changed(runtime):
                return False

        with runtime.model_lock:
            if (
                not runtime.history_service.is_dirty()
                and not self._cross_competition_history_changed(runtime)
            ):
                return False

            print(
                "🔄 Reentrenando modelos de",
                runtime.competition["name"],
            )
            self.initialize_models(
                runtime.competition["id"],
                force=True,
            )
            return True

    def preload_default(self):
        self.initialize_models(DEFAULT_COMPETITION_ID)

    def runtimes_for_dataset_sync(self):
        runtimes = []

        for competition in list_competitions():
            config = get_competition(competition["id"])

            if not config.get("dataset_sync_enabled", False):
                continue

            runtimes.append(self.get_runtime(config["id"]))

        return runtimes
