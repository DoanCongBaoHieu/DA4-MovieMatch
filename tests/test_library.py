import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException
from app.routers.library import valid_rating, checked_ids, write
from app.repositories.library_repository import SessionEnded
from app.repositories.library_repository import kinds


class LibraryTests(unittest.TestCase):
    def test_half_stars_only(self):
        for value in (.5, 1, 3.5, 5):
            self.assertEqual(valid_rating(value), value)
        for value in (0, 5.5, 2.25, True, "4", None):
            with self.assertRaises(HTTPException):
                valid_rating(value)

    def test_batch_bounds_and_deduplication(self):
        self.assertEqual(checked_ids([1, 2, 1]), [1, 2])
        for value in ([True], [0], [2**31], list(range(1, 502)), "1"):
            with self.assertRaises(HTTPException):
                checked_ids(value)

    def test_independent_relations(self):
        self.assertEqual(len(set(kinds.values())), 4)

    def test_expired_session_cannot_complete_write(self):
        with patch("app.routers.library.run_in_threadpool", new_callable=AsyncMock, side_effect=SessionEnded), \
                patch("app.routers.library.auth_context"):
            with self.assertRaises(HTTPException) as result:
                asyncio.run(write(object(), {"id": 1}, lambda: None))
        self.assertEqual(result.exception.status_code, 401)
