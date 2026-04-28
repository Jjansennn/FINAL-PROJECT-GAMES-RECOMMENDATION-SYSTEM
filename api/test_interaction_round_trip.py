"""
Property 12: Interaction Round-Trip
=====================================
Validates Requirements 25.1, 25.2, 27.5:

    POST /interactions with a valid ``{user_id, app_id, action}`` body,
    then GET /interactions/<user_id> and assert the response contains a
    record with matching ``user_id``, ``app_id``, ``action``, and a
    non-empty ``timestamp``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ (user_id, app_id, action) posted via POST /interactions :
        ∃ record ∈ GET /interactions/<user_id>["data"] such that
            record["user_id"]  == user_id
            record["app_id"]   == app_id
            record["action"]   == action
            record["timestamp"] != ""

This is verified in several ways:

1. A direct round-trip test for each valid action ("play", "buy").

2. A test confirming multiple interactions for the same user are all
   retrievable in a single GET.

3. A test confirming that interactions for different users are isolated —
   user A's interactions do not appear in user B's GET response.

4. A parametrised sweep over varied (user_id, app_id, action) combinations,
   confirming the invariant holds regardless of the input values.

5. Validation tests confirming that invalid POST bodies return 400 and do
   not pollute the interaction log.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Minimal fake datasets (interactions endpoint does not need games/recs data
# for the round-trip property, but the app requires them to start up)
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


def _find_matching_record(
    records: list,
    user_id: int,
    app_id: int,
    action: str,
) -> dict | None:
    """Return the first record in *records* that matches all three fields, or None."""
    for r in records:
        if (
            r.get("user_id") == user_id
            and r.get("app_id") == app_id
            and r.get("action") == action
        ):
            return r
    return None


# ---------------------------------------------------------------------------
# Fixture: fresh Flask test client for each test
# ---------------------------------------------------------------------------


@pytest.fixture()
def client():
    """Yield a Flask test client with a clean interaction log."""
    with _make_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Property 12 — core round-trip tests
# ---------------------------------------------------------------------------


class TestInteractionRoundTrip:
    """Property 12: POST /interactions then GET /interactions/<user_id> returns the record.

    **Validates: Requirements 25.1, 25.2, 27.5**
    """

    def test_round_trip_play_action(self, client):
        """POST action='play' then GET returns a matching record with a non-empty timestamp."""
        user_id, app_id, action = 42, 10, "play"

        # POST the interaction
        post_resp = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": action},
        )
        assert post_resp.status_code == 200, (
            f"Expected HTTP 200 from POST /interactions but got "
            f"{post_resp.status_code}. Body: {post_resp.get_data(as_text=True)}"
        )
        post_body = post_resp.get_json()
        assert post_body["status"] == "success", (
            f"Expected status='success' from POST but got '{post_body['status']}'."
        )

        # GET the interactions for this user
        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200, (
            f"Expected HTTP 200 from GET /interactions/{user_id} but got "
            f"{get_resp.status_code}. Body: {get_resp.get_data(as_text=True)}"
        )
        get_body = get_resp.get_json()
        assert get_body["status"] == "success", (
            f"Expected status='success' from GET but got '{get_body['status']}'."
        )

        # Core property: the posted record must appear in the GET response
        records = get_body["data"]
        assert isinstance(records, list), (
            f"Expected 'data' to be a list, got {type(records)}."
        )
        match = _find_matching_record(records, user_id, app_id, action)
        assert match is not None, (
            f"No record with user_id={user_id}, app_id={app_id}, action={action!r} "
            f"found in GET /interactions/{user_id} response. Records: {records}"
        )

        # Timestamp must be non-empty
        assert match.get("timestamp"), (
            f"Record timestamp is empty or missing. Record: {match}"
        )

    def test_round_trip_buy_action(self, client):
        """POST action='buy' then GET returns a matching record with a non-empty timestamp."""
        user_id, app_id, action = 99, 20, "buy"

        post_resp = client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": action},
        )
        assert post_resp.status_code == 200, (
            f"Expected HTTP 200 from POST /interactions but got "
            f"{post_resp.status_code}. Body: {post_resp.get_data(as_text=True)}"
        )

        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200

        records = get_resp.get_json()["data"]
        match = _find_matching_record(records, user_id, app_id, action)
        assert match is not None, (
            f"No record with user_id={user_id}, app_id={app_id}, action={action!r} "
            f"found in GET /interactions/{user_id} response. Records: {records}"
        )
        assert match.get("timestamp"), (
            f"Record timestamp is empty or missing. Record: {match}"
        )

    def test_post_response_contains_record_fields(self, client):
        """The POST /interactions response data must contain all four record fields."""
        post_resp = client.post(
            "/interactions",
            json={"user_id": 7, "app_id": 30, "action": "play"},
        )
        assert post_resp.status_code == 200
        data = post_resp.get_json()["data"]

        # The POST response data should be the stored record itself
        assert isinstance(data, dict), (
            f"Expected POST response 'data' to be a dict, got {type(data)}."
        )
        for field in ("user_id", "app_id", "action", "timestamp"):
            assert field in data, (
                f"Field '{field}' missing from POST /interactions response data. "
                f"data={data}"
            )
        assert data["timestamp"], "POST response record has an empty timestamp."

    def test_multiple_interactions_same_user_all_retrievable(self, client):
        """All interactions posted for the same user must appear in the GET response."""
        user_id = 55
        interactions = [
            (user_id, 10, "play"),
            (user_id, 20, "buy"),
            (user_id, 30, "play"),
        ]

        for uid, aid, act in interactions:
            resp = client.post(
                "/interactions",
                json={"user_id": uid, "app_id": aid, "action": act},
            )
            assert resp.status_code == 200, (
                f"POST failed for user_id={uid}, app_id={aid}, action={act!r}. "
                f"Body: {resp.get_data(as_text=True)}"
            )

        get_resp = client.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200
        records = get_resp.get_json()["data"]

        # Every posted interaction must be present in the GET response
        for uid, aid, act in interactions:
            match = _find_matching_record(records, uid, aid, act)
            assert match is not None, (
                f"Interaction user_id={uid}, app_id={aid}, action={act!r} not found "
                f"in GET /interactions/{user_id} response. Records: {records}"
            )
            assert match.get("timestamp"), (
                f"Timestamp missing for record user_id={uid}, app_id={aid}, "
                f"action={act!r}. Record: {match}"
            )

    def test_interactions_isolated_between_users(self, client):
        """Interactions posted for user A must not appear in user B's GET response."""
        user_a, user_b = 100, 200

        # Post one interaction for each user
        client.post("/interactions", json={"user_id": user_a, "app_id": 10, "action": "play"})
        client.post("/interactions", json={"user_id": user_b, "app_id": 20, "action": "buy"})

        # User A's GET should not contain user B's record
        resp_a = client.get(f"/interactions/{user_a}")
        records_a = resp_a.get_json()["data"]
        for record in records_a:
            assert record["user_id"] == user_a, (
                f"User B's record appeared in user A's GET response. Record: {record}"
            )

        # User B's GET should not contain user A's record
        resp_b = client.get(f"/interactions/{user_b}")
        records_b = resp_b.get_json()["data"]
        for record in records_b:
            assert record["user_id"] == user_b, (
                f"User A's record appeared in user B's GET response. Record: {record}"
            )

    def test_get_unknown_user_returns_empty_data(self, client):
        """GET /interactions/<user_id> for a user with no interactions returns empty data."""
        get_resp = client.get("/interactions/99999")
        assert get_resp.status_code == 200
        body = get_resp.get_json()
        assert body["status"] == "success", (
            f"Expected status='success' for unknown user, got '{body['status']}'."
        )
        assert body["data"] == [], (
            f"Expected empty data list for unknown user, got {body['data']}."
        )

    def test_response_envelope_keys_post(self, client):
        """POST /interactions response must contain exactly the keys: status, data, message."""
        resp = client.post(
            "/interactions",
            json={"user_id": 1, "app_id": 10, "action": "play"},
        )
        body = resp.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected POST response keys: {set(body.keys())}"
        )

    def test_response_envelope_keys_get(self, client):
        """GET /interactions/<user_id> response must contain exactly: status, data, message."""
        client.post("/interactions", json={"user_id": 1, "app_id": 10, "action": "play"})
        resp = client.get("/interactions/1")
        body = resp.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected GET response keys: {set(body.keys())}"
        )


# ---------------------------------------------------------------------------
# Validation tests — invalid POST bodies must not pollute the log
# ---------------------------------------------------------------------------


class TestInteractionPostValidation:
    """Confirm that invalid POST bodies return 400 and do not add records to the log.

    **Validates: Requirements 25.1**
    """

    def test_missing_user_id_returns_400(self, client):
        """POST without user_id must return HTTP 400."""
        resp = client.post("/interactions", json={"app_id": 10, "action": "play"})
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for missing user_id but got {resp.status_code}."
        )
        body = resp.get_json()
        assert body["status"] == "error"

    def test_missing_app_id_returns_400(self, client):
        """POST without app_id must return HTTP 400."""
        resp = client.post("/interactions", json={"user_id": 1, "action": "play"})
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for missing app_id but got {resp.status_code}."
        )
        body = resp.get_json()
        assert body["status"] == "error"

    def test_missing_action_returns_400(self, client):
        """POST without action must return HTTP 400."""
        resp = client.post("/interactions", json={"user_id": 1, "app_id": 10})
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for missing action but got {resp.status_code}."
        )
        body = resp.get_json()
        assert body["status"] == "error"

    def test_invalid_action_returns_400(self, client):
        """POST with an unrecognised action must return HTTP 400."""
        resp = client.post(
            "/interactions",
            json={"user_id": 1, "app_id": 10, "action": "watch"},
        )
        assert resp.status_code == 400, (
            f"Expected HTTP 400 for invalid action but got {resp.status_code}."
        )
        body = resp.get_json()
        assert body["status"] == "error"

    def test_invalid_post_does_not_add_to_log(self, client):
        """An invalid POST must not add any record to the interaction log."""
        user_id = 777

        # Post an invalid interaction (bad action)
        client.post(
            "/interactions",
            json={"user_id": user_id, "app_id": 10, "action": "invalid_action"},
        )

        # The GET for this user must return an empty list
        get_resp = client.get(f"/interactions/{user_id}")
        records = get_resp.get_json()["data"]
        assert records == [], (
            f"Invalid POST should not have added records, but found: {records}"
        )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 12 across varied (user_id, app_id, action) inputs
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, app_id, action)
PARAMETRISED_CASES = [
    ("play_small_ids",   1,    10,   "play"),
    ("buy_small_ids",    1,    10,   "buy"),
    ("play_large_ids",   99999, 88888, "play"),
    ("buy_large_ids",    99999, 88888, "buy"),
    ("play_user_2",      2,    20,   "play"),
    ("buy_user_3",       3,    30,   "buy"),
    ("play_same_game",   5,    10,   "play"),
    ("buy_same_game",    5,    10,   "buy"),
    ("play_user_100",    100,  999,  "play"),
    ("buy_user_200",     200,  1000, "buy"),
]


@pytest.mark.parametrize(
    "test_id,user_id,app_id,action",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_interaction_round_trip_parametrised(
    test_id: str, user_id: int, app_id: int, action: str
):
    """Property 12 (parametrised): POST then GET returns the matching record.

    **Validates: Requirements 25.1, 25.2, 27.5**

    For each (user_id, app_id, action) combination, assert:
    - POST /interactions returns HTTP 200 with status='success'
    - GET /interactions/<user_id> returns HTTP 200 with status='success'
    - The GET response data contains a record matching user_id, app_id, action
    - That record has a non-empty timestamp
    """
    with _make_client() as c:
        # POST the interaction
        post_resp = c.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": action},
        )

    assert post_resp.status_code == 200, (
        f"[{test_id}] Expected HTTP 200 from POST /interactions but got "
        f"{post_resp.status_code}. Body: {post_resp.get_data(as_text=True)}"
    )
    post_body = post_resp.get_json()
    assert post_body is not None, f"[{test_id}] POST response body is not valid JSON."
    assert post_body["status"] == "success", (
        f"[{test_id}] Expected status='success' from POST but got "
        f"'{post_body['status']}'."
    )

    # GET the interactions for this user — reuse the same client context
    # by re-entering it; since _make_client() reloads the module, we need
    # to use a single client for both POST and GET within the same test.
    with _make_client() as c:
        c.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": action},
        )
        get_resp = c.get(f"/interactions/{user_id}")

    assert get_resp.status_code == 200, (
        f"[{test_id}] Expected HTTP 200 from GET /interactions/{user_id} but got "
        f"{get_resp.status_code}. Body: {get_resp.get_data(as_text=True)}"
    )
    get_body = get_resp.get_json()
    assert get_body is not None, f"[{test_id}] GET response body is not valid JSON."
    assert get_body["status"] == "success", (
        f"[{test_id}] Expected status='success' from GET but got "
        f"'{get_body['status']}'."
    )

    records = get_body["data"]
    assert isinstance(records, list), (
        f"[{test_id}] Expected 'data' to be a list, got {type(records)}."
    )

    # Core property: the posted record must appear in the GET response
    match = _find_matching_record(records, user_id, app_id, action)
    assert match is not None, (
        f"[{test_id}] No record with user_id={user_id}, app_id={app_id}, "
        f"action={action!r} found in GET /interactions/{user_id} response. "
        f"Records: {records}"
    )

    # Timestamp must be non-empty
    assert match.get("timestamp"), (
        f"[{test_id}] Record timestamp is empty or missing. Record: {match}"
    )
