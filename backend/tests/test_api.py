"""API endpoint tests for theatres router."""

from datetime import UTC, datetime
import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.core.db import get_db
from app.core.exceptions import ConflictError, NotFoundError
from app.main import app
from app.models.theatre import Theatre


def _make_theatre(
    *,
    theatre_id: int = 1,
    name: str = "Screen 1",
    layout: list[dict] | None = None,
    deleted_at: datetime | None = None,
) -> Theatre:
    return Theatre(
        id=theatre_id,
        name=name,
        layout=layout if layout is not None else [{"row": "A", "seats": 10}],
        created_at=datetime(2026, 12, 5, 12, 0, tzinfo=UTC),
        deleted_at=deleted_at,
    )


class TheatreAPITests(unittest.TestCase):
    """HTTP contract tests for /theatres endpoints."""

    def setUp(self) -> None:
        self.fake_db = MagicMock()
        app.dependency_overrides[get_db] = lambda: self.fake_db
        self.client = TestClient(app)

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    @patch("app.api.routers.theatres.theatre_service.list_theatres")
    def test_list_theatres_passes_search_page_pagelimit_and_view(
        self, mock_list: MagicMock
    ) -> None:
        t1 = _make_theatre(theatre_id=1, name="IMAX 1")
        mock_list.return_value = ([t1], 3)

        resp = self.client.get("/theatres?search=imax&page=2&pagelimit=1")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["total"], 3)
        self.assertEqual(body["page"], 2)
        self.assertEqual(body["pagelimit"], 1)
        self.assertEqual(body["total_pages"], 3)
        self.assertEqual(len(body["items"]), 1)
        self.assertEqual(body["items"][0]["seat_count"], 10)
        self.assertEqual(body["items"][0]["has_layout"], True)
        self.assertNotIn("deleted_at", body["items"][0])

        mock_list.assert_called_once_with(
            self.fake_db,
            search="imax",
            page=2,
            pagelimit=1,
            view="public",
            include_deleted=False,
        )

    @patch("app.api.routers.theatres.theatre_service.list_theatres")
    def test_list_theatres_admin_view_includes_deleted_at(
        self, mock_list: MagicMock
    ) -> None:
        deleted_ts = datetime(2026, 12, 5, 13, 0, tzinfo=UTC)
        t1 = _make_theatre(theatre_id=1, name="Old Screen", deleted_at=deleted_ts)
        mock_list.return_value = ([t1], 1)

        resp = self.client.get("/theatres?view=admin&include_deleted=true")
        self.assertEqual(resp.status_code, 200)
        item = resp.json()["items"][0]
        self.assertIn("deleted_at", item)
        self.assertIsNotNone(item["deleted_at"])

    def test_list_theatres_validates_pagination_bounds(self) -> None:
        self.assertEqual(self.client.get("/theatres?page=0").status_code, 422)
        self.assertEqual(self.client.get("/theatres?pagelimit=0").status_code, 422)
        self.assertEqual(self.client.get("/theatres?pagelimit=101").status_code, 422)

    @patch("app.api.routers.theatres.theatre_service.get_theatre")
    def test_get_theatre_by_id_and_not_found(self, mock_get: MagicMock) -> None:
        mock_get.return_value = _make_theatre(theatre_id=7, name="Gold Class")
        resp = self.client.get("/theatres/7")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], 7)
        self.assertEqual(resp.json()["name"], "Gold Class")

        mock_get.side_effect = NotFoundError(
            code="THEATRE_NOT_FOUND", message="Theatre 999 not found"
        )
        missing = self.client.get("/theatres/999")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["detail"]["code"], "THEATRE_NOT_FOUND")

    @patch("app.api.routers.theatres.theatre_service.create_theatre")
    def test_create_theatre_success_and_conflict(self, mock_create: MagicMock) -> None:
        mock_create.return_value = _make_theatre(
            theatre_id=5,
            name="Dolby Atmos",
            layout=[{"row": "A", "seats": 8}, {"row": "B", "seats": 10}],
        )

        resp = self.client.post(
            "/theatres",
            json={
                "name": "Dolby Atmos",
                "layout": [{"row": "A", "seats": 8}, {"row": "B", "seats": 10}],
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["id"], 5)
        self.assertEqual(data["seat_count"], 18)
        self.assertEqual(data["has_layout"], True)

        mock_create.side_effect = ConflictError(
            code="THEATRE_NAME_EXISTS",
            message="A theatre named 'Dolby Atmos' already exists",
        )
        conflict_resp = self.client.post(
            "/theatres",
            json={"name": "Dolby Atmos", "layout": [{"row": "A", "seats": 8}]},
        )
        self.assertEqual(conflict_resp.status_code, 409)
        self.assertEqual(
            conflict_resp.json()["detail"]["code"],
            "THEATRE_NAME_EXISTS",
        )

    def test_create_theatre_validation_errors(self) -> None:
        resp = self.client.post("/theatres", json={"name": "", "layout": []})
        self.assertEqual(resp.status_code, 422)

    @patch("app.api.routers.theatres.theatre_service.update_theatre")
    def test_edit_theatre_success_and_errors(self, mock_update: MagicMock) -> None:
        mock_update.return_value = _make_theatre(
            theatre_id=1,
            name="Renamed Screen",
            layout=[{"row": "VIP", "seats": 6}],
        )
        resp = self.client.patch(
            "/theatres/1",
            json={
                "name": "Renamed Screen",
                "layout": [{"row": "VIP", "seats": 6}],
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["name"], "Renamed Screen")
        self.assertEqual(resp.json()["seat_count"], 6)

        mock_update.side_effect = NotFoundError(
            code="THEATRE_NOT_FOUND", message="Theatre 99 not found"
        )
        not_found = self.client.patch("/theatres/99", json={"name": "X"})
        self.assertEqual(not_found.status_code, 404)
        self.assertEqual(not_found.json()["detail"]["code"], "THEATRE_NOT_FOUND")

        empty_patch = self.client.patch("/theatres/1", json={})
        self.assertEqual(empty_patch.status_code, 422)

    @patch("app.api.routers.theatres.theatre_service.delete_theatre")
    def test_soft_delete_theatre(self, mock_delete: MagicMock) -> None:
        mock_delete.return_value = 3
        resp = self.client.delete("/theatres/1")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"cancelled_bookings": 3})

        mock_delete.side_effect = NotFoundError(
            code="THEATRE_NOT_FOUND", message="Theatre 1 not found"
        )
        missing = self.client.delete("/theatres/1")
        self.assertEqual(missing.status_code, 404)
