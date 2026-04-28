"""
Property 8: Browse Results Bounded at 40
=========================================
Validates Requirements 23.1, 23.2, 23.3, 23.4:

    GET /games/browse?filter=free|top|new and
    GET /games/browse?category=<tag>
    must never return more than 40 records in ``data``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ response from /games/browse : len(response["data"]) <= 40

This is verified in three ways:

1. A direct test with a dataset of exactly 40 games — the boundary value.
2. A direct test with a dataset of 60 games — well above the cap.
3. A parametrised sweep over all valid filters (free, top, new) and at
   least one valid category, confirming the invariant holds for each.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_BROWSE_RESULTS = 40
VALID_FILTERS = ("free", "top", "new")

# ---------------------------------------------------------------------------
# Helpers to build fake datasets
# ---------------------------------------------------------------------------


def _make_games_df(n: int, all_free: bool = False) -> pd.DataFrame:
    """Return a games DataFrame with *n* rows.

    If *all_free* is True every game has ``price_final == 0``, which ensures
    the ``free`` filter always returns results regardless of dataset size.
    Otherwise half the games are free and half are paid.
    """
    rows = []
    for i in range(n):
        price = 0.0 if (all_free or i % 2 == 0) else float(i * 1.5 + 0.99)
        rows.append(
            {
                "app_id": 1000 + i,
                "title": f"Game {i:04d}",
                "positive_ratio": float(max(1, 100 - i % 100)),
                "price_final": price,
                "date_release": f"202{i % 4}-{(i % 12) + 1:02d}-01",
            }
        )
    return pd.DataFrame(rows)


def _make_recs_df(games_df: pd.DataFrame) -> pd.DataFrame:
    """Return a minimal recommendations DataFrame covering all games in *games_df*."""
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


# ---------------------------------------------------------------------------
# Client factory
# ---------------------------------------------------------------------------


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
        The recommendations dataset to inject.  Defaults to one row per game.
    metadata:
        The ``metadata_by_id`` dict to inject.  Defaults to every game tagged
        with "Action".
    """
    if recs_df is None:
        recs_df = _make_recs_df(games_df)
    if metadata is None:
        metadata = _make_metadata(games_df)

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
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client_40():
    """Flask test client backed by exactly 40 games (boundary value)."""
    games = _make_games_df(40, all_free=True)
    with _make_client(games) as c:
        yield c


@pytest.fixture()
def client_60():
    """Flask test client backed by 60 games (above the cap)."""
    games = _make_games_df(60, all_free=True)
    with _make_client(games) as c:
        yield c


# ---------------------------------------------------------------------------
# Shared assertion helper
# ---------------------------------------------------------------------------


def assert_bounded(response, *, url: str, label: str = "") -> list:
    """Assert the response is successful and ``len(data) <= 40``.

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
    assert len(data) <= MAX_BROWSE_RESULTS, (
        f"{prefix}Browse endpoint {url!r} returned {len(data)} records, "
        f"which exceeds the maximum of {MAX_BROWSE_RESULTS}."
    )
    return data


# ---------------------------------------------------------------------------
# Property 8 — boundary value tests (exactly 40 games in dataset)
# ---------------------------------------------------------------------------


class TestBrowseResultsBoundedAt40_BoundaryValue:
    """Property 8 at the boundary: dataset has exactly 40 games.

    The response must contain at most 40 records for every filter and
    for a category query.  With exactly 40 matching games the response
    should contain exactly 40 records (no truncation needed, but still
    within the cap).
    """

    def test_filter_free_boundary(self, client_40):
        """filter=free with 40 free games → len(data) <= 40."""
        resp = client_40.get("/games/browse?filter=free")
        data = assert_bounded(resp, url="/games/browse?filter=free", label="free/40")
        assert len(data) == 40, (
            f"Expected exactly 40 records at the boundary but got {len(data)}."
        )

    def test_filter_top_boundary(self, client_40):
        """filter=top with 40 games → len(data) <= 40."""
        resp = client_40.get("/games/browse?filter=top")
        assert_bounded(resp, url="/games/browse?filter=top", label="top/40")

    def test_filter_new_boundary(self, client_40):
        """filter=new with 40 games → len(data) <= 40."""
        resp = client_40.get("/games/browse?filter=new")
        assert_bounded(resp, url="/games/browse?filter=new", label="new/40")

    def test_category_boundary(self, client_40):
        """category=Action with 40 tagged games → len(data) <= 40."""
        resp = client_40.get("/games/browse?category=Action")
        assert_bounded(resp, url="/games/browse?category=Action", label="category/40")


# ---------------------------------------------------------------------------
# Property 8 — above-cap tests (60 games in dataset)
# ---------------------------------------------------------------------------


class TestBrowseResultsBoundedAt40_AboveCap:
    """Property 8 above the cap: dataset has 60 games.

    The response must be capped at 40 records regardless of how many
    matching games exist in the dataset.
    """

    def test_filter_free_capped(self, client_60):
        """filter=free with 60 free games → len(data) <= 40."""
        resp = client_60.get("/games/browse?filter=free")
        data = assert_bounded(resp, url="/games/browse?filter=free", label="free/60")
        assert len(data) == MAX_BROWSE_RESULTS, (
            f"Expected exactly {MAX_BROWSE_RESULTS} records when dataset exceeds cap "
            f"but got {len(data)}."
        )

    def test_filter_top_capped(self, client_60):
        """filter=top with 60 games → len(data) <= 40."""
        resp = client_60.get("/games/browse?filter=top")
        data = assert_bounded(resp, url="/games/browse?filter=top", label="top/60")
        assert len(data) == MAX_BROWSE_RESULTS, (
            f"Expected exactly {MAX_BROWSE_RESULTS} records when dataset exceeds cap "
            f"but got {len(data)}."
        )

    def test_filter_new_capped(self, client_60):
        """filter=new with 60 games → len(data) <= 40."""
        resp = client_60.get("/games/browse?filter=new")
        data = assert_bounded(resp, url="/games/browse?filter=new", label="new/60")
        assert len(data) == MAX_BROWSE_RESULTS, (
            f"Expected exactly {MAX_BROWSE_RESULTS} records when dataset exceeds cap "
            f"but got {len(data)}."
        )

    def test_category_capped(self, client_60):
        """category=Action with 60 tagged games → len(data) <= 40."""
        resp = client_60.get("/games/browse?category=Action")
        data = assert_bounded(resp, url="/games/browse?category=Action", label="category/60")
        assert len(data) == MAX_BROWSE_RESULTS, (
            f"Expected exactly {MAX_BROWSE_RESULTS} records when dataset exceeds cap "
            f"but got {len(data)}."
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 8 across all valid filters + one category
# ---------------------------------------------------------------------------

# Each entry: (test_id, url, dataset_size)
# We test both a small dataset (below cap) and a large one (above cap).
PARAMETRISED_CASES = [
    # --- filter=free ---
    ("free_small",    "/games/browse?filter=free",        10),
    ("free_at_cap",   "/games/browse?filter=free",        40),
    ("free_above_cap","/games/browse?filter=free",        60),
    ("free_large",    "/games/browse?filter=free",       100),
    # --- filter=top ---
    ("top_small",     "/games/browse?filter=top",         10),
    ("top_at_cap",    "/games/browse?filter=top",         40),
    ("top_above_cap", "/games/browse?filter=top",         60),
    ("top_large",     "/games/browse?filter=top",        100),
    # --- filter=new ---
    ("new_small",     "/games/browse?filter=new",         10),
    ("new_at_cap",    "/games/browse?filter=new",         40),
    ("new_above_cap", "/games/browse?filter=new",         60),
    ("new_large",     "/games/browse?filter=new",        100),
    # --- category=Action ---
    ("cat_small",     "/games/browse?category=Action",    10),
    ("cat_at_cap",    "/games/browse?category=Action",    40),
    ("cat_above_cap", "/games/browse?category=Action",    60),
    ("cat_large",     "/games/browse?category=Action",   100),
]


@pytest.mark.parametrize(
    "test_id,url,n_games",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_browse_results_bounded_parametrised(test_id: str, url: str, n_games: int):
    """Property 8 (parametrised): browse never returns more than 40 records.

    **Validates: Requirements 23.1, 23.2, 23.3, 23.4**

    For each combination of endpoint URL and dataset size, assert:
    - HTTP 200
    - status == "success"
    - len(data) <= 40
    """
    games = _make_games_df(n_games, all_free=True)
    with _make_client(games) as c:
        response = c.get(url)

    assert_bounded(response, url=url, label=test_id)
