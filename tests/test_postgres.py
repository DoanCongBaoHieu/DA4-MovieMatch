import asyncio
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import OperationalError

from app.database import DataSourceError, database_connection, postgres_url
from app.main import app
from app.repositories.movie_repository import search_statements
from app.services.movie_service import movies_by_ids
from scripts.load_to_postgres import load_transaction, main as load_main
from scripts.postgres_data import read_dataset, validate_dataset


class PostgresPreparationTests(unittest.TestCase):
    def test_url_preserves_neon_query_parameters(self):
        url = postgres_url("postgresql://sample:p%40ss@example.invalid/db?sslmode=require&channel_binding=require")
        self.assertEqual(url.drivername, "postgresql+psycopg")
        self.assertEqual(dict(url.query), {"sslmode": "require", "channel_binding": "require"})
        self.assertEqual(url.password, "p@ss")

    def test_bad_or_missing_url_never_echoes_secret(self):
        for sample in ("", "private-value", "sqlite:///private-value"):
            with self.subTest(sample=bool(sample)), self.assertRaises(DataSourceError) as error:
                postgres_url(sample)
            self.assertNotIn("private-value", str(error.exception))

    def test_dry_run_real_dataset(self):
        movies, similarities = read_dataset()
        stats = validate_dataset(movies, similarities)
        self.assertEqual(stats, {"movies": 9742, "similarities": 45324, "with_neighbors": 2269,
                                 "unrated": 18, "missing_tmdb": 8})
        self.assertEqual(next(movie for movie in movies if movie[0] == 1)[-1], "0114709")

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(OSError):
                read_dataset(Path(folder), Path(folder) / "links.csv")

    def test_dry_run_does_not_even_read_connection_config(self):
        with patch("scripts.load_to_postgres.maintenance_url") as url, redirect_stdout(StringIO()):
            self.assertEqual(load_main(["--dry-run"]), 0)
        url.assert_not_called()

    def test_postgres_batch_does_not_load_local_catalog(self):
        row = {"movie_id": 1, "title": "Toy Story", "genres": "Animation", "release_year": 1995,
               "average_rating": 3.9209, "rating_count": 215, "tmdb_id": 862, "imdb_id": "0114709"}
        with (
            patch("app.services.movie_service.active_source", return_value="postgres"),
            patch("app.services.movie_service.movie_catalog") as local,
            patch("app.repositories.movie_repository.movie_rows", return_value=[row]) as sql,
        ):
            movie = movies_by_ids([1, 1])[1]
        sql.assert_called_once_with([1])
        local.assert_not_called()
        self.assertEqual(movie["imdbId"], "0114709")

    def test_search_is_parameterized(self):
        filters = {"sort": "relevance", "genre": ["Action"], "year_from": 1999, "year_to": None,
                   "min_rating": 3.5, "min_votes": 10}
        query = "film_with_%"
        count, rows = search_statements(filters, query)
        for statement in (count, rows.limit(24).offset(24)):
            compiled = statement.compile(dialect=postgresql.dialect())
            self.assertIn("strpos", str(compiled))
            self.assertNotIn(query, str(compiled))
            self.assertIn(query, compiled.params.values())

    def test_connection_error_is_sanitized(self):
        failure = OperationalError("statement", {}, Exception("postgresql://private-value"))
        with (patch("app.database.engine") as engine,
              self.assertLogs("app.database", level="WARNING") as log):
            engine.return_value.connect.side_effect = failure
            with self.assertRaises(DataSourceError) as error, database_connection():
                self.fail("Unexpected connection")
        self.assertNotIn("private-value", str(error.exception))
        self.assertNotIn("private-value", "".join(log.output))
        self.assertTrue(error.exception.__suppress_context__)

    def test_transaction_receives_exception_on_bad_copy(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ("test_db",)
        cursor.copy.return_value.__enter__.return_value.write_row.side_effect = RuntimeError("copy failed")
        with self.assertRaises(RuntimeError):
            load_transaction(connection, "test_db", ([(1, "Test Movie")], []))
        self.assertIs(connection.transaction.return_value.__exit__.call_args.args[0], RuntimeError)
        connection.commit.assert_not_called()

    def test_invalid_config_keeps_health_but_does_not_fall_back(self):
        async def get(path):
            messages = []

            async def receive():
                return {"type": "http.request", "body": b""}

            async def send(message):
                messages.append(message)

            await app({
                "type": "http", "method": "GET", "scheme": "http", "path": path,
                "query_string": b"", "headers": [], "root_path": "", "http_version": "1.1",
            }, receive, send)
            return messages[0]["status"], messages[1]["body"]

        with (
            patch("app.database.data_source", return_value="postgres"),
            patch("app.database.engine", side_effect=DataSourceError("private-value")),
            patch("app.services.movie_service.movie_catalog") as local,
            self.assertLogs("app.main", level="WARNING") as logs,
        ):
            self.assertEqual(asyncio.run(get("/health"))[0], 200)
            for path in ("/ready", "/api/movies/1/similar"):
                status, body = asyncio.run(get(path))
                self.assertEqual(status, 503)
                self.assertNotIn(b"private-value", body)
            self.assertNotIn("private-value", "".join(logs.output))
        local.assert_not_called()

    def test_wrong_database_is_rejected_before_ddl(self):
        connection = MagicMock()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = ("other",)
        with self.assertRaisesRegex(ValueError, "database"):
            load_transaction(connection, "test_db")
        self.assertFalse(any("CREATE TABLE" in str(call) for call in cursor.execute.call_args_list))
