"""
Property 7: Browse Free Filter Returns Only Free Games
======================================================
Validates Requirement 23.1:

    GET /games/browse?filter=free must return only games whose
    ``price_final`` equals 0.  No paid game may appear in the response.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ record ∈ response["data"] : record["price_final"] == 0

This is verified in two ways:

1. A direct unit test against the canonical FAKE_GAMES_DF (3 rows: one
   free game, two paid games).

2. A parametrised sweep over several synthetic DataFrames with different
   mixes of free and paid games, confirming the invariant holds regardless
   of the dataset composition.
"""

import importlib
import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Helpers to build minimal fake artefacts
# ---------------------------------------------------------------------------

# Canonical fake dataset — mirrors the one in test_response_structure.py:
#   app_id 10 → paid ($9.99)
#   app_id 20 → free ($0.00)
#   app_id 30 → paid ($14.99)
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30],
        "title": ["Alpha Game", "Beta Game", "Gamma Game"],
        "positive_ratio": [90.0, 75.0, 55.0],
        "price_final": [9.99, 0.0, 14.99],
        "date_release": ["2020-01-01", "2021-06-15", "2022-03-10"],
    }
)

FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3],
        "app_id": [10, 20, 20, 30, 10],
        "is_recommended": [1, 1, 0, 1, 1],
    }
)

# A 3×3 cosine similarity matrix aligned with FAKE_GAMES_DF rows
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.3],
        [0.8, 1.0, 0.5],
        [0.3, 0.5, 1.0],
    ]
)


def _make_fake_svd(known_user_id: int = 1):
    """Return a mock Surprise SVD object that knows about *known_user_id*."""
    svd = MagicMock()
    trainset = MagicMock()

    def to_inner_uid(uid):
        if uid == known_user_id:
            return 0
        raise ValueError(f"User {uid} is not part of the trainset.")

    trainset.to_inner_uid.side_effect = to_inner_uid
    svd.trainset = trainset

    def predict(uid, iid):
        pred = MagicMock()
        pred.est = 0.7
        return pred

    svd.predict.side_effect = predict
    return svd


# ---------------------------------------------------------------------------
# Fixture: patched Flask test client
# ---------------------------------------------------------------------------

def _make_client(games_df: pd.DataFrame):
    """Return a Flask test client with *games_df* injected as the games dataset.

    This helper is used both by the ``client`` fixture and by the parametrised
    tests so that each test can supply its own DataFrame.
    """
    # Reload the app module fresh to avoid state bleed between tests
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models
    app_module.models["svd"] = _make_fake_svd(known_user_id=1)
    app_module.models["cosine_sim"] = FAKE_COSINE_SIM
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames
    app_module.games_df = games_df.copy()
    app_module.recommendations_df = FAKE_RECS_DF.copy()

    # Empty metadata — browse records will have tags=[]
    app_module.metadata_by_id = {}

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


@pytest.fixture()
def client():
    """Yield a Flask test client backed by the canonical FAKE_GAMES_DF."""
    with _make_client(FAKE_GAMES_DF) as c:
        yield c


# ---------------------------------------------------------------------------
# Property 7 — core test
# ---------------------------------------------------------------------------

class TestBrowseFreeFilterReturnsOnlyFreeGames:
    """Property 7: GET /games/browse?filter=free returns only free games.

    **Validates: Requirements 23.1**
    """

    def test_browse_free_filter_returns_only_free_games(self, client):
        """Every record in the response must have price_final == 0."""
        response = client.get("/games/browse?filter=free")

        # 1. HTTP 200
        assert response.status_code == 200, (
            f"Expected HTTP 200 but got {response.status_code}. "
            f"Body: {response.get_data(as_text=True)}"
        )

        body = response.get_json()
        assert body is not None, "Response body is not valid JSON."

        # 2. Envelope status
        assert body["status"] == "success", (
            f"Expected status='success' but got '{body['status']}'. Body: {body}"
        )

        # 3. data is a non-empty list (FAKE_GAMES_DF has exactly one free game)
        data = body["data"]
        assert isinstance(data, list), f"Expected 'data' to be a list, got {type(data)}."
        assert len(data) > 0, (
            "Expected at least one free game in the response, but 'data' is empty."
        )

        # 4. Core property: every returned record has price_final == 0
        for record in data:
            assert record["price_final"] == 0, (
                f"Found a non-free game in the free-filter response: {record}"
            )

    def test_browse_free_filter_excludes_paid_games(self, client):
        """Paid games (price_final > 0) must not appear in the free-filter response."""
        response = client.get("/games/browse?filter=free")
        body = response.get_json()

        paid_in_response = [
            r for r in body["data"] if r["price_final"] != 0
        ]
        assert paid_in_response == [], (
            f"Paid games appeared in free-filter response: {paid_in_response}"
        )

    def test_browse_free_filter_response_envelope(self, client):
        """Response must contain exactly the keys: status, data, message."""
        response = client.get("/games/browse?filter=free")
        body = response.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response keys: {set(body.keys())}"
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 7 across varied dataset compositions
# ---------------------------------------------------------------------------

def _make_df(rows):
    """Build a games DataFrame from a list of (app_id, title, ratio, price) tuples."""
    return pd.DataFrame(
        {
            "app_id": [r[0] for r in rows],
            "title": [r[1] for r in rows],
            "positive_ratio": [r[2] for r in rows],
            "price_final": [r[3] for r in rows],
            "date_release": ["2020-01-01"] * len(rows),
        }
    )


# Each entry is (test_id, DataFrame).  Every DataFrame must contain at least
# one free game so the response is non-empty.
PARAMETRISED_DATASETS = [
    (
        "all_free",
        _make_df(
            [
                (1, "Free A", 95.0, 0.0),
                (2, "Free B", 80.0, 0.0),
                (3, "Free C", 60.0, 0.0),
            ]
        ),
    ),
    (
        "one_free_many_paid",
        _make_df(
            [
                (10, "Paid X", 88.0, 4.99),
                (11, "Paid Y", 72.0, 9.99),
                (12, "Free Z", 65.0, 0.0),
                (13, "Paid W", 50.0, 19.99),
            ]
        ),
    ),
    (
        "equal_mix",
        _make_df(
            [
                (20, "Free 1", 91.0, 0.0),
                (21, "Paid 1", 85.0, 2.99),
                (22, "Free 2", 78.0, 0.0),
                (23, "Paid 2", 70.0, 14.99),
            ]
        ),
    ),
    (
        "many_free_one_paid",
        _make_df(
            [
                (30, "Free Alpha", 99.0, 0.0),
                (31, "Free Beta", 97.0, 0.0),
                (32, "Free Gamma", 95.0, 0.0),
                (33, "Paid Delta", 93.0, 0.99),
            ]
        ),
    ),
    (
        "large_mixed_dataset",
        _make_df(
            [
                (100 + i, f"Game {i}", float(90 - i), 0.0 if i % 3 == 0 else float(i * 1.5))
                for i in range(15)
            ]
        ),
    ),
    (
        "free_games_with_zero_ratio",
        _make_df(
            [
                (200, "Zero Ratio Free", 0.0, 0.0),
                (201, "Normal Free", 75.0, 0.0),
                (202, "Paid Game", 80.0, 5.99),
            ]
        ),
    ),
    (
        "single_free_game",
        _make_df(
            [
                (300, "Only Free Game", 88.0, 0.0),
                (301, "Paid A", 92.0, 9.99),
                (302, "Paid B", 85.0, 14.99),
            ]
        ),
    ),
]


@pytest.mark.parametrize(
    "dataset_id,games_df",
    PARAMETRISED_DATASETS,
    ids=[d[0] for d in PARAMETRISED_DATASETS],
)
def test_browse_free_filter_property_across_datasets(dataset_id, games_df):
    """Property 7 (parametrised): free filter returns only free games for varied datasets.

    **Validates: Requirements 23.1**

    For each dataset composition, assert:
    - HTTP 200
    - status == "success"
    - data is a non-empty list (each dataset has at least one free game)
    - every record has price_final == 0
    """
    with _make_client(games_df) as c:
        response = c.get("/games/browse?filter=free")

    assert response.status_code == 200, (
        f"[{dataset_id}] Expected HTTP 200 but got {response.status_code}. "
        f"Body: {response.get_data(as_text=True)}"
    )

    body = response.get_json()
    assert body is not None, f"[{dataset_id}] Response body is not valid JSON."
    assert body["status"] == "success", (
        f"[{dataset_id}] Expected status='success' but got '{body['status']}'."
    )

    data = body["data"]
    assert isinstance(data, list), (
        f"[{dataset_id}] Expected 'data' to be a list, got {type(data)}."
    )
    assert len(data) > 0, (
        f"[{dataset_id}] Expected at least one free game but 'data' is empty."
    )

    # Core property: every record must be free
    for record in data:
        assert record["price_final"] == 0, (
            f"[{dataset_id}] Non-free game in free-filter response: {record}"
        )
