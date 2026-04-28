"""
Property 13: Interaction Log Descending Timestamp Order
========================================================
Validates Requirements 25.5, 27.5:

    POST two or more interactions for the same ``user_id``, then
    GET ``/interactions/<user_id>`` and assert that for every consecutive
    pair of records the earlier index has a timestamp that is greater than
    or equal to the later index:

        result[i]['timestamp'] >= result[i+1]['timestamp']   for all i

This ensures the endpoint returns interactions in descending chronological
order (most-recent first).

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ sequence of N interactions posted for the same user_id :
        GET /interactions/<user_id>["data"] is sorted in descending
        timestamp order, i.e.
            data[0]["timestamp"] >= data[1]["timestamp"] >= ... >= data[N-1]["timestamp"]

This is verified in several ways:

1. Two interactions posted sequentially — the later-posted record must
   appear first (or at the same position if timestamps are equal).

2. Three interactions posted sequentially — full descending order check.

3. A parametrised sweep over varied user IDs and interaction counts,
   confirming the invariant holds regardless of the specific values.

4. A single-interaction edge case — a list of length 1 is trivially sorted.

5. A cross-user isolation check — ordering for user A is unaffected by
   interactions posted for user B.
"""

import sys
import time
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Minimal fake datasets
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
        "user_id": [1, 1, 2],
        "app_id": [10, 20, 30],
        "is_recommended": [1, 1, 1],
    }
)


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
    app_module.models["cosine_sim"] = np.eye(3)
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


def _assert_descending_timestamp_order(records: list, context: str = "") -> None:
    """Assert that *records* are sorted in descending timestamp order.

    For every consecutive pair (records[i], records[i+1]) we require:
        records[i]['timestamp'] >= records[i+1]['timestamp']

    Parameters
    ----------
    records:
        The list of interaction dicts returned by GET /interactions/<user_id>.
    context:
        Optional string included in assertion messages for easier debugging.
    """
    prefix = f"[{context}] " if context else ""
    for i in range(len(records) - 1):
        ts_current = records[i].get("timestamp", "")
        ts_next = records[i + 1].get("timestamp", "")

        assert ts_current and ts_next, (
            f"{prefix}Record at index {i} or {i + 1} has an empty timestamp. "
            f"records[{i}]={records[i]}, records[{i + 1}]={records[i + 1]}"
        )

        assert ts_current >= ts_next, (
            f"{prefix}Timestamp order violation at indices ({i}, {i + 1}): "
            f"records[{i}]['timestamp']={ts_current!r} < "
            f"records[{i + 1}]['timestamp']={ts_next!r}. "
            f"Full records: {records}"
        )


# ---------------------------------------------------------------------------
# Fixture: fresh Flask test client for each test
# ---------------------------------------------------------------------------


@pytest.fixture()
def client():
    """Yield a Flask test client with a clean interaction log."""
    with _make_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Property 13 — descending timestamp order tests
# ---------------------------------------------------------------------------


class TestInteractionTimestampOrder:
    """Property 13: GET /interactions/<user_id> returns records in descending timestamp order.

    **Validates: Requirements 25.5, 27.5**
    """

    def test_two_interactions_descending_order(self, client):
        """POST two interactions sequentially; GET must return them in descending order."""
        user_id = 42

        # Post first interaction
        resp1 = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 10, "action": "play"},
        )
        assert resp1.status_code == 200, (
            f"First POST failed. Body: {resp1.get_data(as_text=True)}"
        )

        # Small sleep to ensure distinct timestamps when the server clock
        # has second-level resolution (ISO 8601 format).
        time.sleep(1.1)

        # Post second interaction
        resp2 = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 20, "action": "buy"},
        )
        assert resp2.status_code == 200, (
            f"Second POST failed. Body: {resp2.get_data(as_text=True)}"
        )

        # GET and verify order
        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200, (
            f"GET /interactions/{user_id} failed. "
            f"Body: {get_resp.get_data(as_text=True)}"
        )
        body = get_resp.get_json()
        assert body["status"] == "success", (
            f"Expected status='success', got '{body['status']}'."
        )

        records = body["data"]
        assert isinstance(records, list), (
            f"Expected 'data' to be a list, got {type(records)}."
        )
        assert len(records) == 2, (
            f"Expected 2 records for user {user_id}, got {len(records)}. "
            f"Records: {records}"
        )

        _assert_descending_timestamp_order(records, context="two_interactions")

    def test_three_interactions_descending_order(self, client):
        """POST three interactions sequentially; GET must return all three in descending order."""
        user_id = 55

        interactions = [
            (user_id, 10, "play"),
            (user_id, 20, "buy"),
            (user_id, 30, "play"),
        ]

        for i, (uid, aid, act) in enumerate(interactions):
            resp = client.post(
                "/interactions",
                json={"user_id": uid, "app_id": aid, "action": act},
            )
            assert resp.status_code == 200, (
                f"POST #{i + 1} failed for user_id={uid}, app_id={aid}, "
                f"action={act!r}. Body: {resp.get_data(as_text=True)}"
            )
            if i < len(interactions) - 1:
                # Sleep between posts to ensure distinct timestamps
                time.sleep(1.1)

        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200, (
            f"GET /interactions/{user_id} failed. "
            f"Body: {get_resp.get_data(as_text=True)}"
        )
        body = get_resp.get_json()
        assert body["status"] == "success"

        records = body["data"]
        assert len(records) == 3, (
            f"Expected 3 records for user {user_id}, got {len(records)}. "
            f"Records: {records}"
        )

        _assert_descending_timestamp_order(records, context="three_interactions")

    def test_single_interaction_trivially_ordered(self, client):
        """A single interaction is trivially in descending order (no pairs to compare)."""
        user_id = 7

        resp = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 10, "action": "play"},
        )
        assert resp.status_code == 200

        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200
        records = get_resp.get_json()["data"]

        assert len(records) == 1, (
            f"Expected 1 record for user {user_id}, got {len(records)}."
        )
        # A single-element list has no consecutive pairs — trivially sorted.
        _assert_descending_timestamp_order(records, context="single_interaction")

    def test_ordering_unaffected_by_other_users(self, client):
        """Interactions from other users must not disrupt the ordering for user A."""
        user_a, user_b = 100, 200

        # Post for user A
        client.post("/interactions", json={"user_id": user_a, "app_id": 10, "action": "play"})
        time.sleep(1.1)

        # Interleave a post for user B
        client.post("/interactions", json={"user_id": user_b, "app_id": 20, "action": "buy"})
        time.sleep(1.1)

        # Post a second interaction for user A
        client.post("/interactions", json={"user_id": user_a, "app_id": 30, "action": "buy"})

        # Verify user A's records are in descending order
        get_resp = client.get(f"/interactions/{user_a}")
        assert get_resp.status_code == 200
        records_a = get_resp.get_json()["data"]

        assert len(records_a) == 2, (
            f"Expected 2 records for user {user_a}, got {len(records_a)}. "
            f"Records: {records_a}"
        )
        _assert_descending_timestamp_order(records_a, context="user_a_ordering")

        # Verify user B's single record is also fine
        get_resp_b = client.get(f"/interactions/{user_b}")
        assert get_resp_b.status_code == 200
        records_b = get_resp_b.get_json()["data"]
        assert len(records_b) == 1, (
            f"Expected 1 record for user {user_b}, got {len(records_b)}."
        )
        _assert_descending_timestamp_order(records_b, context="user_b_ordering")

    def test_most_recent_interaction_is_first(self, client):
        """The most recently posted interaction must appear at index 0 in the GET response."""
        user_id = 88

        # Post first (older) interaction
        client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 10, "action": "play"},
        )
        time.sleep(1.1)

        # Post second (newer) interaction
        client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 20, "action": "buy"},
        )

        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200
        records = get_resp.get_json()["data"]

        assert len(records) == 2, (
            f"Expected 2 records for user {user_id}, got {len(records)}."
        )

        # The most recently posted interaction (app_id=20, action='buy') must be first
        first = records[0]
        assert first["app_id"] == 20 and first["action"] == "buy", (
            f"Expected the most recent interaction (app_id=20, action='buy') at "
            f"index 0, but got: {first}. Full records: {records}"
        )

        # Full descending order check
        _assert_descending_timestamp_order(records, context="most_recent_first")

    def test_response_envelope_contains_required_keys(self, client):
        """GET /interactions/<user_id> response must contain exactly: status, data, message."""
        user_id = 33
        client.post("/interactions", json={"user_id": user_id, "app_id": 10, "action": "play"})

        resp = client.get(f"/interactions/{user_id}")
        body = resp.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response keys: {set(body.keys())}"
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 13 across varied user IDs and counts
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, app_ids_and_actions)
# app_ids_and_actions is a list of (app_id, action) tuples to post in order.
PARAMETRISED_CASES = [
    (
        "user_1_two_plays",
        1,
        [(10, "play"), (20, "play")],
    ),
    (
        "user_2_play_then_buy",
        2,
        [(10, "play"), (30, "buy")],
    ),
    (
        "user_3_buy_then_play",
        3,
        [(20, "buy"), (10, "play")],
    ),
    (
        "user_99_three_interactions",
        99,
        [(10, "play"), (20, "buy"), (30, "play")],
    ),
    (
        "user_1000_two_buys",
        1000,
        [(10, "buy"), (20, "buy")],
    ),
    (
        "user_large_id_two_interactions",
        99999,
        [(10, "play"), (20, "buy")],
    ),
]


@pytest.mark.parametrize(
    "test_id,user_id,interactions",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_timestamp_order_parametrised(
    test_id: str,
    user_id: int,
    interactions: list,
):
    """Property 13 (parametrised): GET /interactions/<user_id> is in descending timestamp order.

    **Validates: Requirements 25.5, 27.5**

    For each (user_id, interactions) combination, assert:
    - All POSTs return HTTP 200 with status='success'
    - GET /interactions/<user_id> returns HTTP 200 with status='success'
    - The returned records are sorted in descending timestamp order
    - The number of returned records equals the number of posted interactions
    """
    with _make_client() as c:
        # Post all interactions with a small sleep between each to ensure
        # distinct timestamps at second-level ISO 8601 resolution.
        for i, (app_id, action) in enumerate(interactions):
            resp = c.post(
                "/interactions",
                json={"user_id": user_id, "app_id": app_id, "action": action},
            )
            assert resp.status_code == 200, (
                f"[{test_id}] POST #{i + 1} failed for user_id={user_id}, "
                f"app_id={app_id}, action={action!r}. "
                f"Body: {resp.get_data(as_text=True)}"
            )
            post_body = resp.get_json()
            assert post_body["status"] == "success", (
                f"[{test_id}] Expected status='success' from POST #{i + 1} but "
                f"got '{post_body['status']}'."
            )
            if i < len(interactions) - 1:
                time.sleep(1.1)

        # GET and verify
        get_resp = c.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200, (
            f"[{test_id}] GET /interactions/{user_id} failed. "
            f"Body: {get_resp.get_data(as_text=True)}"
        )
        get_body = get_resp.get_json()
        assert get_body["status"] == "success", (
            f"[{test_id}] Expected status='success' from GET but got "
            f"'{get_body['status']}'."
        )

        records = get_body["data"]
        assert isinstance(records, list), (
            f"[{test_id}] Expected 'data' to be a list, got {type(records)}."
        )
        assert len(records) == len(interactions), (
            f"[{test_id}] Expected {len(interactions)} records for user {user_id}, "
            f"got {len(records)}. Records: {records}"
        )

        # Core property: records must be in descending timestamp order
        _assert_descending_timestamp_order(records, context=test_id)
