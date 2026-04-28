"""
Property 1: Bug Condition - Content Anchor Tidak Mencerminkan Interaksi Terbaru
================================================================================
Validates Requirements 1.1, 1.2, 1.3 (bugfix spec: recommendation-not-updating)

This test file encodes the EXPECTED (correct) behavior of recommend_user.
On UNFIXED code it is expected to FAIL - the failure is the counterexample that
proves the bug exists. Once the fix is applied (task 3), these tests will pass.

Bug Summary
-----------
GET /recommend/user/<user_id> in api/app.py always uses
games_df.iloc[0] as the content anchor regardless of what the user has
interacted with. This means:

1. Known user (in SVD training data) with a new interaction still gets the
   same recommendations as before the interaction (anchor never changes).
2. Cold-start user (not in SVD training data) with an interaction still gets
   the same top-popular-games response as a user with NO interactions.
3. Multiple sequential interactions do not update the anchor - it stays
   games_df.iloc[0] throughout.

Validates: Requirements 1.1, 1.2, 1.3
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

# Six games. Game at index 0 (app_id=10, "Alpha Game") is games_df.iloc[0] -
# the hardcoded anchor in the buggy code.
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40, 50, 60],
        "title": [
            "Alpha Game",   # index 0 - games_df.iloc[0], the buggy anchor
            "Beta Game",
            "Gamma Game",   # interaction target for known user tests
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
#   user 5 (KNOWN_USER_ID_2) has NO training interactions - known to SVD but fresh.
#   user 9999 is NOT in SVD training data -> cold-start.
FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3],
        "app_id": [10, 20, 20, 30, 10],
        "is_recommended": [1, 1, 0, 1, 1],
    }
)

# 6x6 cosine similarity matrix aligned with FAKE_GAMES_DF rows.
# Row/col order: Alpha(10), Beta(20), Gamma(30), Delta(40), Epsilon(50), Zeta(60)
#
# Key design properties (all collab scores equal = 0.5, so final score is content-driven):
#   Anchor "Alpha Game" (buggy, index 0):
#     Alpha(10)=1.0 > Beta(20)=0.8 > Delta(40)=0.6 > Epsilon(50)=0.4 > Zeta(60)=0.3
#   Anchor "Gamma Game" (index 2):
#     Epsilon(50)=0.9 > Zeta(60)=0.7 > Delta(40)=0.3 > Beta(20)=0.2 > Alpha(10)=0.1
#   Anchor "Zeta Game" (index 5):
#     Gamma(30)=0.7 > Epsilon(50)=0.6 > Beta(20)=0.5 > Delta(40)=0.4 > Alpha(10)=0.3
#
# For KNOWN_USER_ID_2 (user 5, no training interactions):
#   After interacting with Gamma (30), excluded={30}, candidates={10,20,40,50,60}:
#     Buggy: [10, 20, 40, 50, 60]
#     Correct (Gamma anchor): [50, 60, 40, 20, 10]  <- DIFFERENT
#   After interacting with Zeta (60), excluded={60}, candidates={10,20,30,40,50}:
#     Buggy: [10, 20, 40, 50, 30]
#     Correct (Zeta anchor): [30, 50, 20, 40, 10]  <- DIFFERENT
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.1, 0.6, 0.4, 0.3],  # Alpha Game (index 0, buggy anchor)
        [0.8, 1.0, 0.2, 0.7, 0.2, 0.5],  # Beta Game
        [0.1, 0.2, 1.0, 0.3, 0.9, 0.7],  # Gamma Game
        [0.6, 0.7, 0.3, 1.0, 0.3, 0.4],  # Delta Game
        [0.4, 0.2, 0.9, 0.3, 1.0, 0.6],  # Epsilon Game
        [0.3, 0.5, 0.7, 0.4, 0.6, 1.0],  # Zeta Game
    ]
)

# Known user IDs that the fake SVD model recognises.
KNOWN_USER_ID = 1    # has training interactions with 10 and 20
KNOWN_USER_ID_2 = 5  # known to SVD but NO training interactions in FAKE_RECS_DF

# The game we will interact with - NOT games_df.iloc[0].
INTERACTION_APP_ID = 30   # "Gamma Game"
INTERACTION_TITLE = "Gamma Game"

# Valid actions
VALID_ACTIONS = ["play", "buy"]
VALID_APP_IDS = [10, 20, 30, 40, 50, 60]


# ---------------------------------------------------------------------------
# Helpers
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
        # All collab scores equal (0.5) so final score is purely content-driven
        pred.est = 0.5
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


def _recommended_app_ids(client, user_id):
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
    assert isinstance(data, list)
    return [r["app_id"] for r in data if "app_id" in r]


def _post_interaction(client, user_id, app_id, action):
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


@pytest.fixture()
def client():
    with _make_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Scenario 1 - Known user with new interaction (Requirement 1.1)
# ---------------------------------------------------------------------------
# Strategy: Use KNOWN_USER_ID_2 (user 5) who has NO training interactions.
# This user is known to SVD so they go through the hybrid path.
# Since they have no training interactions, the excluded set is purely from
# new interactions, giving us full control over the candidate set.
#
# After interacting with Gamma (30), excluded={30}, candidates={10,20,40,50,60}:
#   Buggy anchor "Alpha Game": [10, 20, 40, 50, 60]  (Alpha ranks first, sim=1.0)
#   Correct anchor "Gamma Game": [50, 60, 40, 20, 10]  (Epsilon ranks first, sim=0.9)
#
# On UNFIXED code: buggy ordering -> test FAILS (confirms bug)


class TestKnownUserAnchorUpdatesAfterInteraction:

    def test_known_user_anchor_not_first_game_after_interaction(self, client):
        # Validates: Requirement 1.1
        # KNOWN_USER_ID_2 (user 5) has no training interactions.
        # After interacting with Gamma (30), candidates are {10, 20, 40, 50, 60}.
        # With correct anchor "Gamma Game": Epsilon(50) sim=0.9 ranks FIRST.
        # With buggy anchor "Alpha Game": Alpha(10) sim=1.0 ranks FIRST.
        # Assert Epsilon (50) ranks ABOVE Alpha (10).
        # On unfixed code: Alpha ranks above Epsilon -> FAIL.
        user_id = KNOWN_USER_ID_2

        _post_interaction(client, user_id, 30, "play")  # Gamma Game

        recs = _recommended_app_ids(client, user_id)

        assert 50 in recs, (
            f"BUG CONFIRMED: Epsilon Game (app_id=50) is NOT in recommendations "
            f"for user {user_id} after interacting with Gamma Game (app_id=30). "
            f"With correct anchor Gamma Game, Epsilon has sim=0.9 (highest). "
            f"With buggy anchor Alpha Game, Epsilon has sim=0.4 (lower). "
            f"Recommendations: {recs}"
        )

        if 50 in recs and 10 in recs:
            idx_epsilon = recs.index(50)
            idx_alpha = recs.index(10)
            assert idx_epsilon < idx_alpha, (
                f"BUG CONFIRMED: Epsilon Game (app_id=50) ranks BELOW Alpha Game "
                f"(app_id=10) after interacting with Gamma Game (app_id=30). "
                f"With correct anchor Gamma Game: Epsilon sim=0.9 > Alpha sim=0.1. "
                f"With buggy anchor Alpha Game: Alpha sim=1.0 > Epsilon sim=0.4. "
                f"This confirms the anchor is still Alpha Game (games_df.iloc[0]). "
                f"Recommendations: {recs} "
                f"(Epsilon at index {idx_epsilon}, Alpha at index {idx_alpha})"
            )

    def test_different_interactions_produce_different_orderings(self):
        # Validates: Requirement 1.1
        # User A interacts with Gamma (30) -> anchor should be "Gamma Game"
        # User B interacts with Zeta (60) -> anchor should be "Zeta Game"
        # Common candidates {10, 20, 40, 50}:
        #   Buggy anchor "Alpha Game": [10, 20, 40, 50] for BOTH users
        #   Correct anchor "Gamma Game": [50, 40, 20, 10]
        #   Correct anchor "Zeta Game": [50, 20, 40, 10]
        # On unfixed code: both users get [10, 20, 40, 50] -> SAME ordering -> FAIL.
        with _make_client() as client_a:
            _post_interaction(client_a, KNOWN_USER_ID_2, 30, "play")
            recs_a = _recommended_app_ids(client_a, KNOWN_USER_ID_2)

        with _make_client() as client_b:
            _post_interaction(client_b, KNOWN_USER_ID_2, 60, "play")
            recs_b = _recommended_app_ids(client_b, KNOWN_USER_ID_2)

        common = [aid for aid in recs_a if aid in recs_b]
        order_a = [aid for aid in recs_a if aid in common]
        order_b = [aid for aid in recs_b if aid in common]

        assert order_a != order_b, (
            f"BUG CONFIRMED: User who interacted with Gamma Game (app_id=30) "
            f"gets the SAME ordering of common candidates as user who interacted "
            f"with Zeta Game (app_id=60). "
            f"With buggy anchor Alpha Game: both get [10, 20, 40, 50]. "
            f"With correct anchors: Gamma gives [50, 40, 20, 10], Zeta gives [50, 20, 40, 10]. "
            f"Common candidates: {common}. "
            f"Order A (Gamma interaction): {order_a}. "
            f"Order B (Zeta interaction): {order_b}."
        )


# ---------------------------------------------------------------------------
# Scenario 2 - Cold-start user with interaction (Requirement 1.2)
# ---------------------------------------------------------------------------
# Bug: the cold-start path always returns top popular games regardless of
# whether the user has interactions in interaction_log.
# Expected: a cold-start user who has interacted with "Gamma Game" should get
# content-based recommendations anchored on "Gamma Game".
# On UNFIXED code: user with interaction gets same list as user without -> FAIL.


class TestColdStartUserWithInteractionGetsPersonalizedRecs:

    def test_cold_start_user_with_interaction_differs_from_no_interaction(self, client):
        # Validates: Requirement 1.2
        # On unfixed code: both users get identical popular-games lists -> FAIL.
        cold_start_user_with_interaction = 9999
        cold_start_user_no_interaction = 8888
        # Use Epsilon Game (app_id=50) - NOT in popular list (10, 20, 30)
        # so exclusion alone cannot explain any difference in results.
        non_popular_app_id = 50

        recs_no_interaction = _recommended_app_ids(client, cold_start_user_no_interaction)

        _post_interaction(client, cold_start_user_with_interaction, non_popular_app_id, "play")

        recs_with_interaction = _recommended_app_ids(client, cold_start_user_with_interaction)

        assert recs_with_interaction != recs_no_interaction, (
            f"BUG CONFIRMED: Cold-start user {cold_start_user_with_interaction} "
            f"who interacted with app_id={non_popular_app_id} (Epsilon Game, NOT in popular list) "
            f"gets IDENTICAL recommendations to user {cold_start_user_no_interaction} "
            f"who has NO interactions. This proves the cold-start path ignores "
            f"interaction_log and always returns popular games. "
            f"Recs (with interaction): {recs_with_interaction}. "
            f"Recs (without interaction): {recs_no_interaction}."
        )

    def test_cold_start_user_with_interaction_gets_content_based_signal(self, client):
        # Validates: Requirement 1.2
        # With correct anchor "Gamma Game", Epsilon Game (app_id=50, cosine sim=0.9)
        # should appear in recommendations. On unfixed code (popular-games path),
        # Epsilon Game may not appear if it is not in the top popular list.
        cold_start_user = 9999

        _post_interaction(client, cold_start_user, INTERACTION_APP_ID, "play")

        recs = _recommended_app_ids(client, cold_start_user)

        assert 50 in recs, (
            f"BUG CONFIRMED: Epsilon Game (app_id=50) is NOT in recommendations "
            f"for cold-start user {cold_start_user} after interacting with "
            f"Gamma Game (app_id=30, cosine sim to Epsilon=0.9). "
            f"This indicates the cold-start path is returning popular games "
            f"instead of content-based recommendations. "
            f"Recommendations: {recs}"
        )


# ---------------------------------------------------------------------------
# Scenario 3 - Multiple sequential interactions (Requirement 1.3)
# ---------------------------------------------------------------------------
# Bug: anchor stays games_df.iloc[0] regardless of how many interactions.
# Expected: after two interactions, anchor reflects the MOST RECENT interaction.
# Strategy: Use KNOWN_USER_ID_2 (user 5, no training interactions).
# User A: Gamma (30) then Zeta (60) -> most recent = Zeta, excluded = {30, 60}
# User B: Zeta (60) then Gamma (30) -> most recent = Gamma, excluded = {30, 60}
# Same excluded set, same candidates {10, 20, 40, 50}.
# Buggy anchor "Alpha Game": [10, 20, 40, 50] for BOTH -> SAME -> FAIL.
# Correct anchor "Zeta Game": [50, 20, 40, 10]
# Correct anchor "Gamma Game": [50, 40, 20, 10]
# These differ from each other AND from the buggy ordering.


class TestMultipleSequentialInteractionsUpdateAnchor:

    def test_most_recent_interaction_drives_anchor_not_first_game(self):
        # Validates: Requirement 1.3
        # User A: Gamma first, then Zeta (most recent = Zeta)
        # User B: Zeta first, then Gamma (most recent = Gamma)
        # Same excluded set {30, 60}, candidates {10, 20, 40, 50}.
        # Buggy: both get [10, 20, 40, 50] -> IDENTICAL -> FAIL.
        # Correct: User A gets Zeta-anchored [50, 20, 40, 10], User B gets Gamma-anchored [50, 40, 20, 10].
        with _make_client() as client_a:
            _post_interaction(client_a, KNOWN_USER_ID_2, 30, "play")   # Gamma
            _post_interaction(client_a, KNOWN_USER_ID_2, 60, "buy")    # Zeta (most recent)
            recs_user_a = _recommended_app_ids(client_a, KNOWN_USER_ID_2)

        with _make_client() as client_b:
            _post_interaction(client_b, KNOWN_USER_ID_2, 60, "play")   # Zeta
            _post_interaction(client_b, KNOWN_USER_ID_2, 30, "buy")    # Gamma (most recent)
            recs_user_b = _recommended_app_ids(client_b, KNOWN_USER_ID_2)

        assert recs_user_a != recs_user_b, (
            f"BUG CONFIRMED: User A (most recent=Zeta, app_id=60) gets the SAME "
            f"recommendation ordering as User B (most recent=Gamma, app_id=30), "
            f"even though both have the same excluded set {{30, 60}}. "
            f"This proves the anchor is never updated to the most recent "
            f"interaction - it stays games_df.iloc[0] (Alpha Game). "
            f"Recs User A (most recent=Zeta): {recs_user_a}. "
            f"Recs User B (most recent=Gamma): {recs_user_b}."
        )

    def test_second_interaction_changes_recommendation_ordering(self):
        # Validates: Requirement 1.3
        # User 5 (KNOWN_USER_ID_2) interacts with Gamma (30) then Zeta (60).
        # After Gamma only: excluded={30}, candidates={10,20,40,50,60}
        #   Buggy anchor "Alpha Game": [10, 20, 40, 50, 60]
        #   Correct anchor "Gamma Game": [50, 60, 40, 20, 10]
        # After Gamma+Zeta: excluded={30,60}, candidates={10,20,40,50}
        #   Buggy anchor "Alpha Game": [10, 20, 40, 50]
        #   Correct anchor "Zeta Game": [50, 20, 40, 10]
        # Common candidates {10, 20, 40, 50}:
        #   Buggy: [10, 20, 40, 50] in both cases -> SAME ordering -> FAIL.
        #   Correct: Gamma gives [50, 40, 20, 10], Zeta gives [50, 20, 40, 10] -> DIFFERENT.
        user_id = KNOWN_USER_ID_2

        with _make_client() as client:
            _post_interaction(client, user_id, 30, "play")
            recs_after_gamma = _recommended_app_ids(client, user_id)

            _post_interaction(client, user_id, 60, "buy")
            recs_after_zeta = _recommended_app_ids(client, user_id)

        common = [aid for aid in recs_after_gamma if aid in recs_after_zeta]
        order_after_gamma = [aid for aid in recs_after_gamma if aid in common]
        order_after_zeta = [aid for aid in recs_after_zeta if aid in common]

        assert order_after_gamma != order_after_zeta, (
            f"BUG CONFIRMED: The ordering of common candidates {common} is "
            f"IDENTICAL after first interaction (Gamma, anchor should=Gamma Game) "
            f"and after second interaction (Zeta, anchor should=Zeta Game). "
            f"This proves the anchor is never updated - it stays games_df.iloc[0]. "
            f"Order after Gamma: {order_after_gamma}. "
            f"Order after Zeta: {order_after_zeta}."
        )


# ---------------------------------------------------------------------------
# Preservation: user with NO interactions still gets popular games (must PASS)
# ---------------------------------------------------------------------------


class TestPreservationNoInteractionGetsColdStart:

    def test_user_with_no_interactions_gets_popular_games(self, client):
        # Validates: Requirement 3.1 (preservation)
        # This test MUST PASS even on unfixed code.
        user_id = 7777

        recs = _recommended_app_ids(client, user_id)

        assert len(recs) > 0, (
            f"Expected popular games for user {user_id} with no interactions, "
            f"but got empty list."
        )

        popular_ids = {10, 20, 30}
        returned_ids = set(recs)
        assert returned_ids.issubset(popular_ids | {40, 50, 60}), (
            f"Unexpected games in cold-start response for user {user_id}: "
            f"{returned_ids - (popular_ids | {40, 50, 60})}"
        )


# ---------------------------------------------------------------------------
# Hypothesis-driven property sweep - Bug Condition across varied inputs
# ---------------------------------------------------------------------------


@given(
    user_id=st.integers(min_value=100_000, max_value=999_999_999),
    interaction_app_id=st.sampled_from([40, 50, 60]),  # NOT in popular list (10, 20, 30)
    action=st.sampled_from(VALID_ACTIONS),
)
@settings(
    max_examples=20,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_cold_start_user_with_interaction_differs_from_no_interaction_property(
    user_id,
    interaction_app_id,
    action,
):
    # Validates: Requirement 1.2
    # For any cold-start user (not in SVD training) who has recorded at least one
    # interaction, the recommendations MUST differ from a user with no interactions.
    # On UNFIXED code: both users always get the same popular-games list -> FAIL.
    no_interaction_user_id = user_id + 1_000_000_000

    with _make_client() as client:
        recs_no_interaction = _recommended_app_ids(client, no_interaction_user_id)

        _post_interaction(client, user_id, interaction_app_id, action)

        recs_with_interaction = _recommended_app_ids(client, user_id)

    assert recs_with_interaction != recs_no_interaction, (
        f"BUG CONFIRMED (property sweep): Cold-start user {user_id} who "
        f"interacted with app_id={interaction_app_id} (action={action!r}) "
        f"gets IDENTICAL recommendations to user {no_interaction_user_id} "
        f"with NO interactions. The cold-start path ignores interaction_log. "
        f"Recs (with interaction): {recs_with_interaction}. "
        f"Recs (without interaction): {recs_no_interaction}."
    )
