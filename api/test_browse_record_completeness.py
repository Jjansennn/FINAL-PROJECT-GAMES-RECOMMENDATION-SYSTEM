"""
Property 11: Browse Response Record Completeness
=================================================
Validates Requirement 23.8:

    For any browse endpoint call that returns at least one record, every
    record must contain exactly the keys ``app_id``, ``title``,
    ``positive_ratio``, ``price_final``, ``date_release``, and ``tags``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ record ∈ response["data"] :
        set(record.keys()) == {"app_id", "title", "positive_ratio",
                               "price_final", "date_release", "tags"}

This is verified across every browse mode:

1. ``filter=free``   — free games filter
2. ``filter=top``    — top games by recommendation count
3. ``filter=new``    — newest games by release date
4. ``category=<tag>``— games filtered by genre tag

For each mode we assert:
- HTTP 200
- status == "success"
- data is a non-empty list
- every record has exactly the six required keys (no more, no fewer)
- each field has the expected Python type (int, str, float/int, float/int, str, list)
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Required record keys (Property 11)
# ---------------------------------------------------------------------------

REQUIRED_RECORD_KEYS = {"app_id", "title", "positive_ratio", "price_final", "date_release", "tags"}


# ---------------------------------------------------------------------------
# Canonical fake dataset
# ---------------------------------------------------------------------------

# Four games covering all browse modes:
#   app_id 10 → paid, Action tag
#   app_id 20 → free, RPG tag
#   app_id 30 → paid, Strategy tag
#   app_id 40 → free, Action + RPG tags
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40],
        "title": ["Action Hero", "Free RPG", "Strategy Wars", "Free Action RPG"],
        "positive_ratio": [90.0, 80.0, 70.0, 85.0],
        "price_final": [9.99, 0.0, 14.99, 0.0],
        "date_release": ["2020-01-01", "2021-06-15", "2022-03-10", "2023-07-01"],
    }
)

FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3, 3],
        "app_id": [10, 20, 20, 30, 10, 40],
        "is_recommended": [1, 1, 1, 1, 1, 1],
    }
)

FAKE_METADATA = {
    10: {"tags": ["Action"], "description": "An action game."},
    20: {"tags": ["RPG"], "description": "A role-playing game."},
    30: {"tags": ["Strategy"], "description": "A strategy game."},
    40: {"tags": ["Action", "RPG"], "description": "An action RPG."},
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_fake_svd() -> MagicMock:
    """Return a minimal mock Surprise SVD object."""
    svd = MagicMock()
    trainset = MagicMock()
    trainset.to_inner_uid.side_effect = lambda uid: 0
    svd.trainset = trainset
    pred = MagicMock()
    pred.est = 0.5
    svd.predict.return_value = pred
    return svd


def _make_client(
    games_df: pd.DataFrame,
    recs_df: pd.DataFrame | None = None,
    metadata: dict | None = None,
):
    """Return a Flask test client with injected fake artefacts.

    Parameters
    ----------
    games_df:
        The games dataset to inject.
    recs_df:
        The recommendations dataset to inject.  Defaults to FAKE_RECS_DF.
    metadata:
        The ``metadata_by_id`` dict to inject.  Defaults to FAKE_METADATA.
    """
    if recs_df is None:
        recs_df = FAKE_RECS_DF
    if metadata is None:
        metadata = FAKE_METADATA

    # Reload the app module fresh to avoid state bleed between tests
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models
    app_module.models["svd"] = _make_fake_svd()
    app_module.models["cosine_sim"] = np.eye(min(len(games_df), 3))
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames and metadata
    app_module.games_df = games_df.copy()
    app_module.recommendations_df = recs_df.copy()
    app_module.metadata_by_id = metadata

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


# ---------------------------------------------------------------------------
# Shared assertion helper
# ---------------------------------------------------------------------------


def assert_record_completeness(response, *, url: str, label: str = "") -> list:
    """Assert the response is successful and every record has exactly the required keys.

    Returns the ``data`` list for further inspection.
    """
    prefix = f"[{label}] " if label else ""

    assert response.status_code == 200, (
        f"{prefix}Expected HTTP 200 for {url!r} but got {response.status_code}. "
        f"Body: {response.get_data(as_text=True)}"
    )

    body = response.get_json()
    assert body is not None, f"{prefix}Response body is not valid JSON."
    assert body["status"] == "success", (
        f"{prefix}Expected status='success' but got '{body['status']}'. Body: {body}"
    )

    data = body["data"]
    assert isinstance(data, list), (
        f"{prefix}Expected 'data' to be a list, got {type(data)}."
    )
    assert len(data) > 0, (
        f"{prefix}Expected at least one record in the response for {url!r}, "
        f"but 'data' is empty."
    )

    # Core property: every record must have exactly the six required keys
    for i, record in enumerate(data):
        actual_keys = set(record.keys())
        assert actual_keys == REQUIRED_RECORD_KEYS, (
            f"{prefix}Record #{i} (app_id={record.get('app_id', '?')}) has keys "
            f"{actual_keys} but expected exactly {REQUIRED_RECORD_KEYS}. "
            f"Missing: {REQUIRED_RECORD_KEYS - actual_keys}. "
            f"Extra: {actual_keys - REQUIRED_RECORD_KEYS}."
        )

    return data


# ---------------------------------------------------------------------------
# Fixture: patched Flask test client backed by the canonical dataset
# ---------------------------------------------------------------------------


@pytest.fixture()
def client():
    """Yield a Flask test client backed by the canonical FAKE_GAMES_DF."""
    with _make_client(FAKE_GAMES_DF) as c:
        yield c


# ---------------------------------------------------------------------------
# Property 11 — core tests, one per browse mode
# ---------------------------------------------------------------------------


class TestBrowseRecordCompleteness:
    """Property 11: every browse record contains exactly the six required keys.

    **Validates: Requirements 23.8**
    """

    def test_filter_free_record_keys(self, client):
        """filter=free: every record has exactly the six required keys."""
        response = client.get("/games/browse?filter=free")
        assert_record_completeness(response, url="/games/browse?filter=free", label="free")

    def test_filter_top_record_keys(self, client):
        """filter=top: every record has exactly the six required keys."""
        response = client.get("/games/browse?filter=top")
        assert_record_completeness(response, url="/games/browse?filter=top", label="top")

    def test_filter_new_record_keys(self, client):
        """filter=new: every record has exactly the six required keys."""
        response = client.get("/games/browse?filter=new")
        assert_record_completeness(response, url="/games/browse?filter=new", label="new")

    def test_category_record_keys(self, client):
        """category=Action: every record has exactly the six required keys."""
        response = client.get("/games/browse?category=Action")
        assert_record_completeness(response, url="/games/browse?category=Action", label="category")


# ---------------------------------------------------------------------------
# Property 11 — field type validation
# ---------------------------------------------------------------------------


class TestBrowseRecordFieldTypes:
    """Property 11 (field types): each field in a browse record has the expected type.

    **Validates: Requirements 23.8**

    Beyond key presence, we verify that each field carries a value of the
    correct Python type so that consumers can rely on the schema.
    """

    def _assert_field_types(self, data: list, label: str = "") -> None:
        """Assert that every record in *data* has the expected field types."""
        prefix = f"[{label}] " if label else ""
        for i, record in enumerate(data):
            rec_label = f"{prefix}record #{i} (app_id={record.get('app_id', '?')})"

            assert isinstance(record["app_id"], int), (
                f"{rec_label}: 'app_id' must be int, got {type(record['app_id']).__name__}."
            )
            assert isinstance(record["title"], str), (
                f"{rec_label}: 'title' must be str, got {type(record['title']).__name__}."
            )
            assert isinstance(record["positive_ratio"], (int, float)), (
                f"{rec_label}: 'positive_ratio' must be numeric, "
                f"got {type(record['positive_ratio']).__name__}."
            )
            assert isinstance(record["price_final"], (int, float)), (
                f"{rec_label}: 'price_final' must be numeric, "
                f"got {type(record['price_final']).__name__}."
            )
            assert isinstance(record["date_release"], str), (
                f"{rec_label}: 'date_release' must be str, "
                f"got {type(record['date_release']).__name__}."
            )
            assert isinstance(record["tags"], list), (
                f"{rec_label}: 'tags' must be list, got {type(record['tags']).__name__}."
            )

    def test_filter_free_field_types(self, client):
        """filter=free: every record field has the expected type."""
        response = client.get("/games/browse?filter=free")
        data = response.get_json()["data"]
        assert len(data) > 0, "Expected at least one free game record."
        self._assert_field_types(data, label="free")

    def test_filter_top_field_types(self, client):
        """filter=top: every record field has the expected type."""
        response = client.get("/games/browse?filter=top")
        data = response.get_json()["data"]
        assert len(data) > 0, "Expected at least one top game record."
        self._assert_field_types(data, label="top")

    def test_filter_new_field_types(self, client):
        """filter=new: every record field has the expected type."""
        response = client.get("/games/browse?filter=new")
        data = response.get_json()["data"]
        assert len(data) > 0, "Expected at least one new game record."
        self._assert_field_types(data, label="new")

    def test_category_field_types(self, client):
        """category=Action: every record field has the expected type."""
        response = client.get("/games/browse?category=Action")
        data = response.get_json()["data"]
        assert len(data) > 0, "Expected at least one Action game record."
        self._assert_field_types(data, label="category")


# ---------------------------------------------------------------------------
# Property 11 — no extra keys allowed
# ---------------------------------------------------------------------------


class TestBrowseRecordNoExtraKeys:
    """Property 11 (no extra keys): records must not contain undocumented fields.

    **Validates: Requirements 23.8**

    The schema is strict: exactly six keys, no more.  This guards against
    accidental leakage of internal fields (e.g. ``_order``, ``_date``,
    ``description``, ``name``) into the API response.
    """

    def test_filter_free_no_extra_keys(self, client):
        """filter=free: no record contains keys beyond the six required ones."""
        response = client.get("/games/browse?filter=free")
        data = response.get_json()["data"]
        for i, record in enumerate(data):
            extra = set(record.keys()) - REQUIRED_RECORD_KEYS
            assert not extra, (
                f"Record #{i} (app_id={record.get('app_id', '?')}) contains "
                f"unexpected extra keys: {extra}."
            )

    def test_filter_top_no_extra_keys(self, client):
        """filter=top: no record contains keys beyond the six required ones."""
        response = client.get("/games/browse?filter=top")
        data = response.get_json()["data"]
        for i, record in enumerate(data):
            extra = set(record.keys()) - REQUIRED_RECORD_KEYS
            assert not extra, (
                f"Record #{i} (app_id={record.get('app_id', '?')}) contains "
                f"unexpected extra keys: {extra}."
            )

    def test_filter_new_no_extra_keys(self, client):
        """filter=new: no record contains keys beyond the six required ones."""
        response = client.get("/games/browse?filter=new")
        data = response.get_json()["data"]
        for i, record in enumerate(data):
            extra = set(record.keys()) - REQUIRED_RECORD_KEYS
            assert not extra, (
                f"Record #{i} (app_id={record.get('app_id', '?')}) contains "
                f"unexpected extra keys: {extra}."
            )

    def test_category_no_extra_keys(self, client):
        """category=Action: no record contains keys beyond the six required ones."""
        response = client.get("/games/browse?category=Action")
        data = response.get_json()["data"]
        for i, record in enumerate(data):
            extra = set(record.keys()) - REQUIRED_RECORD_KEYS
            assert not extra, (
                f"Record #{i} (app_id={record.get('app_id', '?')}) contains "
                f"unexpected extra keys: {extra}."
            )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 11 across all browse modes and dataset sizes
# ---------------------------------------------------------------------------


def _make_games_df(n: int) -> pd.DataFrame:
    """Return a games DataFrame with *n* rows, alternating free/paid."""
    return pd.DataFrame(
        {
            "app_id": list(range(1000, 1000 + n)),
            "title": [f"Game {i:04d}" for i in range(n)],
            "positive_ratio": [float(max(1, 100 - i % 100)) for i in range(n)],
            "price_final": [0.0 if i % 2 == 0 else float(i * 1.5 + 0.99) for i in range(n)],
            "date_release": [f"202{i % 4}-{(i % 12) + 1:02d}-01" for i in range(n)],
        }
    )


def _make_recs_df(games_df: pd.DataFrame) -> pd.DataFrame:
    """Return a minimal recommendations DataFrame covering all games."""
    app_ids = games_df["app_id"].tolist()
    return pd.DataFrame(
        {
            "user_id": [1] * len(app_ids),
            "app_id": app_ids,
            "is_recommended": [1] * len(app_ids),
        }
    )


def _make_metadata(games_df: pd.DataFrame, tag: str = "Action") -> dict:
    """Return a ``metadata_by_id`` dict tagging every game with *tag*."""
    return {
        int(row["app_id"]): {"tags": [tag], "description": ""}
        for _, row in games_df.iterrows()
    }


# Each entry: (test_id, url, dataset_size)
PARAMETRISED_CASES = [
    # filter=free
    ("free_small",     "/games/browse?filter=free",        5),
    ("free_medium",    "/games/browse?filter=free",       20),
    ("free_large",     "/games/browse?filter=free",       60),
    # filter=top
    ("top_small",      "/games/browse?filter=top",         5),
    ("top_medium",     "/games/browse?filter=top",        20),
    ("top_large",      "/games/browse?filter=top",        60),
    # filter=new
    ("new_small",      "/games/browse?filter=new",         5),
    ("new_medium",     "/games/browse?filter=new",        20),
    ("new_large",      "/games/browse?filter=new",        60),
    # category=Action
    ("cat_small",      "/games/browse?category=Action",    5),
    ("cat_medium",     "/games/browse?category=Action",   20),
    ("cat_large",      "/games/browse?category=Action",   60),
]


@pytest.mark.parametrize(
    "test_id,url,n_games",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_browse_record_completeness_parametrised(test_id: str, url: str, n_games: int):
    """Property 11 (parametrised): every browse record has exactly the six required keys.

    **Validates: Requirements 23.8**

    For each combination of browse mode and dataset size, assert:
    - HTTP 200
    - status == "success"
    - data is a non-empty list
    - every record has exactly the keys: app_id, title, positive_ratio,
      price_final, date_release, tags
    """
    games = _make_games_df(n_games)
    recs = _make_recs_df(games)
    metadata = _make_metadata(games)

    with _make_client(games, recs_df=recs, metadata=metadata) as c:
        response = c.get(url)

    assert response.status_code == 200, (
        f"[{test_id}] Expected HTTP 200 for {url!r} but got {response.status_code}. "
        f"Body: {response.get_data(as_text=True)}"
    )

    body = response.get_json()
    assert body is not None, f"[{test_id}] Response body is not valid JSON."
    assert body["status"] == "success", (
        f"[{test_id}] Expected status='success' but got '{body['status']}'."
    )

    data = body["data"]
    assert isinstance(data, list), (
        f"[{test_id}] Expected 'data' to be a list, got {type(data)}."
    )
    assert len(data) > 0, (
        f"[{test_id}] Expected at least one record for {url!r} but 'data' is empty."
    )

    # Core property: every record must have exactly the six required keys
    for i, record in enumerate(data):
        actual_keys = set(record.keys())
        assert actual_keys == REQUIRED_RECORD_KEYS, (
            f"[{test_id}] Record #{i} (app_id={record.get('app_id', '?')}) has keys "
            f"{actual_keys} but expected exactly {REQUIRED_RECORD_KEYS}. "
            f"Missing: {REQUIRED_RECORD_KEYS - actual_keys}. "
            f"Extra: {actual_keys - REQUIRED_RECORD_KEYS}."
        )
