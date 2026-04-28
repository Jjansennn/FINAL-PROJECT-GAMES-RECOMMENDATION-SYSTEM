"""
Property 2: Preservation — User Tanpa Interaksi Tetap Mendapat Cold-Start
==========================================================================
Validates Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6
(bugfix spec: recommendation-not-updating)

Observation-First Methodology
------------------------------
Before writing these tests, the following behaviors were observed on the
UNFIXED code:

Observation 1 — Cold-start user (9999) with NO interactions:
  Response: {"status": "success", "data": [10, 20, 30], "message": "..."}
  history_link: NOT present
  → Top popular games returned, no history link.

Observation 2 — User (9999) after interacting with game 10:
  Response data app_ids: [20, 30]  (game 10 excluded)
  history_link: "/history"
  → Interacted game is excluded; history_link appears.

Observation 3 — Known user (1) with training interactions, no new interactions:
  Response: {"status": "success", "data": [40, 50, 60, 30], ...}
  history_link: "/history"
  → Hybrid recs returned; history_link present because of training interactions.

Observation 4 — Response format consistency:
  All users return {"status": "success", "data": [...], "message": "..."}.

Observation 5 — history_link behavior:
  Absent when user has no interactions; present ("/history") when user has
  at least one interaction.

These tests encode the BASELINE behavior that MUST be preserved after the fix.
They are expected to PASS on the UNFIXED code and CONTINUE TO PASS after fix.

Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Minimal fake datasets (shared with test_bug_condition_anchor.py)
# ---------------------------------------------------------------------------

FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40, 50, 60],
        "title": [
            "Alpha Game",    # index 0 — games_df.iloc[0], buggy anchor
            "Beta Game",
            "Gamma Game",
            "Delta Game",
            "Epsilon Game",
            "Zeta Game",
        ],
        "positive_ratio": [90.0, 75.0, 55.0, 80.0, 65.0, 70.0],
        "price_final": [9.99, 0.0, 14.99, 4.99, 0.0, 7.99],
        "date_release": [
            "2020-01-01",
            "2021-06-15",
            "2022-03-10",
            "2019-11-20",
            "2023-07-04",
            "2018-05-12",
        ],
    }
)

# Training-set interactions:
#   user 1 (KNOWN_USER_ID) has interacted with games 10 and 20.
#   user 5 (KNOWN_USER_ID_2) is known to SVD but has NO training interactions.
#   user 9999+ are NOT in SVD training data → cold-start.
FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3],
        "app_id": [10, 20, 20, 30, 10],
        "is_recommended": [1, 1, 0, 1, 1],
    }
)

# 6×6 cosine similarity matrix aligned with FAKE_GAMES_DF rows.
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.1, 0.6, 0.4, 0.3],  # Alpha Game (index 0)
        [0.8, 1.0, 0.2, 0.7, 0.2, 0.5],  # Beta Game
        [0.1, 0.2, 1.0, 0.3, 0.9, 0.7],  # Gamma Game
        [0.6, 0.7, 0.3, 1.0, 0.3, 0.4],  # Delta Game
        [0.4, 0.2, 0.9, 0.3, 1.0, 0.6],  # Epsilon Game
        [0.3, 0.5, 0.7, 0.4, 0.6, 1.0],  # Zeta Game
    ]
)

# Popular games as observed: top by recommendation count in FAKE_RECS_DF
# is_recommended=1: game 10 (×2), game 20 (×1), game 30 (×1)
# Sorted by count desc: [10, 20, 30] (ties broken by groupby order)
OBSERVED_POPULAR_IDS = {10, 20, 30}

KNOWN_USER_ID = 1    # has training interactions with games 10 and 20
KNOWN_USER_ID_2 = 5  # known to SVD but NO training interactions
VALID_ACTIONS = ["play", "buy"]
ALL_APP_IDS = [10, 20, 30, 40, 50, 60]


# ---------------------------------------------------------------------------
# Test client factory
# ---------------------------------------------------------------------------

def _make_fake_svd(known_user_ids=None):
    if known_user_ids is None:
        known_user_ids = [KNOWN_USER_ID, KNOWN_USER_ID_2]
    svd = MagicMock()
    trainset = MagicMock()

    def to_inner_uid(uid):
        if uid in known_user_ids:
            return known_user_ids.index(uid)
        raise ValueError(f"User {uid} is not part of the trainset.")

    trainset.to_inner_uid.side_effect = to_inner_uid
    svd.trainset = trainset

    def predict(uid, iid):
        pred = MagicMock()
        pred.est = 0.5  # uniform collab scores → content-driven ordering
        return pred

    svd.predict.side_effect = predict
    return svd


def _make_client():
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    app_module.models["svd"] = _make_fake_svd()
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

def _get_recommendation(client, user_id):
    """Call GET /recommend/user/<user_id> and return the parsed JSON body."""
    resp = client.get(f"/recommend/user/{user_id}")
    assert resp.status_code == 200, (
        f"GET /recommend/user/{user_id} returned HTTP {resp.status_code}. "
        f"Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body is not None, "Response body is not valid JSON."
    return body


def _post_interaction(client, user_id, app_id, action):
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


def _rec_app_ids(body):
    """Extract list of app_ids from a recommendation response body."""
    return [r["app_id"] for r in body.get("data", []) if "app_id" in r]


# ---------------------------------------------------------------------------
# Property 2a: User without any interactions gets top popular games (Req 3.1)
# ---------------------------------------------------------------------------

class TestColdStartUserGetsPopularGames:
    """Validates: Requirement 3.1

    Observed baseline: cold-start user with no interactions receives
    top popular games [10, 20, 30] from FAKE_RECS_DF.
    This behavior must be preserved after the fix.
    """

    def test_brand_new_user_gets_popular_games(self):
        """A user who has never interacted gets top popular games."""
        with _make_client() as client:
            body = _get_recommendation(client, 99999)

        recs = _rec_app_ids(body)
        assert len(recs) > 0, (
            "Expected popular games for a brand-new user, but got empty list."
        )
        assert set(recs).issubset(set(ALL_APP_IDS)), (
            f"Unexpected app_ids in cold-start response: {set(recs) - set(ALL_APP_IDS)}"
        )
        # All returned games must be from the popular set
        assert set(recs).issubset(OBSERVED_POPULAR_IDS), (
            f"Cold-start user received non-popular games: "
            f"{set(recs) - OBSERVED_POPULAR_IDS}. "
            f"Expected only popular games: {OBSERVED_POPULAR_IDS}."
        )

    def test_known_user_without_new_interactions_still_gets_recs(self):
        """Known user (user 5) with no training interactions and no new interactions
        still gets recommendations (fallback to popular or hybrid)."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID_2)

        recs = _rec_app_ids(body)
        assert len(recs) > 0, (
            f"Expected recommendations for known user {KNOWN_USER_ID_2} "
            f"with no interactions, but got empty list."
        )


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_cold_start_user_no_interactions_gets_popular_games_property(user_id):
    """**Validates: Requirements 3.1**

    Property: For any cold-start user with NO interactions, the response
    always contains only popular games (subset of OBSERVED_POPULAR_IDS).
    This is the baseline cold-start behavior that must be preserved.
    """
    with _make_client() as client:
        body = _get_recommendation(client, user_id)

    recs = _rec_app_ids(body)
    assert len(recs) > 0, (
        f"Expected popular games for cold-start user {user_id} "
        f"with no interactions, but got empty list."
    )
    assert set(recs).issubset(OBSERVED_POPULAR_IDS), (
        f"Cold-start user {user_id} (no interactions) received non-popular games: "
        f"{set(recs) - OBSERVED_POPULAR_IDS}. "
        f"Expected only popular games: {OBSERVED_POPULAR_IDS}. "
        f"This baseline behavior must be preserved after the fix."
    )


# ---------------------------------------------------------------------------
# Property 2b: Interacted games are excluded from recommendations (Req 3.2)
# ---------------------------------------------------------------------------

class TestInteractedGamesExcluded:
    """Validates: Requirement 3.2

    Observed baseline: after interacting with game 10, it is excluded from
    the recommendation list. This must be preserved after the fix.
    """

    def test_interacted_game_excluded_cold_start_user(self):
        """Cold-start user: interacted game is excluded from recs."""
        user_id = 9999
        interacted_app_id = 10  # popular game

        with _make_client() as client:
            _post_interaction(client, user_id, interacted_app_id, "play")
            body = _get_recommendation(client, user_id)

        recs = _rec_app_ids(body)
        assert interacted_app_id not in recs, (
            f"Game {interacted_app_id} was interacted with by user {user_id} "
            f"but still appears in recommendations: {recs}. "
            f"Interacted games must always be excluded (Req 3.2)."
        )

    def test_interacted_game_excluded_known_user(self):
        """Known user: newly interacted game is excluded from recs."""
        user_id = KNOWN_USER_ID_2  # known to SVD, no training interactions
        interacted_app_id = 40

        with _make_client() as client:
            _post_interaction(client, user_id, interacted_app_id, "play")
            body = _get_recommendation(client, user_id)

        recs = _rec_app_ids(body)
        assert interacted_app_id not in recs, (
            f"Game {interacted_app_id} was interacted with by known user {user_id} "
            f"but still appears in recommendations: {recs}. "
            f"Interacted games must always be excluded (Req 3.2)."
        )

    def test_training_interactions_excluded_for_known_user(self):
        """Known user (user 1): training-set interactions (games 10, 20) are excluded."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID)

        recs = _rec_app_ids(body)
        # User 1 has training interactions with games 10 and 20
        for excluded_id in [10, 20]:
            assert excluded_id not in recs, (
                f"Game {excluded_id} is in user {KNOWN_USER_ID}'s training interactions "
                f"but still appears in recommendations: {recs}. "
                f"Training-set interacted games must be excluded (Req 3.2)."
            )


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
    interacted_app_id=st.sampled_from(ALL_APP_IDS),
    action=st.sampled_from(VALID_ACTIONS),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_interacted_game_always_excluded_property(user_id, interacted_app_id, action):
    """**Validates: Requirements 3.2**

    Property: For any user who has interacted with a game, that game must
    never appear in their recommendation list. This must be preserved after fix.
    """
    with _make_client() as client:
        _post_interaction(client, user_id, interacted_app_id, action)
        body = _get_recommendation(client, user_id)

    recs = _rec_app_ids(body)
    assert interacted_app_id not in recs, (
        f"Game {interacted_app_id} (action={action!r}) was interacted with by "
        f"user {user_id} but still appears in recommendations: {recs}. "
        f"Interacted games must always be excluded from recommendations (Req 3.2)."
    )


# ---------------------------------------------------------------------------
# Property 2c: Response format is always consistent (Req 3.4)
# ---------------------------------------------------------------------------

class TestResponseFormatConsistency:
    """Validates: Requirement 3.4

    Observed baseline: all users receive {"status": "success", "data": [...],
    "message": "..."} regardless of user type. Max 10 recommendations.
    """

    def test_cold_start_user_response_format(self):
        """Cold-start user response has required fields."""
        with _make_client() as client:
            body = _get_recommendation(client, 99999)

        assert body.get("status") == "success", (
            f"Expected status='success' but got {body.get('status')!r}. Body: {body}"
        )
        assert "data" in body, f"Response missing 'data' field. Body: {body}"
        assert isinstance(body["data"], list), (
            f"'data' field must be a list, got {type(body['data']).__name__}. Body: {body}"
        )
        assert "message" in body, f"Response missing 'message' field. Body: {body}"
        assert isinstance(body["message"], str), (
            f"'message' field must be a string. Body: {body}"
        )

    def test_known_user_response_format(self):
        """Known user response has required fields."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID)

        assert body.get("status") == "success", (
            f"Expected status='success' but got {body.get('status')!r}. Body: {body}"
        )
        assert "data" in body, f"Response missing 'data' field. Body: {body}"
        assert isinstance(body["data"], list), (
            f"'data' field must be a list. Body: {body}"
        )
        assert "message" in body, f"Response missing 'message' field. Body: {body}"

    def test_max_10_recommendations_cold_start(self):
        """Cold-start user receives at most 10 recommendations."""
        with _make_client() as client:
            body = _get_recommendation(client, 99999)

        recs = body.get("data", [])
        assert len(recs) <= 10, (
            f"Expected at most 10 recommendations but got {len(recs)}. "
            f"App IDs: {_rec_app_ids(body)}"
        )

    def test_max_10_recommendations_known_user(self):
        """Known user receives at most 10 recommendations."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID)

        recs = body.get("data", [])
        assert len(recs) <= 10, (
            f"Expected at most 10 recommendations but got {len(recs)}. "
            f"App IDs: {_rec_app_ids(body)}"
        )

    def test_each_record_has_app_id_field(self):
        """Each record in data has an app_id field."""
        with _make_client() as client:
            body = _get_recommendation(client, 99999)

        for record in body.get("data", []):
            assert "app_id" in record, (
                f"Record missing 'app_id' field: {record}"
            )


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_response_format_always_consistent_property(user_id):
    """**Validates: Requirements 3.4**

    Property: For any user (cold-start or known), the response always has
    the consistent format {"status": "success", "data": [...], "message": "..."}
    with at most 10 items in data. This must be preserved after the fix.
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


# ---------------------------------------------------------------------------
# Property 2d: history_link present iff user has interactions (Req 3.5)
# ---------------------------------------------------------------------------

class TestHistoryLinkBehavior:
    """Validates: Requirement 3.5

    Observed baseline:
    - User with NO interactions: history_link NOT in response.
    - User WITH at least one interaction: history_link = "/history".
    This must be preserved after the fix.
    """

    def test_no_history_link_when_no_interactions(self):
        """Cold-start user with no interactions: history_link absent."""
        with _make_client() as client:
            body = _get_recommendation(client, 77777)

        assert "history_link" not in body, (
            f"history_link should NOT be present for user with no interactions, "
            f"but got history_link={body.get('history_link')!r}. Body: {body}"
        )

    def test_history_link_present_when_has_interaction(self):
        """Cold-start user after one interaction: history_link = '/history'."""
        user_id = 9999

        with _make_client() as client:
            _post_interaction(client, user_id, 20, "play")
            body = _get_recommendation(client, user_id)

        assert "history_link" in body, (
            f"history_link should be present for user {user_id} who has "
            f"at least one interaction, but it is absent. Body: {body}"
        )
        assert body["history_link"] == "/history", (
            f"history_link should be '/history' but got "
            f"{body['history_link']!r}. Body: {body}"
        )

    def test_history_link_present_for_known_user_with_training_interactions(self):
        """Known user (user 1) with training interactions: history_link present."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID)

        assert "history_link" in body, (
            f"history_link should be present for known user {KNOWN_USER_ID} "
            f"who has training interactions, but it is absent. Body: {body}"
        )
        assert body["history_link"] == "/history", (
            f"history_link should be '/history' but got "
            f"{body['history_link']!r}. Body: {body}"
        )

    def test_no_history_link_for_known_user_without_interactions(self):
        """Known user (user 5) with no training interactions and no new interactions:
        history_link absent."""
        with _make_client() as client:
            body = _get_recommendation(client, KNOWN_USER_ID_2)

        assert "history_link" not in body, (
            f"history_link should NOT be present for known user {KNOWN_USER_ID_2} "
            f"who has no interactions, but got history_link={body.get('history_link')!r}. "
            f"Body: {body}"
        )


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
    interacted_app_id=st.sampled_from(ALL_APP_IDS),
    action=st.sampled_from(VALID_ACTIONS),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_history_link_present_when_user_has_interaction_property(
    user_id, interacted_app_id, action
):
    """**Validates: Requirements 3.5**

    Property: For any user who has at least one interaction, the response
    always includes history_link = "/history". This must be preserved after fix.
    """
    with _make_client() as client:
        _post_interaction(client, user_id, interacted_app_id, action)
        body = _get_recommendation(client, user_id)

    assert "history_link" in body, (
        f"history_link should be present for user {user_id} who interacted "
        f"with app_id={interacted_app_id} (action={action!r}), "
        f"but it is absent. Body: {body}"
    )
    assert body["history_link"] == "/history", (
        f"history_link should be '/history' for user {user_id} with interaction, "
        f"but got {body['history_link']!r}."
    )


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
)
@settings(
    max_examples=25,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_no_history_link_when_no_interactions_property(user_id):
    """**Validates: Requirements 3.5**

    Property: For any cold-start user with NO interactions, the response
    never includes history_link. This must be preserved after the fix.
    """
    with _make_client() as client:
        body = _get_recommendation(client, user_id)

    assert "history_link" not in body, (
        f"history_link should NOT be present for user {user_id} with no "
        f"interactions, but got history_link={body.get('history_link')!r}. "
        f"Body: {body}"
    )


# ---------------------------------------------------------------------------
# Property 2e: No crash when content anchor not in cosine sim matrix (Req 3.6)
# ---------------------------------------------------------------------------

class TestNoCrashWhenAnchorMissingFromCosineMatrix:
    """Validates: Requirement 3.6

    If the content anchor is not found in the cosine similarity matrix,
    the endpoint must not crash — it should fall back to collab scores only.
    """

    def test_known_user_no_crash_when_anchor_not_in_cosine_matrix(self):
        """Known user still gets recommendations even if anchor title is not
        in the cosine similarity matrix (collab-only fallback)."""
        if "api.app" in sys.modules:
            del sys.modules["api.app"]

        with patch("api.app.load_all_artefacts", return_value=None):
            import api.app as app_module

        # Use a games_df where the first game title does NOT match any row
        # in the cosine_sim matrix (simulate missing anchor)
        games_df_missing_anchor = FAKE_GAMES_DF.copy()
        games_df_missing_anchor.loc[0, "title"] = "Nonexistent Game XYZ"

        app_module.models["svd"] = _make_fake_svd()
        app_module.models["cosine_sim"] = FAKE_COSINE_SIM
        app_module.models["tfidf"] = MagicMock()
        app_module.models["nmf"] = MagicMock()
        app_module.models["ncf"] = MagicMock()
        app_module.models["user_encoder"] = MagicMock()
        app_module.models["item_encoder"] = MagicMock()
        app_module._unavailable.clear()
        app_module.games_df = games_df_missing_anchor
        app_module.recommendations_df = FAKE_RECS_DF.copy()
        app_module.metadata_by_id = {}
        app_module.interaction_log.clear()
        app_module.app.config["TESTING"] = True

        with app_module.app.test_client() as client:
            resp = client.get(f"/recommend/user/{KNOWN_USER_ID_2}")

        assert resp.status_code == 200, (
            f"Expected HTTP 200 even when anchor is missing from cosine matrix, "
            f"but got HTTP {resp.status_code}. "
            f"Body: {resp.get_data(as_text=True)}"
        )
        body = resp.get_json()
        assert body is not None, "Response body is not valid JSON."
        assert body.get("status") == "success", (
            f"Expected status='success' when anchor missing from cosine matrix "
            f"(collab-only fallback), but got {body.get('status')!r}. Body: {body}"
        )
        recs = _rec_app_ids(body)
        assert len(recs) > 0, (
            "Expected collab-only recommendations when anchor is missing from "
            "cosine matrix, but got empty list."
        )
