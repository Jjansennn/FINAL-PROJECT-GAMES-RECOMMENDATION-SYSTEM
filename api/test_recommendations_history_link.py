"""
Property 22: "View your full history" Link Present When Interactions Exist
==========================================================================
Validates Requirement 30.2:

    THE personal recommendations page at ``/recommendations`` SHALL display
    a "View your full history" link that navigates to ``/history``, visible
    only when the Authenticated_User has at least one recorded interaction.

At the Flask API layer this is expressed as: when a user has at least one
entry in the ``interaction_log``, the ``GET /recommend/user/<user_id>``
response must include a ``history_link`` field whose value is ``"/history"``.
When the user has no recorded interactions the field must be absent (or
``null``), so the Laravel view knows not to render the link.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ user_id, ∀ non-empty list of interactions posted for that user :
        GET /recommend/user/<user_id>["history_link"] == "/history"

    ∀ user_id with no posted interactions :
        "history_link" not in GET /recommend/user/<user_id>
        OR GET /recommend/user/<user_id>["history_link"] is None

This is verified in several ways:

1. A known user (in the fake SVD trainset) with one interaction — the
   ``history_link`` field must equal ``"/history"``.

2. An unknown user (cold-start path) with one interaction — the
   ``history_link`` field must equal ``"/history"``.

3. A known user with multiple interactions — the field must still be
   ``"/history"``.

4. A known user with no interactions — the field must be absent or ``None``.

5. An unknown user with no interactions — the field must be absent or
   ``None``.

6. A Hypothesis-driven property sweep over random (user_id, N) pairs,
   confirming the invariant holds for any N ≥ 1 interactions.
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

# Five games so there are always candidates left after excluding one or two.
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40, 50],
        "title": [
            "Alpha Game",
            "Beta Game",
            "Gamma Game",
            "Delta Game",
            "Epsilon Game",
        ],
        "positive_ratio": [90.0, 75.0, 55.0, 80.0, 65.0],
        "price_final": [9.99, 0.0, 14.99, 4.99, 0.0],
        "date_release": [
            "2020-01-01",
            "2021-06-15",
            "2022-03-10",
            "2019-11-20",
            "2023-07-04",
        ],
    }
)

# Training-set interactions: user 1 is known; user 9999 is unknown (cold-start).
FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2, 3],
        "app_id": [10, 20, 20, 30, 10],
        "is_recommended": [1, 1, 0, 1, 1],
    }
)

# 5×5 cosine similarity matrix aligned with FAKE_GAMES_DF rows.
FAKE_COSINE_SIM = np.array(
    [
        [1.0, 0.8, 0.3, 0.6, 0.4],
        [0.8, 1.0, 0.5, 0.7, 0.2],
        [0.3, 0.5, 1.0, 0.4, 0.9],
        [0.6, 0.7, 0.4, 1.0, 0.3],
        [0.4, 0.2, 0.9, 0.3, 1.0],
    ]
)

# The known user ID that the fake SVD model recognises.
KNOWN_USER_ID = 1

# Valid app_ids available in the fake dataset.
VALID_APP_IDS = [10, 20, 30, 40, 50]

# Valid action values.
VALID_ACTIONS = ["play", "buy"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_fake_svd(known_user_id: int = KNOWN_USER_ID) -> MagicMock:
    """Return a minimal mock Surprise SVD object that knows *known_user_id*."""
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


def _make_client():
    """Return a Flask test client with all artefacts replaced by fakes.

    The interaction_log is reset to an empty list on each call so that
    tests do not bleed state into one another.
    """
    # Reload the app module fresh to avoid state bleed between tests.
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models.
    app_module.models["svd"] = _make_fake_svd(known_user_id=KNOWN_USER_ID)
    app_module.models["cosine_sim"] = FAKE_COSINE_SIM
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames.
    app_module.games_df = FAKE_GAMES_DF.copy()
    app_module.recommendations_df = FAKE_RECS_DF.copy()
    app_module.metadata_by_id = {}

    # Reset the in-memory interaction log so each test starts clean.
    app_module.interaction_log.clear()

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def _post_interaction(client, user_id: int, app_id: int, action: str) -> None:
    """POST a single interaction and assert it was accepted."""
    resp = client.post(
        "/interactions",
        json={"user_id": user_id, "app_id": app_id, "action": action},
    )
    assert resp.status_code == 200, (
        f"POST /interactions failed for user_id={user_id}, app_id={app_id}, "
        f"action={action!r}. Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body["status"] == "success", (
        f"Expected status='success' from POST /interactions but got "
        f"'{body['status']}'."
    )


def _get_recommendations(client, user_id: int) -> dict:
    """Call GET /recommend/user/<user_id> and return the parsed JSON body."""
    resp = client.get(f"/recommend/user/{user_id}")
    assert resp.status_code == 200, (
        f"GET /recommend/user/{user_id} returned HTTP {resp.status_code}. "
        f"Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body is not None, "Response body is not valid JSON."
    assert body["status"] == "success", (
        f"Expected status='success' but got '{body['status']}'. Body: {body}"
    )
    return body


# ---------------------------------------------------------------------------
# Fixture: fresh Flask test client for each test
# ---------------------------------------------------------------------------


@pytest.fixture()
def client():
    """Yield a Flask test client with a clean interaction log."""
    with _make_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Property 22 — core tests
# ---------------------------------------------------------------------------


class TestHistoryLinkPresentWhenInteractionsExist:
    """Property 22: history_link == "/history" when user has ≥1 interaction.

    **Validates: Requirements 30.2**
    """

    def test_known_user_with_one_interaction_has_history_link(self, client):
        """A known user with one posted interaction must receive history_link='/history'.

        **Validates: Requirements 30.2**
        """
        user_id = KNOWN_USER_ID
        # Game 30 is not in the training-set for user 1, so it is a valid
        # new interaction to post.
        _post_interaction(client, user_id, 30, "play")

        body = _get_recommendations(client, user_id)

        assert "history_link" in body, (
            f"Expected 'history_link' key in response after posting an interaction "
            f"for user {user_id}, but it was absent. Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"Expected history_link='/history' but got "
            f"history_link={body['history_link']!r}. Response: {body}"
        )

    def test_unknown_user_cold_start_with_one_interaction_has_history_link(self, client):
        """An unknown (cold-start) user with one interaction must receive history_link='/history'.

        **Validates: Requirements 30.2**
        """
        user_id = 9999  # Not in the fake SVD trainset → cold-start path
        _post_interaction(client, user_id, 10, "buy")

        body = _get_recommendations(client, user_id)

        assert "history_link" in body, (
            f"Expected 'history_link' key in cold-start response after posting "
            f"an interaction for user {user_id}, but it was absent. Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"Expected history_link='/history' for cold-start user {user_id} "
            f"but got history_link={body['history_link']!r}. Response: {body}"
        )

    def test_known_user_with_multiple_interactions_has_history_link(self, client):
        """A known user with multiple interactions must still receive history_link='/history'.

        **Validates: Requirements 30.2**
        """
        user_id = KNOWN_USER_ID
        _post_interaction(client, user_id, 30, "play")
        _post_interaction(client, user_id, 40, "buy")
        _post_interaction(client, user_id, 50, "play")

        body = _get_recommendations(client, user_id)

        assert "history_link" in body, (
            f"Expected 'history_link' key in response after posting multiple "
            f"interactions for user {user_id}, but it was absent. Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"Expected history_link='/history' but got "
            f"history_link={body['history_link']!r}. Response: {body}"
        )

    def test_known_user_with_buy_interaction_has_history_link(self, client):
        """A 'buy' interaction must also trigger history_link='/history'.

        **Validates: Requirements 30.2**
        """
        user_id = KNOWN_USER_ID
        _post_interaction(client, user_id, 40, "buy")

        body = _get_recommendations(client, user_id)

        assert "history_link" in body, (
            f"Expected 'history_link' key after a 'buy' interaction for user "
            f"{user_id}, but it was absent. Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"Expected history_link='/history' but got "
            f"history_link={body['history_link']!r}. Response: {body}"
        )

    def test_user_with_no_interactions_has_no_history_link(self, client):
        """A user with no interactions (neither training-set nor new) must NOT receive history_link.

        **Validates: Requirements 30.2**

        The link should only appear when the user has at least one interaction.
        We use a user ID that is not in the fake training data (FAKE_RECS_DF)
        and post no new interactions, so _get_user_interactions returns an
        empty set.
        """
        # User 5555 is not in FAKE_RECS_DF and has no new interactions.
        user_id = 5555
        # Do NOT post any interactions.

        body = _get_recommendations(client, user_id)

        # history_link must be absent or None when there are no interactions.
        history_link = body.get("history_link")
        assert history_link is None, (
            f"Expected 'history_link' to be absent or None for user {user_id} "
            f"with no interactions, but got history_link={history_link!r}. "
            f"Response: {body}"
        )

    def test_unknown_user_with_no_interactions_has_no_history_link(self, client):
        """An unknown (cold-start) user with no interactions must NOT receive history_link.

        **Validates: Requirements 30.2**
        """
        user_id = 8888  # Not in the fake SVD trainset, no interactions posted.

        body = _get_recommendations(client, user_id)

        history_link = body.get("history_link")
        assert history_link is None, (
            f"Expected 'history_link' to be absent or None for cold-start user "
            f"{user_id} with no interactions, but got "
            f"history_link={history_link!r}. Response: {body}"
        )

    def test_history_link_value_is_slash_history(self, client):
        """The history_link value must be exactly '/history' (not a full URL).

        **Validates: Requirements 30.2**
        """
        user_id = KNOWN_USER_ID
        _post_interaction(client, user_id, 30, "play")

        body = _get_recommendations(client, user_id)

        assert body.get("history_link") == "/history", (
            f"history_link must be exactly '/history' but got "
            f"{body.get('history_link')!r}. Response: {body}"
        )

    def test_response_still_contains_standard_envelope_keys(self, client):
        """After adding history_link, the standard envelope keys must still be present.

        **Validates: Requirements 30.2, 17.4**

        The addition of history_link must not break the standard response
        structure: status, data, message must all still be present.
        """
        user_id = KNOWN_USER_ID
        _post_interaction(client, user_id, 30, "play")

        body = _get_recommendations(client, user_id)

        for key in ("status", "data", "message"):
            assert key in body, (
                f"Standard envelope key '{key}' missing from response after "
                f"adding history_link. Response: {body}"
            )
        assert body["status"] == "success"
        assert isinstance(body["data"], list)


# ---------------------------------------------------------------------------
# Hypothesis-driven property sweep — Property 22 across varied inputs
# ---------------------------------------------------------------------------

# Generate user IDs well above the fake dataset's known user IDs to avoid
# accidental overlap with training data (which would trigger the hybrid path
# instead of cold-start, but both paths should behave the same way).
user_id_strategy = st.integers(min_value=100_000, max_value=999_999_999)

# Generate N (number of interactions) between 1 and 10 inclusive.
n_interactions_strategy = st.integers(min_value=1, max_value=10)


class TestHistoryLinkPropertySweep:
    """Hypothesis-driven sweep for Property 22.

    **Validates: Requirements 30.2**
    """

    @given(
        user_id=user_id_strategy,
        n=n_interactions_strategy,
    )
    @settings(
        max_examples=30,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    def test_history_link_present_for_any_user_with_interactions(
        self, user_id: int, n: int
    ):
        """For any user_id and any N ≥ 1 interactions, history_link must be '/history'.

        **Validates: Requirements 30.2**

        This property holds regardless of:
        - Whether the user is known (hybrid path) or unknown (cold-start path).
        - The specific app_ids and actions used.
        - The number of interactions (as long as N ≥ 1).
        """
        # Build N interactions cycling through valid (app_id, action) pairs.
        interactions = [
            (VALID_APP_IDS[i % len(VALID_APP_IDS)], VALID_ACTIONS[i % len(VALID_ACTIONS)])
            for i in range(n)
        ]

        with _make_client() as client:
            # POST all N interactions.
            for app_id, action in interactions:
                _post_interaction(client, user_id, app_id, action)

            # GET recommendations.
            body = _get_recommendations(client, user_id)

        # Core property: history_link must be present and equal "/history".
        assert "history_link" in body, (
            f"Expected 'history_link' key in response for user {user_id} "
            f"after posting {n} interaction(s), but it was absent. "
            f"Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"Expected history_link='/history' for user {user_id} after "
            f"posting {n} interaction(s), but got "
            f"history_link={body['history_link']!r}. Response: {body}"
        )

    @given(user_id=user_id_strategy)
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    def test_history_link_absent_for_any_user_with_no_interactions(
        self, user_id: int
    ):
        """For any user_id with no interactions, history_link must be absent or None.

        **Validates: Requirements 30.2**

        The link must only appear when the user has at least one interaction.
        """
        with _make_client() as client:
            # Do NOT post any interactions.
            body = _get_recommendations(client, user_id)

        history_link = body.get("history_link")
        assert history_link is None, (
            f"Expected 'history_link' to be absent or None for user {user_id} "
            f"with no interactions, but got history_link={history_link!r}. "
            f"Response: {body}"
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 22 across specific (user_id, interactions) cases
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, interactions_to_post, expect_history_link)
# interactions_to_post is a list of (app_id, action) tuples.
PARAMETRISED_CASES = [
    (
        "known_user_one_play",
        KNOWN_USER_ID,
        [(30, "play")],
        True,
    ),
    (
        "known_user_one_buy",
        KNOWN_USER_ID,
        [(40, "buy")],
        True,
    ),
    (
        "known_user_two_interactions",
        KNOWN_USER_ID,
        [(30, "play"), (40, "buy")],
        True,
    ),
    (
        "unknown_user_one_play",
        9999,
        [(10, "play")],
        True,
    ),
    (
        "unknown_user_one_buy",
        8888,
        [(20, "buy")],
        True,
    ),
    (
        "unknown_user_two_interactions",
        7777,
        [(10, "play"), (20, "buy")],
        True,
    ),
    (
        "known_user_no_interactions",
        5555,  # Not in FAKE_RECS_DF training data, no new interactions
        [],
        False,
    ),
    (
        "unknown_user_no_interactions",
        6666,
        [],
        False,
    ),
]


@pytest.mark.parametrize(
    "test_id,user_id,interactions,expect_history_link",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_history_link_parametrised(
    test_id: str,
    user_id: int,
    interactions: list,
    expect_history_link: bool,
):
    """Property 22 (parametrised): history_link present iff user has ≥1 interaction.

    **Validates: Requirements 30.2**

    For each (user_id, interactions) combination:
    - POST all interactions via POST /interactions
    - GET /recommend/user/<user_id>
    - Assert history_link == "/history" when interactions exist
    - Assert history_link is absent/None when no interactions exist
    """
    with _make_client() as client:
        # POST all interactions.
        for app_id, action in interactions:
            _post_interaction(client, user_id, app_id, action)

        # GET recommendations.
        body = _get_recommendations(client, user_id)

    if expect_history_link:
        assert "history_link" in body, (
            f"[{test_id}] Expected 'history_link' key in response for user "
            f"{user_id} after posting {len(interactions)} interaction(s), "
            f"but it was absent. Response: {body}"
        )
        assert body["history_link"] == "/history", (
            f"[{test_id}] Expected history_link='/history' for user {user_id} "
            f"but got history_link={body['history_link']!r}. Response: {body}"
        )
    else:
        history_link = body.get("history_link")
        assert history_link is None, (
            f"[{test_id}] Expected 'history_link' to be absent or None for "
            f"user {user_id} with no interactions, but got "
            f"history_link={history_link!r}. Response: {body}"
        )
