"""
Property 20: History Count Accuracy
=====================================
Validates Requirements 29.7:

    For a user with N total recorded interactions, assert the total count
    of records in the ``data`` array returned by
    ``GET /interactions/<user_id>`` equals N.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ N ∈ [1, 20], ∀ unique user_id :
        After POSTing exactly N valid interactions for that user,
        len(GET /interactions/<user_id>["data"]) == N

This is verified using Hypothesis to generate random N values and unique
user IDs, ensuring the count invariant holds across a wide range of inputs.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis import strategies as st


# ---------------------------------------------------------------------------
# Minimal fake datasets
# ---------------------------------------------------------------------------

FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40, 50],
        "title": ["Alpha Game", "Beta Game", "Gamma Game", "Delta Game", "Epsilon Game"],
        "positive_ratio": [90.0, 75.0, 55.0, 82.0, 68.0],
        "price_final": [9.99, 0.0, 14.99, 0.0, 4.99],
        "date_release": [
            "2020-01-01",
            "2021-06-15",
            "2022-03-10",
            "2019-11-20",
            "2023-07-04",
        ],
    }
)

FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2],
        "app_id": [10, 20, 30],
        "is_recommended": [1, 1, 1],
    }
)

# Valid app_ids available in the fake dataset
VALID_APP_IDS = [10, 20, 30, 40, 50]

# Valid action values
VALID_ACTIONS = ["play", "buy"]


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


def _make_client():
    """Return a Flask test client with all artefacts replaced by fakes.

    The interaction_log is reset to an empty list on each call so that
    tests do not bleed state into one another.
    """
    # Reload the app module fresh to avoid state bleed between tests
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models
    app_module.models["svd"] = _make_fake_svd()
    app_module.models["cosine_sim"] = np.eye(5)
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames
    app_module.games_df = FAKE_GAMES_DF.copy()
    app_module.recommendations_df = FAKE_RECS_DF.copy()
    app_module.metadata_by_id = {}

    # Reset the in-memory interaction log so each test starts clean
    app_module.interaction_log.clear()

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


# ---------------------------------------------------------------------------
# Hypothesis strategies
# ---------------------------------------------------------------------------

# Generate a unique user_id in a large range to avoid cross-test contamination.
# We use integers well above the fake dataset's user IDs (1, 2) to avoid
# any accidental overlap with training data.
user_id_strategy = st.integers(min_value=100_000, max_value=999_999_999)

# Generate N (number of interactions) between 1 and 20 inclusive
n_interactions_strategy = st.integers(min_value=1, max_value=20)

# Generate a list of (app_id, action) pairs of length N
def interactions_strategy(n: int):
    """Return a strategy that generates exactly N (app_id, action) pairs."""
    return st.lists(
        st.tuples(
            st.sampled_from(VALID_APP_IDS),
            st.sampled_from(VALID_ACTIONS),
        ),
        min_size=n,
        max_size=n,
    )


# ---------------------------------------------------------------------------
# Property 20 — History Count Accuracy
# ---------------------------------------------------------------------------


class TestHistoryCountAccuracy:
    """Property 20: len(GET /interactions/<user_id>["data"]) == N after N POSTs.

    **Validates: Requirements 29.7**
    """

    @given(
        user_id=user_id_strategy,
        n=n_interactions_strategy,
    )
    @settings(
        max_examples=30,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    def test_history_count_equals_posted_count(self, user_id: int, n: int):
        """POST exactly N interactions for a unique user; GET must return exactly N records.

        **Validates: Requirements 29.7**

        For any N in [1, 20] and any unique user_id, after recording N
        interactions via POST /interactions, the GET /interactions/<user_id>
        response must contain exactly N records in its ``data`` array.
        """
        # Build N interactions using the drawn user_id and cycling through
        # valid (app_id, action) combinations to avoid duplicates where possible.
        interactions = []
        for i in range(n):
            app_id = VALID_APP_IDS[i % len(VALID_APP_IDS)]
            action = VALID_ACTIONS[i % len(VALID_ACTIONS)]
            interactions.append((app_id, action))

        with _make_client() as client:
            # POST exactly N interactions for this user
            for app_id, action in interactions:
                post_resp = client.post(
                    "/interactions",
                    json={"user_id": user_id, "app_id": app_id, "action": action},
                )
                assert post_resp.status_code == 200, (
                    f"POST /interactions failed for user_id={user_id}, "
                    f"app_id={app_id}, action={action!r}. "
                    f"Body: {post_resp.get_data(as_text=True)}"
                )
                post_body = post_resp.get_json()
                assert post_body["status"] == "success", (
                    f"Expected status='success' from POST but got "
                    f"'{post_body['status']}'."
                )

            # GET all interactions for this user
            get_resp = client.get(f"/interactions/{user_id}")
            assert get_resp.status_code == 200, (
                f"GET /interactions/{user_id} failed. "
                f"Body: {get_resp.get_data(as_text=True)}"
            )
            get_body = get_resp.get_json()
            assert get_body["status"] == "success", (
                f"Expected status='success' from GET but got "
                f"'{get_body['status']}'."
            )

            records = get_body["data"]
            assert isinstance(records, list), (
                f"Expected 'data' to be a list, got {type(records)}."
            )

            # Core property: the count of returned records must equal N
            assert len(records) == n, (
                f"Expected {n} record(s) in GET /interactions/{user_id} "
                f"after posting {n} interaction(s), but got {len(records)}. "
                f"Records: {records}"
            )

    @given(
        user_id=user_id_strategy,
        interactions=st.lists(
            st.tuples(
                st.sampled_from(VALID_APP_IDS),
                st.sampled_from(VALID_ACTIONS),
            ),
            min_size=1,
            max_size=20,
        ),
    )
    @settings(
        max_examples=30,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
    )
    def test_history_count_with_random_interactions(self, user_id: int, interactions: list):
        """POST a randomly generated list of interactions; GET must return the same count.

        **Validates: Requirements 29.7**

        For any list of 1–20 valid interactions, the count of records
        returned by GET /interactions/<user_id> must equal the number of
        interactions posted.
        """
        n = len(interactions)

        with _make_client() as client:
            # POST all interactions
            for app_id, action in interactions:
                post_resp = client.post(
                    "/interactions",
                    json={"user_id": user_id, "app_id": app_id, "action": action},
                )
                assert post_resp.status_code == 200, (
                    f"POST /interactions failed for user_id={user_id}, "
                    f"app_id={app_id}, action={action!r}. "
                    f"Body: {post_resp.get_data(as_text=True)}"
                )

            # GET and verify count
            get_resp = client.get(f"/interactions/{user_id}")
            assert get_resp.status_code == 200, (
                f"GET /interactions/{user_id} failed. "
                f"Body: {get_resp.get_data(as_text=True)}"
            )
            get_body = get_resp.get_json()
            assert get_body["status"] == "success"

            records = get_body["data"]
            assert isinstance(records, list), (
                f"Expected 'data' to be a list, got {type(records)}."
            )

            # Core property: count must equal the number of posted interactions
            assert len(records) == n, (
                f"Expected {n} record(s) in GET /interactions/{user_id} "
                f"after posting {n} interaction(s), but got {len(records)}. "
                f"Records: {records}"
            )

    def test_history_count_single_interaction(self):
        """POST 1 interaction; GET must return exactly 1 record.

        **Validates: Requirements 29.7**
        """
        user_id = 500_001

        with _make_client() as client:
            post_resp = client.post(
                "/interactions",
                json={"user_id": user_id, "app_id": 10, "action": "play"},
            )
            assert post_resp.status_code == 200

            get_resp = client.get(f"/interactions/{user_id}")
            assert get_resp.status_code == 200
            records = get_resp.get_json()["data"]

            assert len(records) == 1, (
                f"Expected 1 record after 1 POST, but got {len(records)}. "
                f"Records: {records}"
            )

    def test_history_count_zero_for_unknown_user(self):
        """GET for a user with no interactions must return 0 records.

        **Validates: Requirements 29.7**
        """
        user_id = 999_999_998  # A user who has never posted

        with _make_client() as client:
            get_resp = client.get(f"/interactions/{user_id}")
            assert get_resp.status_code == 200
            body = get_resp.get_json()
            assert body["status"] == "success"
            records = body["data"]

            assert len(records) == 0, (
                f"Expected 0 records for a user with no interactions, "
                f"but got {len(records)}. Records: {records}"
            )

    def test_history_count_isolated_between_users(self):
        """Interactions for user A must not inflate user B's count.

        **Validates: Requirements 29.7**
        """
        user_a, user_b = 600_001, 600_002

        with _make_client() as client:
            # Post 3 interactions for user A
            for app_id in [10, 20, 30]:
                client.post(
                    "/interactions",
                    json={"user_id": user_a, "app_id": app_id, "action": "play"},
                )

            # Post 2 interactions for user B
            for app_id in [40, 50]:
                client.post(
                    "/interactions",
                    json={"user_id": user_b, "app_id": app_id, "action": "buy"},
                )

            # User A must have exactly 3 records
            resp_a = client.get(f"/interactions/{user_a}")
            records_a = resp_a.get_json()["data"]
            assert len(records_a) == 3, (
                f"Expected 3 records for user A, got {len(records_a)}. "
                f"Records: {records_a}"
            )

            # User B must have exactly 2 records
            resp_b = client.get(f"/interactions/{user_b}")
            records_b = resp_b.get_json()["data"]
            assert len(records_b) == 2, (
                f"Expected 2 records for user B, got {len(records_b)}. "
                f"Records: {records_b}"
            )
