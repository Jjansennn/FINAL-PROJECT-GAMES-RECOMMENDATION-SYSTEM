"""
Property 2: Preservation — Flask API Recommendation Behavior for Non-Buggy Inputs
==================================================================================
Validates Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8
(bugfix spec: gamehub-recommendation-bugs)

Observation-First Methodology
------------------------------
Before writing these tests, the following behaviors were observed on the
UNFIXED code using a fake dataset with 3 games [10, 20, 30]:

Observation 1 — Cold-start user (9999) with NO interactions:
  Response: {"status": "success", "data": [10, 20, 30], "message": "..."}
  history_link: NOT present
  → Top popular games returned, no history link.

Observation 2 — Cold-start user (9999) after interacting with game 10 only
  (partial interacted set — games 20 and 30 still available as candidates):
  Response data app_ids: [20, 30]  (game 10 excluded)
  history_link: "/history"
  len(data) = 2 (≤ 10)
  → Non-empty response; interacted game excluded; history_link present.

Observation 3 — Response format consistency:
  All users return {"status": "success", "data": [...], "message": "..."}.
  "data" is always a list; "message" is always a string.

Observation 4 — data items never contain app_id values from interacted set:
  After interacting with game 10, game 10 never appears in data.

These tests encode the BASELINE behavior that MUST be preserved after the fix.
They are expected to PASS on the UNFIXED code and CONTINUE TO PASS after fix.

Key design choice for preservation tests:
  - We inject only a SUBSET of game IDs into interaction_log (e.g., inject [10]
    but NOT [20, 30]) so that personal candidates still exist.
  - This is the NON-BUGGY case: the system has candidates and should return them.
  - The bug condition (all candidates interacted) is NOT triggered here.

Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Minimal fake datasets — 3 games, all popular
# ---------------------------------------------------------------------------

# Three games — same dataset as test_bug_condition_recs_empty.py.
# For preservation tests we inject only a SUBSET (e.g., [10]) so that
# candidates [20, 30] still exist → non-buggy case.
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30],
        "title": [
            "Alpha Game",
            "Beta Game",
            "Gamma Game",
        ],
        "positive_ratio": [90.0, 75.0, 55.0],
        "price_final": [9.99, 0.0, 14.99],
        "date_release": ["2020-01-01", "2021-06-15", "2022-03-10"],
    }
)

# Training-set interactions: games 10, 20, 30 are all popular.
# Cold-start users (9999+) are NOT in this training data.
FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3, 3, 4, 4, 5],
        "app_id":  [10, 20, 10, 30, 20, 30, 10, 20, 30],
        "is_recommended": [1, 1, 1, 1, 1, 1, 1, 1, 1],
    }
)

# 3×3 cosine similarity matrix aligned with FAKE_GAMES_DF rows.
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.1],  # Alpha Game
        [0.8, 1.0, 0.2],  # Beta Game
        [0.1, 0.2, 1.0],  # Gamma Game
    ]
)

ALL_GAME_IDS = [10, 20, 30]
VALID_ACTIONS = ["play", "buy"]

# A strict subset of ALL_GAME_IDS — injecting only these leaves candidates
# [20, 30] still available, so the non-buggy path is exercised.
PARTIAL_INTERACTED_IDS = [10]


# ---------------------------------------------------------------------------
# Test client factory
# ---------------------------------------------------------------------------

def _make_client():
    """Return a Flask test client with all artefacts replaced by fakes.

    SVD knows no users (all users are cold-start).
    interaction_log is reset to empty on each call.
    """
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # SVD: all users are cold-start (no known users)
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


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _get_recommendation(client, user_id: int) -> dict:
    """Call GET /recommend/user/<user_id> and return the parsed JSON body."""
    resp = client.get(f"/recommend/user/{user_id}")
    assert resp.status_code == 200, (
        f"GET /recommend/user/{user_id} returned HTTP {resp.status_code}. "
        f"Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body is not None, "Response body is not valid JSON."
    return body


def _post_interaction(client, user_id: int, app_id: int, action: str) -> None:
    """POST /interactions and assert success."""
    resp = client.post(
        "/interactions",
        json={"user_id": user_id, "app_id": app_id, "action": action},
    )
    assert resp.status_code == 200, (
        f"POST /interactions failed for user_id={user_id}, app_id={app_id}, "
        f"action={action!r}. Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body["status"] == "success"


def _rec_app_ids(body: dict) -> list:
    """Extract list of app_ids from a recommendation response body."""
    return [r["app_id"] for r in body.get("data", []) if "app_id" in r]


def _inject_partial_interactions(client, user_id: int) -> None:
    """Inject only PARTIAL_INTERACTED_IDS=[10] into interaction_log.

    This leaves games [20, 30] as available candidates — the non-buggy case.
    """
    for app_id in PARTIAL_INTERACTED_IDS:
        _post_interaction(client, user_id, app_id, "buy")


# ---------------------------------------------------------------------------
# Preservation Property 1: Non-empty data when partial interacted set
# ---------------------------------------------------------------------------

class TestNonEmptyDataWithPartialInteractedSet:
    """Validates: Requirements 3.1, 3.2

    Observed baseline: when only a subset of games is interacted with,
    recommend_user() returns non-empty data (the remaining candidates).
    This behavior must be preserved after the fix.
    """

    def test_partial_interacted_returns_non_empty_data(self):
        """Injecting only game 10 leaves games 20 and 30 as candidates.
        Response data must be non-empty."""
        user_id = 9999

        with _make_client() as client:
            _inject_partial_interactions(client, user_id)
            body = _get_recommendation(client, user_id)

        data = body.get("data", [])
        assert len(data) > 0, (
            f"Expected non-empty data when only partial interacted set [10] "
            f"is injected (candidates [20, 30] still exist), but got empty list. "
            f"Body: {body}"
        )

    def test_partial_interacted_data_excludes_interacted_game(self):
        """After interacting with game 10, game 10 must not appear in data."""
        user_id = 9998

        with _make_client() as client:
            _inject_partial_interactions(client, user_id)
            body = _get_recommendation(client, user_id)

        app_ids = _rec_app_ids(body)
        assert 10 not in app_ids, (
            f"Game 10 was interacted with but still appears in recommendations: "
            f"{app_ids}. Interacted games must be excluded (Req 3.2)."
        )

    def test_partial_interacted_data_only_contains_valid_game_ids(self):
        """All returned app_ids must be from the known game set."""
        user_id = 9997

        with _make_client() as client:
            _inject_partial_interactions(client, user_id)
            body = _get_recommendation(client, user_id)

        app_ids = _rec_app_ids(body)
        for app_id in app_ids:
            assert app_id in ALL_GAME_IDS, (
                f"Returned app_id={app_id} is not in the known game set "
                f"{ALL_GAME_IDS}. Body: {body}"
            )


# ---------------------------------------------------------------------------
# Preservation Property 2: Response format always has status/data/message
# ---------------------------------------------------------------------------

class TestResponseFormatPreservation:
    """Validates: Requirements 3.4

    Observed baseline: all responses have {"status": "success", "data": [...],
    "message": "..."} regardless of user type or interaction state.
    This must be preserved after the fix.
    """

    def test_response_has_status_field(self):
        """Response always has 'status' field equal to 'success'."""
        with _make_client() as client:
            body = _get_recommendation(client, 11111)

        assert "status" in body, f"Response missing 'status' field. Body: {body}"
        assert body["status"] == "success", (
            f"Expected status='success' but got {body['status']!r}. Body: {body}"
        )

    def test_response_has_data_field_as_list(self):
        """Response always has 'data' field as a list."""
        with _make_client() as client:
            body = _get_recommendation(client, 22222)

        assert "data" in body, f"Response missing 'data' field. Body: {body}"
        assert isinstance(body["data"], list), (
            f"'data' field must be a list, got {type(body['data']).__name__}. "
            f"Body: {body}"
        )

    def test_response_has_message_field_as_string(self):
        """Response always has 'message' field as a string."""
        with _make_client() as client:
            body = _get_recommendation(client, 33333)

        assert "message" in body, f"Response missing 'message' field. Body: {body}"
        assert isinstance(body["message"], str), (
            f"'message' field must be a string, got {type(body['message']).__name__}. "
            f"Body: {body}"
        )

    def test_response_format_with_partial_interactions(self):
        """Response format is preserved even when user has partial interactions."""
        user_id = 44444

        with _make_client() as client:
            _inject_partial_interactions(client, user_id)
            body = _get_recommendation(client, user_id)

        assert body.get("status") == "success", (
            f"Expected status='success' with partial interactions, "
            f"got {body.get('status')!r}. Body: {body}"
        )
        assert "data" in body and isinstance(body["data"], list), (
            f"'data' must be a list. Body: {body}"
        )
        assert "message" in body and isinstance(body["message"], str), (
            f"'message' must be a string. Body: {body}"
        )


# ---------------------------------------------------------------------------
# Preservation Property 3: len(data) <= 10 and no interacted app_ids in data
# ---------------------------------------------------------------------------

@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_partial_interacted_set_returns_bounded_non_interacted_data(user_id):
    """**Validates: Requirements 3.2, 3.3**

    Property: For all user_ids where personal candidates still exist
    (interacted set is a strict subset of all games — we inject only [10]
    leaving [20, 30] as candidates), recommend_user() returns:
      - len(data) <= 10
      - all returned app_id values NOT in the interacted set [10]

    This is the preservation property for the non-buggy case.
    It must PASS on unfixed code and continue to PASS after the fix.
    """
    with _make_client() as client:
        # Inject only game 10 — strict subset, candidates [20, 30] still exist
        _inject_partial_interactions(client, user_id)
        body = _get_recommendation(client, user_id)

    assert body.get("status") == "success", (
        f"Expected status='success' for user {user_id} with partial interactions, "
        f"got {body.get('status')!r}. Body: {body}"
    )

    data = body.get("data", [])
    assert isinstance(data, list), (
        f"'data' must be a list for user {user_id}. Body: {body}"
    )

    # Preservation: len(data) <= 10
    assert len(data) <= 10, (
        f"User {user_id} received {len(data)} recommendations but maximum is 10. "
        f"App IDs: {_rec_app_ids(body)}"
    )

    # Preservation: no interacted app_ids in data
    returned_ids = _rec_app_ids(body)
    for app_id in returned_ids:
        assert app_id not in PARTIAL_INTERACTED_IDS, (
            f"User {user_id} interacted with app_id={app_id} (interacted set: "
            f"{PARTIAL_INTERACTED_IDS}) but it still appears in recommendations: "
            f"{returned_ids}. Interacted games must be excluded (Req 3.2)."
        )


# ---------------------------------------------------------------------------
# Preservation Property 4: Response format always has status/data/message
# ---------------------------------------------------------------------------

@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_response_format_always_has_required_keys(user_id):
    """**Validates: Requirements 3.4**

    Property: For any user_id, the response always has the required keys
    {"status": "success", "data": [...], "message": "..."}.
    This format must be preserved after the fix.
    """
    with _make_client() as client:
        body = _get_recommendation(client, user_id)

    assert body.get("status") == "success", (
        f"Expected status='success' for user {user_id} but got "
        f"{body.get('status')!r}. Body: {body}"
    )
    assert "data" in body, (
        f"Response for user {user_id} missing 'data' field. Body: {body}"
    )
    assert isinstance(body["data"], list), (
        f"'data' field for user {user_id} must be a list, "
        f"got {type(body['data']).__name__}."
    )
    assert "message" in body, (
        f"Response for user {user_id} missing 'message' field. Body: {body}"
    )
    assert isinstance(body["message"], str), (
        f"'message' field for user {user_id} must be a string."
    )
    assert len(body["data"]) <= 10, (
        f"User {user_id} received {len(body['data'])} recommendations "
        f"but maximum is 10 (Req 3.4)."
    )
