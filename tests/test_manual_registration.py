"""Pruebas del registro manual sin conexión a PostgreSQL."""

import asyncio
import ast
import contextlib
import importlib.util
import io
import json
import os
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI, HTTPException
from psycopg import sql

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from manual_registration import create_manual_matches_router
from postgres_history_repository import COLUMNS, PostgresHistoryRepository


class FakeDatabaseError(Exception):
    pass


class FakeRepository:
    psycopg = SimpleNamespace(Error=FakeDatabaseError)

    def __init__(self):
        self.rows = {}

    def insert_finished_match(self, row):
        if row["fixture_id"] in self.rows:
            return False
        self.rows[row["fixture_id"]] = row
        return True


class FakeHistory:
    def __init__(self):
        self.history_backend = "postgres"
        self.postgres_repository = FakeRepository()
        self.dirty = False

    def mark_dataset_dirty(self):
        self.dirty = True


async def request(app, method, path, *, body=None, admin=True, content_type="application/json", cookie=None):
    path, _, query = path.partition("?")
    headers = [(b"content-type", content_type.encode())]
    if admin:
        headers.append((b"x-test-admin", b"yes"))
    if cookie:
        headers.append((b"cookie", cookie.encode()))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": query.encode(),
        "headers": headers,
        "client": ("127.0.0.1", 1),
        "server": ("test", 80),
        "root_path": "",
    }
    messages = []
    sent = False

    async def receive():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": json.dumps(body).encode() if body is not None else b"", "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    status = next(message["status"] for message in messages if message["type"] == "http.response.start")
    response = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
    return status, json.loads(response) if response else None


def valid_match():
    return {
        "fixture_id": 123,
        "date": "2026-03-01",
        "referee": "Árbitro",
        "home_team": "Local",
        "away_team": "Visitante",
        "home_goals": 2,
        "away_goals": 1,
        "home_corners": 4,
        "away_corners": 3,
        "home_cards": 2,
        "away_cards": 3,
        "home_sont": 5,
        "away_sont": 2,
        "home_shots_total": 10,
        "away_shots_total": 6,
    }


class ManualRegistrationTests(unittest.TestCase):
    def setUp(self):
        self.runtimes = {
            competition: SimpleNamespace(
                competition={"id": competition},
                history_service=FakeHistory(),
                state={"equipos": ["Local", "Visitante"]},
            )
            for competition in ("liga-mx", "laliga")
        }

        def runtime_provider(competition):
            if competition not in self.runtimes:
                raise HTTPException(status_code=404, detail="Competición desconocida")
            return self.runtimes[competition]

        def require_admin(request):
            if request.headers.get("x-test-admin") != "yes":
                raise HTTPException(status_code=401, detail="No autorizado")

        app = FastAPI()
        app.include_router(create_manual_matches_router(runtime_provider, require_admin, lambda _: None))
        self.app = app

    def call(self, method, competition="liga-mx", **kwargs):
        path = "/api/admin/matches" + ("/form" if method == "GET" else "")
        return asyncio.run(request(self.app, method, f"{path}?competition={competition}", **kwargs))

    def test_requires_admin_for_read_and_write(self):
        self.assertEqual(self.call("GET", admin=False)[0], 401)
        self.assertEqual(self.call("POST", admin=False, body=valid_match())[0], 401)
        self.assertEqual(self.runtimes["liga-mx"].history_service.postgres_repository.rows, {})

    def test_form_and_successful_insert_with_derived_values(self):
        status, form = self.call("GET")
        self.assertEqual(status, 200)
        self.assertEqual(form["teams"], ["Local", "Visitante"])
        self.assertEqual(len(form["fields"]), 15)

        status, result = self.call("POST", body=valid_match())
        self.assertEqual(status, 201)
        self.assertTrue(result["refresh_marker_saved"])
        history = self.runtimes["liga-mx"].history_service
        row = history.postgres_repository.rows[123]
        self.assertEqual((row["total_corners"], row["total_cards"]), (7, 5))
        self.assertEqual((row["home_shots_off"], row["away_shots_off"]), (5, 4))
        self.assertTrue(history.dirty)
        self.assertEqual(self.runtimes["laliga"].history_service.postgres_repository.rows, {})

    def test_duplicate_rejected_without_overwriting(self):
        self.assertEqual(self.call("POST", body=valid_match())[0], 201)
        changed = {**valid_match(), "home_goals": 9}
        self.assertEqual(self.call("POST", body=changed)[0], 409)
        self.assertEqual(self.runtimes["liga-mx"].history_service.postgres_repository.rows[123]["home_goals"], 2)

    def test_invalid_values_rejected(self):
        bad_values = [
            {"home_goals": -1},
            {"home_goals": True},
            {"home_goals": 1.5},
            {"home_goals": "1"},
            {"home_team": "visitante"},
            {"home_team": "Otro"},
            {"home_sont": 11},
            {"date": "2026-02-30"},
            {"date": 0},
            {"date": "2026-03-01T00:00:00Z"},
            {"fixture_id": 0},
            {"total_cards": 1},
        ]
        for invalid in bad_values:
            with self.subTest(invalid=invalid):
                self.assertEqual(self.call("POST", body={**valid_match(), **invalid})[0], 422)
        self.assertEqual(self.runtimes["liga-mx"].history_service.postgres_repository.rows, {})

    def test_requires_postgres_and_valid_competition(self):
        self.runtimes["liga-mx"].history_service.history_backend = "csv"
        self.assertEqual(self.call("POST", body=valid_match())[0], 503)
        self.assertEqual(self.call("GET", competition="unknown")[0], 404)
        self.assertEqual(self.runtimes["liga-mx"].history_service.postgres_repository.rows, {})

    def test_database_failure_and_content_type_do_not_report_success(self):
        repository = self.runtimes["liga-mx"].history_service.postgres_repository
        self.assertEqual(self.call("POST", body=valid_match(), content_type="text/plain")[0], 415)
        with patch.object(repository, "insert_finished_match", side_effect=FakeDatabaseError("test")):
            with self.assertLogs("manual_registration", level="ERROR"):
                self.assertEqual(self.call("POST", body=valid_match())[0], 503)
        self.assertFalse(self.runtimes["liga-mx"].history_service.dirty)

    def test_reports_committed_insert_if_dirty_marker_fails(self):
        history = self.runtimes["liga-mx"].history_service

        def fail():
            raise OSError("test")

        history.mark_dataset_dirty = fail
        with self.assertLogs("manual_registration", level="ERROR"):
            status, result = self.call("POST", body=valid_match())
        self.assertEqual(status, 201)
        self.assertFalse(result["refresh_marker_saved"])
        self.assertIn(123, history.postgres_repository.rows)


class RepositoryInsertTests(unittest.TestCase):
    def test_insert_uses_configured_table_and_duplicate_safe_sql(self):
        class FakeCursor:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def execute(self, query, values):
                self.query = query.as_string()
                self.values = values

            def fetchone(self):
                return (123,)

        class FakeConnection:
            def __init__(self):
                self.cursor_instance = FakeCursor()
                self.committed = False

            def __enter__(self):
                return self

            def __exit__(self, exc_type, *_):
                self.committed = exc_type is None
                return False

            def cursor(self):
                return self.cursor_instance

        connection = FakeConnection()
        repository = PostgresHistoryRepository.__new__(PostgresHistoryRepository)
        repository.sql = sql
        repository.table_sql = sql.Identifier("public", "historial_laliga")
        repository.cols_sql = sql.SQL(", ").join(map(sql.Identifier, COLUMNS))
        repository._connect = lambda: connection
        row = {**valid_match(), "total_corners": 7, "total_cards": 5, "home_shots_off": 5, "away_shots_off": 4}
        self.assertTrue(repository.insert_finished_match(row))
        self.assertIn('"public"."historial_laliga"', connection.cursor_instance.query)
        self.assertIn("ON CONFLICT (fixture_id) DO NOTHING RETURNING fixture_id", connection.cursor_instance.query)
        self.assertEqual(connection.cursor_instance.values[COLUMNS.index("fixture_id")], 123)
        self.assertTrue(connection.committed)


class ActualAuthenticationTests(unittest.TestCase):
    def test_api_uses_real_admin_session_without_external_services(self):
        history = FakeHistory()
        runtime = SimpleNamespace(
            competition={"id": "liga-mx"},
            history_service=history,
            state={"equipos": ["Local", "Visitante"]},
            live_service=object(),
            dataset_sync_service=object(),
        )

        class FakeManager:
            def get_runtime(self, competition_id=None):
                if competition_id not in (None, "liga-mx"):
                    raise ValueError("Competición desconocida")
                return runtime

            def ensure_models_fresh(self, _):
                return False

        from fastapi import APIRouter

        replacements = {}
        for name in ("competition_manager", "public_chat", "live_service", "prediccion_ligamx", "ml_models"):
            replacements[name] = ModuleType(name)
        replacements["competition_manager"].CompetitionManager = FakeManager
        replacements["public_chat"].router = APIRouter()

        async def chat_reset_worker():
            return None

        replacements["public_chat"].chat_reset_worker = chat_reset_worker
        replacements["live_service"].APIQuotaExceededError = type("APIQuotaExceededError", (Exception,), {})
        replacements["live_service"].get_quota_status = lambda: {}
        replacements["prediccion_ligamx"].analizar_h2h = lambda *args: None
        replacements["ml_models"].preparar_features_al_vuelo = lambda *args: None
        replacements["ml_models"].calcular_distribucion_tiros = lambda *args: None

        read_text = Path.read_text

        def safe_read_text(path, *args, **kwargs):
            if path.name == ".env":
                return ""
            return read_text(path, *args, **kwargs)

        environment = {
            "GOALX_ADMIN_USER": "unit-admin",
            "GOALX_ADMIN_PASSWORD": "unit-password",
            "GOALX_ADMIN_PASSWORD_HASH": "",
            "GOALX_SESSION_SECRET": "unit-secret",
            "GOALX_SESSION_SECONDS": "3600",
        }
        with patch.dict(sys.modules, replacements), patch.dict(os.environ, environment), patch.object(Path, "read_text", safe_read_text):
            spec = importlib.util.spec_from_file_location(
                "api_server_manual_test", Path(__file__).resolve().parents[1] / "server" / "api_server.py"
            )
            module = importlib.util.module_from_spec(spec)
            source = Path(spec.origin).read_text(encoding="utf-8")
            tree = ast.parse(source, filename=spec.origin)
            original_count = len(tree.body)
            # La inicialización real de streams escribe archivos al importar la API.
            tree.body = [
                node for node in tree.body
                if not (
                    isinstance(node, ast.Expr)
                    and isinstance(node.value, ast.Call)
                    and isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "_initialize_streams_storage"
                )
            ]
            self.assertEqual(len(tree.body), original_count - 1)
            with contextlib.redirect_stdout(io.StringIO()):
                exec(compile(tree, spec.origin, "exec"), module.__dict__)
            path = "/api/admin/matches?competition=liga-mx"
            form_path = "/api/admin/matches/form?competition=liga-mx"
            self.assertEqual(asyncio.run(request(module.app, "GET", form_path, admin=False))[0], 401)
            self.assertEqual(asyncio.run(request(module.app, "POST", path, body=valid_match(), admin=False))[0], 401)
            user_cookie = f"goalx_session={module._create_auth_session('test', 'USER')}"
            self.assertEqual(asyncio.run(request(module.app, "POST", path, body=valid_match(), cookie=user_cookie))[0], 401)
            admin_cookie = f"goalx_session={module._create_auth_session('test', 'ADMIN')}"
            status, _ = asyncio.run(request(module.app, "POST", path, body=valid_match(), cookie=admin_cookie))
            self.assertEqual(status, 201)
            self.assertIn(123, history.postgres_repository.rows)
            status, result = asyncio.run(request(module.app, "GET", form_path, cookie=admin_cookie))
            self.assertEqual(status, 200)
            self.assertEqual(result["teams"], ["Local", "Visitante"])


if __name__ == "__main__":
    unittest.main()
