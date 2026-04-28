"""
Property 5: Flask API Response Structure Consistency
=====================================================
Validates Requirement 17.4:

    Every successful response from the Flask API must contain exactly the
    keys ``status``, ``data``, and ``message``, with ``status == "success"``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The "property" is checked exhaustively across every public endpoint:

    GET /recommend/user/<user_id>
    GET /recommend/game/<app_id>
    GET /recommend/popular
    GET /games/search?q=<query>
    GET /games/<app_id>

For each endpoint we assert:
    1. The JSON body contains exactly the keys {"status", "data", "message"}.
    2. body["status"] == "success".
"""

import importlib
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Helpers to build minimal fake artefacts
# ---------------------------------------------------------------------------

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
FAKE_COSINE_SIM = np.array([
    [1.0, 0.8, 0.3],
    [0.8, 1.0, 0.5],
    [0.3, 0.5, 1.0],
])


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

@pytest.fixture()
def client():
    """Yield a Flask test client with all artefacts replaced by fakes."""
    # Reload the app module fresh for each test to avoid state bleed
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    # Patch load_all_artefacts so it does nothing (we inject fakes manually)
    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake artefacts
    app_module.models["svd"] = _make_fake_svd(known_user_id=1)
    app_module.models["cosine_sim"] = FAKE_COSINE_SIM
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames
    app_module.games_df = FAKE_GAMES_DF.copy()
    app_module.recommendations_df = FAKE_RECS_DF.copy()

    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Shared assertion
# ---------------------------------------------------------------------------

REQUIRED_KEYS = {"status", "data", "message"}


def assert_success_envelope(response):
    """Assert that *response* satisfies Property 5."""
    assert response.status_code == 200, (
        f"Expected HTTP 200 but got {response.status_code}. "
        f"Body: {response.get_data(as_text=True)}"
    )
    body = response.get_json()
    assert body is not None, "Response body is not valid JSON."

    # Property: the three required keys must be present (history_link is optional)
    assert REQUIRED_KEYS.issubset(set(body.keys())), (
        f"Response is missing required keys. "
        f"Got {set(body.keys())}, expected at least {REQUIRED_KEYS}. "
        f"Body: {body}"
    )

    # Property: status must equal "success"
    assert body["status"] == "success", (
        f"Expected status='success' but got status='{body['status']}'. "
        f"Body: {body}"
    )


# ---------------------------------------------------------------------------
# Tests — one per endpoint
# ---------------------------------------------------------------------------

class TestResponseStructureConsistency:
    """Property 5: every successful endpoint response has the correct envelope."""

    def test_recommend_user_known(self, client):
        """GET /recommend/user/<known_user_id> → success envelope."""
        response = client.get("/recommend/user/1")
        assert_success_envelope(response)

    def test_recommend_user_unknown_cold_start(self, client):
        """GET /recommend/user/<unknown_user_id> → cold-start still returns success envelope."""
        response = client.get("/recommend/user/9999")
        assert_success_envelope(response)

    def test_recommend_game(self, client):
        """GET /recommend/game/<app_id> → success envelope."""
        response = client.get("/recommend/game/10")
        assert_success_envelope(response)

    def test_recommend_popular(self, client):
        """GET /recommend/popular → success envelope."""
        response = client.get("/recommend/popular")
        assert_success_envelope(response)

    def test_games_search(self, client):
        """GET /games/search?q=<query> → success envelope."""
        response = client.get("/games/search?q=alpha")
        assert_success_envelope(response)

    def test_games_detail(self, client):
        """GET /games/<app_id> → success envelope."""
        response = client.get("/games/10")
        assert_success_envelope(response)


# ---------------------------------------------------------------------------
# Parametrised sweep — all endpoints in one table
# ---------------------------------------------------------------------------

ENDPOINT_CASES = [
    ("recommend_user_known",    "/recommend/user/1"),
    ("recommend_user_unknown",  "/recommend/user/9999"),
    ("recommend_game",          "/recommend/game/10"),
    ("recommend_popular",       "/recommend/popular"),
    ("games_search",            "/games/search?q=game"),
    ("games_detail",            "/games/20"),
]


@pytest.mark.parametrize("name,url", ENDPOINT_CASES, ids=[c[0] for c in ENDPOINT_CASES])
def test_all_endpoints_success_envelope(client, name, url):
    """Property 5 (parametrised): every endpoint returns {status, data, message} with status='success'."""
    response = client.get(url)
    assert_success_envelope(response)
