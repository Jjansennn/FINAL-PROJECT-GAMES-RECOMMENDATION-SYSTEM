"""
Property 16: Action Filter Returns Only Matching Records
=========================================================
Validates Requirements 28.2, 28.3:

    POST a mix of ``"play"`` and ``"buy"`` interactions for the same
    ``user_id``.  For each filter value ``A ∈ {"play", "buy"}``, call
    ``GET /interactions/<user_id>?action=A`` and assert that every
    returned record has ``action == A``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ A ∈ {"play", "buy"} :
        ∀ record ∈ GET /interactions/<user_id>?action=A["data"] :
            record["action"] == A

This is verified in several ways:

1. A direct filter test for each action value after posting a mix of
   both action types.

2. A test confirming that filtering by ``"play"`` excludes all ``"buy"``
   records and vice versa.

3. A test confirming that filtering on a user with only one action type
   returns all records (no false exclusions).

4. A test confirming that filtering on a user with no interactions of
   the requested type returns an empty list.

5. A test confirming that an invalid ``action`` filter value returns 400.

6. A parametrised sweep over varied (user_id, mix of interactions)
   combinations, confirming the invariant holds regardless of input values.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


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
        "user_id": [1, 1, 2, 3],
        "app_id": [10, 20, 30, 40],
        "is_recommended": [1, 1, 1, 0],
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


def _post_interaction(client, user_id: int, app_id: int, action: str) -> None:
    """POST a single interaction and assert it succeeds."""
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
        f"Expected status='success' from POST but got '{body['status']}'."
    )


def _get_filtered(client, user_id: int, action: str):
    """GET /interactions/<user_id>?action=<action> and return the parsed body."""
    resp = client.get(f"/interactions/{user_id}?action={action}")
    assert resp.status_code == 200, (
        f"GET /interactions/{user_id}?action={action} returned "
        f"HTTP {resp.status_code}. Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body is not None, "Response body is not valid JSON."
    assert body["status"] == "success", (
        f"Expected status='success' but got '{body['status']}'."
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
# Property 16 — core action filter tests
# ---------------------------------------------------------------------------


class TestActionFilterReturnsOnlyMatchingRecords:
    """Property 16: GET /interactions/<user_id>?action=A returns only records with action == A.

    **Validates: Requirements 28.2, 28.3**
    """

    def test_filter_play_returns_only_play_records(self, client):
        """After posting a mix of play and buy, ?action=play returns only play records."""
        user_id = 42

        # Post a mix of play and buy interactions
        _post_interaction(client, user_id, 10, "play")
        _post_interaction(client, user_id, 20, "buy")
        _post_interaction(client, user_id, 30, "play")
        _post_interaction(client, user_id, 40, "buy")

        body = _get_filtered(client, user_id, "play")
        records = body["data"]

        assert isinstance(records, list), (
            f"Expected 'data' to be a list, got {type(records)}."
        )
        assert len(records) > 0, (
            "Expected at least one record for ?action=play but got an empty list."
        )

        # Core property: every returned record must have action == "play"
        for record in records:
            assert record.get("action") == "play", (
                f"Record with action={record.get('action')!r} was returned by "
                f"?action=play filter. Record: {record}"
            )

    def test_filter_buy_returns_only_buy_records(self, client):
        """After posting a mix of play and buy, ?action=buy returns only buy records."""
        user_id = 99

        # Post a mix of play and buy interactions
        _post_interaction(client, user_id, 10, "buy")
        _post_interaction(client, user_id, 20, "play")
        _post_interaction(client, user_id, 30, "buy")

        body = _get_filtered(client, user_id, "buy")
        records = body["data"]

        assert isinstance(records, list), (
            f"Expected 'data' to be a list, got {type(records)}."
        )
        assert len(records) > 0, (
            "Expected at least one record for ?action=buy but got an empty list."
        )

        # Core property: every returned record must have action == "buy"
        for record in records:
            assert record.get("action") == "buy", (
                f"Record with action={record.get('action')!r} was returned by "
                f"?action=buy filter. Record: {record}"
            )

    def test_filter_play_excludes_all_buy_records(self, client):
        """?action=play must not include any buy records."""
        user_id = 55

        _post_interaction(client, user_id, 10, "play")
        _post_interaction(client, user_id, 20, "buy")
        _post_interaction(client, user_id, 30, "play")
        _post_interaction(client, user_id, 40, "buy")
        _post_interaction(client, user_id, 50, "play")

        body = _get_filtered(client, user_id, "play")
        records = body["data"]

        buy_records = [r for r in records if r.get("action") == "buy"]
        assert buy_records == [], (
            f"?action=play returned {len(buy_records)} buy record(s) that should "
            f"have been excluded: {buy_records}"
        )

    def test_filter_buy_excludes_all_play_records(self, client):
        """?action=buy must not include any play records."""
        user_id = 77

        _post_interaction(client, user_id, 10, "buy")
        _post_interaction(client, user_id, 20, "play")
        _post_interaction(client, user_id, 30, "buy")
        _post_interaction(client, user_id, 40, "play")

        body = _get_filtered(client, user_id, "buy")
        records = body["data"]

        play_records = [r for r in records if r.get("action") == "play"]
        assert play_records == [], (
            f"?action=buy returned {len(play_records)} play record(s) that should "
            f"have been excluded: {play_records}"
        )

    def test_filter_play_count_matches_posted_play_count(self, client):
        """The number of records returned by ?action=play equals the number of play posts."""
        user_id = 33

        play_interactions = [(10, "play"), (30, "play"), (50, "play")]
        buy_interactions = [(20, "buy"), (40, "buy")]

        for app_id, action in play_interactions + buy_interactions:
            _post_interaction(client, user_id, app_id, action)

        body = _get_filtered(client, user_id, "play")
        records = body["data"]

        assert len(records) == len(play_interactions), (
            f"Expected {len(play_interactions)} play records but got {len(records)}. "
            f"Records: {records}"
        )

    def test_filter_buy_count_matches_posted_buy_count(self, client):
        """The number of records returned by ?action=buy equals the number of buy posts."""
        user_id = 44

        play_interactions = [(10, "play"), (30, "play")]
        buy_interactions = [(20, "buy"), (40, "buy"), (50, "buy")]

        for app_id, action in play_interactions + buy_interactions:
            _post_interaction(client, user_id, app_id, action)

        body = _get_filtered(client, user_id, "buy")
        records = body["data"]

        assert len(records) == len(buy_interactions), (
            f"Expected {len(buy_interactions)} buy records but got {len(records)}. "
            f"Records: {records}"
        )

    def test_filter_play_on_user_with_only_buy_returns_empty(self, client):
        """?action=play for a user who only has buy interactions returns an empty list."""
        user_id = 66

        _post_interaction(client, user_id, 10, "buy")
        _post_interaction(client, user_id, 20, "buy")

        body = _get_filtered(client, user_id, "play")
        records = body["data"]

        assert records == [], (
            f"Expected empty list for ?action=play on a buy-only user, "
            f"but got: {records}"
        )

    def test_filter_buy_on_user_with_only_play_returns_empty(self, client):
        """?action=buy for a user who only has play interactions returns an empty list."""
        user_id = 88

        _post_interaction(client, user_id, 10, "play")
        _post_interaction(client, user_id, 20, "play")
        _post_interaction(client, user_id, 30, "play")

        body = _get_filtered(client, user_id, "buy")
        records = body["data"]

        assert records == [], (
            f"Expected empty list for ?action=buy on a play-only user, "
            f"but got: {records}"
        )

    def test_filter_play_on_user_with_only_play_returns_all(self, client):
        """?action=play for a user who only has play interactions returns all records."""
        user_id = 111

        play_interactions = [(10, "play"), (20, "play"), (30, "play")]
        for app_id, action in play_interactions:
            _post_interaction(client, user_id, app_id, action)

        body = _get_filtered(client, user_id, "play")
        records = body["data"]

        assert len(records) == len(play_interactions), (
            f"Expected {len(play_interactions)} records for a play-only user "
            f"with ?action=play, but got {len(records)}. Records: {records}"
        )
        for record in records:
            assert record.get("action") == "play", (
                f"Unexpected action in record: {record}"
            )

    def test_both_filters_together_cover_all_records(self, client):
        """The union of ?action=play and ?action=buy results equals the unfiltered result."""
        user_id = 222

        interactions = [
            (10, "play"),
            (20, "buy"),
            (30, "play"),
            (40, "buy"),
            (50, "play"),
        ]
        for app_id, action in interactions:
            _post_interaction(client, user_id, app_id, action)

        # Unfiltered
        resp_all = client.get(f"/interactions/{user_id}")
        assert resp_all.status_code == 200
        all_records = resp_all.get_json()["data"]

        # Filtered
        play_records = _get_filtered(client, user_id, "play")["data"]
        buy_records = _get_filtered(client, user_id, "buy")["data"]

        combined_app_ids = sorted(
            [r["app_id"] for r in play_records] + [r["app_id"] for r in buy_records]
        )
        all_app_ids = sorted([r["app_id"] for r in all_records])

        assert combined_app_ids == all_app_ids, (
            f"Union of play+buy filtered results does not match unfiltered results. "
            f"play app_ids={[r['app_id'] for r in play_records]}, "
            f"buy app_ids={[r['app_id'] for r in buy_records]}, "
            f"all app_ids={all_app_ids}"
        )

    def test_invalid_action_filter_returns_400(self, client):
        """?action=<invalid> must return HTTP 400 with status='error'."""
        user_id = 333

        _post_interaction(client, user_id, 10, "play")

        resp = client.get(f"/interactions/{user_id}?action=watch")
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for invalid action filter but got {resp.status_code}. "
            f"Body: {resp.get_data(as_text=True)}"
        )
        body = resp.get_json()
        assert body["status"] == "error", (
            f"Expected status='error' for invalid action filter but got "
            f"'{body['status']}'."
        )

    def test_filter_does_not_affect_other_users(self, client):
        """Filtering interactions for user A must not affect user B's results."""
        user_a, user_b = 500, 600

        _post_interaction(client, user_a, 10, "play")
        _post_interaction(client, user_a, 20, "buy")
        _post_interaction(client, user_b, 30, "play")
        _post_interaction(client, user_b, 40, "buy")

        # Filter user A's play records
        play_a = _get_filtered(client, user_a, "play")["data"]
        for record in play_a:
            assert record["user_id"] == user_a, (
                f"User B's record appeared in user A's filtered results: {record}"
            )
            assert record["action"] == "play", (
                f"Non-play record in user A's ?action=play results: {record}"
            )

        # Filter user B's buy records
        buy_b = _get_filtered(client, user_b, "buy")["data"]
        for record in buy_b:
            assert record["user_id"] == user_b, (
                f"User A's record appeared in user B's filtered results: {record}"
            )
            assert record["action"] == "buy", (
                f"Non-buy record in user B's ?action=buy results: {record}"
            )

    def test_response_envelope_keys_with_filter(self, client):
        """GET /interactions/<user_id>?action=play response must have keys: status, data, message."""
        user_id = 777

        _post_interaction(client, user_id, 10, "play")

        resp = client.get(f"/interactions/{user_id}?action=play")
        assert resp.status_code == 200
        body = resp.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response keys: {set(body.keys())}"
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 16 across varied inputs
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, interactions_to_post, filter_action, expected_count)
# interactions_to_post: list of (app_id, action) tuples
PARAMETRISED_CASES = [
    (
        "equal_mix_filter_play",
        1001,
        [(10, "play"), (20, "buy"), (30, "play"), (40, "buy")],
        "play",
        2,
    ),
    (
        "equal_mix_filter_buy",
        1002,
        [(10, "play"), (20, "buy"), (30, "play"), (40, "buy")],
        "buy",
        2,
    ),
    (
        "more_plays_filter_play",
        1003,
        [(10, "play"), (20, "play"), (30, "play"), (40, "buy")],
        "play",
        3,
    ),
    (
        "more_plays_filter_buy",
        1004,
        [(10, "play"), (20, "play"), (30, "play"), (40, "buy")],
        "buy",
        1,
    ),
    (
        "more_buys_filter_buy",
        1005,
        [(10, "buy"), (20, "buy"), (30, "buy"), (40, "play")],
        "buy",
        3,
    ),
    (
        "more_buys_filter_play",
        1006,
        [(10, "buy"), (20, "buy"), (30, "buy"), (40, "play")],
        "play",
        1,
    ),
    (
        "single_play_filter_play",
        1007,
        [(10, "play")],
        "play",
        1,
    ),
    (
        "single_buy_filter_buy",
        1008,
        [(10, "buy")],
        "buy",
        1,
    ),
    (
        "single_play_filter_buy_empty",
        1009,
        [(10, "play")],
        "buy",
        0,
    ),
    (
        "single_buy_filter_play_empty",
        1010,
        [(10, "buy")],
        "play",
        0,
    ),
    (
        "large_user_id_filter_play",
        99999,
        [(10, "play"), (20, "buy"), (30, "play")],
        "play",
        2,
    ),
    (
        "large_user_id_filter_buy",
        88888,
        [(10, "buy"), (20, "play"), (30, "buy"), (40, "buy")],
        "buy",
        3,
    ),
]


@pytest.mark.parametrize(
    "test_id,user_id,interactions,filter_action,expected_count",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_action_filter_parametrised(
    test_id: str,
    user_id: int,
    interactions: list,
    filter_action: str,
    expected_count: int,
):
    """Property 16 (parametrised): ?action=A returns only records with action == A.

    **Validates: Requirements 28.2, 28.3**

    For each (user_id, interactions, filter_action) combination, assert:
    - All POSTs return HTTP 200 with status='success'
    - GET /interactions/<user_id>?action=<filter_action> returns HTTP 200
    - Every returned record has action == filter_action
    - The count of returned records equals expected_count
    """
    with _make_client() as c:
        # Post all interactions
        for app_id, action in interactions:
            resp = c.post(
                "/interactions",
                json={"user_id": user_id, "app_id": app_id, "action": action},
            )
            assert resp.status_code == 200, (
                f"[{test_id}] POST failed for user_id={user_id}, app_id={app_id}, "
                f"action={action!r}. Body: {resp.get_data(as_text=True)}"
            )

        # GET with action filter
        get_resp = c.get(f"/interactions/{user_id}?action={filter_action}")
        assert get_resp.status_code == 200, (
            f"[{test_id}] GET /interactions/{user_id}?action={filter_action} "
            f"returned HTTP {get_resp.status_code}. "
            f"Body: {get_resp.get_data(as_text=True)}"
        )

        body = get_resp.get_json()
        assert body is not None, f"[{test_id}] Response body is not valid JSON."
        assert body["status"] == "success", (
            f"[{test_id}] Expected status='success' but got '{body['status']}'."
        )

        records = body["data"]
        assert isinstance(records, list), (
            f"[{test_id}] Expected 'data' to be a list, got {type(records)}."
        )

        # Core property: every returned record must have action == filter_action
        for record in records:
            assert record.get("action") == filter_action, (
                f"[{test_id}] Record with action={record.get('action')!r} was "
                f"returned by ?action={filter_action} filter. Record: {record}"
            )

        # Count check
        assert len(records) == expected_count, (
            f"[{test_id}] Expected {expected_count} record(s) for "
            f"?action={filter_action} but got {len(records)}. Records: {records}"
        )
