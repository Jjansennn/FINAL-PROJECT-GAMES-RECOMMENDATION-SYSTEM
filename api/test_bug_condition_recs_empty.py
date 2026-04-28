"""
Property 1: Bug Condition — Empty Recommendations When All Candidates Interacted
=================================================================================
Validates Requirements 1.3, 2.3, 2.4 (bugfix spec: gamehub-recommendation-bugs)

This test encodes the EXPECTED (correct) behavior of recommend_user.
On UNFIXED code it is expected to FAIL — the failure is the counterexample that
proves Bug 2 exists.

Bug Summary (Bug 2)
-------------------
GET /recommend/user/<user_id> in api/app.py returns an empty ``data`` list
when all game IDs in the dataset have been injected into ``interaction_log``
for that user.  The system has no fallback mechanism: once every candidate
game has been interacted with, the recommendation engine returns
``{"data": []}`` instead of falling back to popular games that the user
has not yet interacted with.

The bug is triggered when:
  - The user is a cold-start user (not in SVD training data)
  - All popular game IDs have been injected into interaction_log
  - The cold-start path filters out all popular games (they are all interacted)
  - The content-based path also finds no candidates (all games interacted)
  - Result: data = []

Expected Behavior (after fix)
------------------------------
Even when all personal recommendation candidates have been interacted with,
the system SHALL return at least one recommendation (popular fallback games
that the user has not interacted with).

Counterexample documented
--------------------------
recommend_user(999) returns {"data": []} when all popular game IDs are
injected into interaction_log for user 999 before calling the endpoint.
Specifically: with POPULAR_GAME_IDS = [10, 20, 30] and ALL_GAME_IDS = [10, 20, 30]
(a dataset where popular games = all games), injecting [10, 20, 30] into
interaction_log causes recommend_user(999) to return {"data": []}.

Validates: Requirements 1.3, 2.3, 2.4
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Minimal fake datasets
# ---------------------------------------------------------------------------

# Three games — ALL of them are popular (all appear in FAKE_RECS_DF).
# This means injecting all popular game IDs exhausts ALL candidates.
# There are no non-popular fallback candidates in this dataset.
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30],
        "title": [
            "Alpha Game",   # popular
            "Beta Game",    # popular
            "Gamma Game",   # popular
        ],
        "positive_ratio": [90.0, 75.0, 55.0],
        "price_final": [9.99, 0.0, 14.99],
        "date_release": ["2020-01-01", "2021-06-15", "2022-03-10"],
    }
)

# Training-set interactions: games 10, 20, 30 are all popular.
# User 9999 is NOT in this training data (cold-start user).
FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3, 3, 4, 4, 5],
        "app_id":  [10, 20, 10, 30, 20, 30, 10, 20, 30],
        "is_recommended": [1, 1, 1, 1, 1, 1, 1, 1, 1],
    }
)

# Popular game IDs (those that appear most in FAKE_RECS_DF with is_recommended=1)
# _recommend_cold_start() will return [10, 20, 30] for this dataset.
# These are also ALL the game IDs in the dataset.
POPULAR_GAME_IDS = [10, 20, 30]

# 3x3 cosine similarity matrix aligned with FAKE_GAMES_DF rows.
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.1],  # Alpha Game
        [0.8, 1.0, 0.2],  # Beta Game
        [0.1, 0.2, 1.0],  # Gamma Game
    ]
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_client():
    """Return a Flask test client with all artefacts replaced by fakes.

    The interaction_log is reset to an empty list on each call so that
    tests do not bleed state into one another.
    """
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models — SVD knows no users (all users are cold-start)
    svd = MagicMock()
    trainset = MagicMock()

    def to_inner_uid(uid):
        raise ValueError(f"User {uid} is not part of the trainset.")

    trainset.to_inner_uid.side_effect = to_inner_uid
    svd.trainset = trainset
    app_module.models["svd"] = svd
    app_module.models["cosine_sim"] = FAKE_COSINE_SIM
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    app_module.games_df = FAKE_GAMES_DF.copy()
    app_module.recommendations_df = FAKE_RECS_DF.copy()
    app_module.metadata_by_id = {}

    app_module.interaction_log.clear()

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def _inject_all_popular_interactions(client, user_id: int) -> None:
    """Inject all popular game IDs into interaction_log for user_id.

    Since POPULAR_GAME_IDS == ALL game IDs in the dataset, this exhausts
    all possible recommendation candidates for the user.
    """
    for app_id in POPULAR_GAME_IDS:
        resp = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": "buy"},
        )
        assert resp.status_code == 200, (
            f"POST /interactions failed for user_id={user_id}, app_id={app_id}. "
            f"Body: {resp.get_data(as_text=True)}"
        )


# ---------------------------------------------------------------------------
# Bug Condition Exploration Test — Bug 2
# ---------------------------------------------------------------------------


@given(st.integers(min_value=1, max_value=9999))
@settings(
    max_examples=20,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
    deadline=None,
)
def test_recommendations_not_empty_when_all_popular_interacted(user_id):
    """Bug 2: recommend_user() must return non-empty data even when all popular
    game IDs have been injected into interaction_log for that user.

    On UNFIXED code: returns {"data": []} — this test FAILS (confirms Bug 2).
    After fix: returns popular fallback games — this test PASSES.

    Counterexample: recommend_user(999) returns {"data": []} when all
    popular game IDs [10, 20, 30] are injected into interaction_log for
    user 999 before calling the endpoint. In this dataset, popular games
    are ALL the games, so there are no non-interacted candidates left.

    Validates: Requirements 1.3, 2.3, 2.4
    """
    with _make_client() as client:
        # Inject all popular game IDs into interaction_log for this user.
        # Since popular games = all games in this dataset, this exhausts
        # all recommendation candidates.
        _inject_all_popular_interactions(client, user_id)

        # Call recommend_user() — on unfixed code this returns {"data": []}
        resp = client.get(f"/recommend/user/{user_id}")

        assert resp.status_code == 200, (
            f"GET /recommend/user/{user_id} returned HTTP {resp.status_code}. "
            f"Body: {resp.get_data(as_text=True)}"
        )

        body = resp.get_json()
        assert body is not None, "Response body is not valid JSON."
        assert body["status"] == "success", (
            f"Expected status=success but got {body.get('status')}. Body: {body}"
        )

        data = body.get("data", [])
        assert isinstance(data, list), (
            f"Expected 'data' to be a list, got {type(data)}."
        )

        # This assertion FAILS on unfixed code (returns [])
        # It confirms Bug 2 exists: no fallback mechanism when all candidates interacted
        assert len(data) > 0, (
            f"BUG 2 CONFIRMED: recommend_user({user_id}) returned empty data "
            f"after all popular game IDs {POPULAR_GAME_IDS} were injected into "
            f"interaction_log. The system has no fallback mechanism. "
            f"Response: {body}"
        )
