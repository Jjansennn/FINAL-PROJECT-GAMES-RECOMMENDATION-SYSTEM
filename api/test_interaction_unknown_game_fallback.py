"""
Property 18: Unknown Game Fallback
===================================
Validates Requirements 28.6:

    POST an interaction for an ``app_id`` that does not exist in
    ``games_df`` (e.g., ``app_id = 0``).  GET ``/interactions/<user_id>``
    and assert the returned record's ``title`` equals ``"Unknown Game"``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ app_id ∉ games_df["app_id"] :
        ∀ record ∈ GET /interactions/<user_id>["data"]
            where record["app_id"] == app_id :
                record["title"] == "Unknown Game"

This is verified in several ways:

1. A direct test using ``app_id = 0`` (the canonical example from the spec).

2. A parametrised sweep over multiple app_ids that are absent from
   ``games_df``, confirming the invariant holds for any unknown id.

3. A test confirming that known app_ids still resolve to their real title
   when mixed with unknown app_ids in the same interaction log.

4. A test confirming that the ``"Unknown Game"`` fallback is applied
   regardless of the ``action`` value (``play`` vs ``buy``).

5. A test confirming that the response envelope structure is unchanged
   when the fallback is triggered.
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
        "title": [
            "Alpha Game",
            "Beta Game",
            "Gamma Game",
            "Delta Game",
            "Epsilon Game",
        ],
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

# app_ids that are guaranteed NOT to be in FAKE_GAMES_DF
UNKNOWN_APP_IDS = [0, 99, 999, 9999, 99999]

# app_ids that ARE in FAKE_GAMES_DF (for mixed-scenario tests)
KNOWN_APP_IDS = FAKE_GAMES_DF["app_id"].tolist()
KNOWN_TITLES: dict[int, str] = dict(
    zip(FAKE_GAMES_DF["app_id"].tolist(), FAKE_GAMES_DF["title"].tolist())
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


def _post_interaction(client, user_id: int, app_id: int, action: str = "play") -> None:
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


def _get_interactions(client, user_id: int) -> list:
    """GET /interactions/<user_id> and return the data list."""
    resp = client.get(f"/interactions/{user_id}")
    assert resp.status_code == 200, (
        f"GET /interactions/{user_id} returned HTTP {resp.status_code}. "
        f"Body: {resp.get_data(as_text=True)}"
    )
    body = resp.get_json()
    assert body is not None, "Response body is not valid JSON."
    assert body["status"] == "success", (
        f"Expected status='success' but got '{body['status']}'."
    )
    return body["data"]


def _find_record_for_app(records: list, app_id: int) -> dict | None:
    """Return the first record in *records* whose app_id matches, or None."""
    for r in records:
        if r.get("app_id") == app_id:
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
# Property 18 — Unknown Game Fallback tests
# ---------------------------------------------------------------------------


class TestUnknownGameFallback:
    """Property 18: GET /interactions/<user_id> returns title='Unknown Game' for unknown app_ids.

    **Validates: Requirements 28.6**
    """

    def test_app_id_zero_returns_unknown_game(self, client):
        """POST an interaction for app_id=0 (not in games_df); GET returns title='Unknown Game'.

        This is the canonical example from the spec.
        """
        user_id = 1001
        unknown_app_id = 0  # Explicitly specified in the spec

        _post_interaction(client, user_id, unknown_app_id)
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"No record with app_id={unknown_app_id} found in "
            f"GET /interactions/{user_id} response. Records: {records}"
        )

        # Core property: title must be "Unknown Game" for an app_id not in games_df
        assert record.get("title") == "Unknown Game", (
            f"Expected title='Unknown Game' for unknown app_id={unknown_app_id} "
            f"but got title={record.get('title')!r}. Record: {record}"
        )

    def test_unknown_app_id_title_is_string_unknown_game(self, client):
        """The title field for an unknown app_id must be the exact string 'Unknown Game'."""
        user_id = 1002
        unknown_app_id = 0

        _post_interaction(client, user_id, unknown_app_id)
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"No record with app_id={unknown_app_id} found. Records: {records}"
        )

        title = record.get("title")
        assert isinstance(title, str), (
            f"Expected title to be a str but got {type(title)}. Record: {record}"
        )
        assert title == "Unknown Game", (
            f"Expected exact string 'Unknown Game' but got {title!r}. "
            f"Record: {record}"
        )

    def test_unknown_game_fallback_with_play_action(self, client):
        """The 'Unknown Game' fallback applies when action='play'."""
        user_id = 1003
        unknown_app_id = 0

        _post_interaction(client, user_id, unknown_app_id, action="play")
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"No record with app_id={unknown_app_id} found. Records: {records}"
        )
        assert record.get("title") == "Unknown Game", (
            f"Expected title='Unknown Game' for action='play' but got "
            f"title={record.get('title')!r}. Record: {record}"
        )

    def test_unknown_game_fallback_with_buy_action(self, client):
        """The 'Unknown Game' fallback applies when action='buy'."""
        user_id = 1004
        unknown_app_id = 0

        _post_interaction(client, user_id, unknown_app_id, action="buy")
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"No record with app_id={unknown_app_id} found. Records: {records}"
        )
        assert record.get("title") == "Unknown Game", (
            f"Expected title='Unknown Game' for action='buy' but got "
            f"title={record.get('title')!r}. Record: {record}"
        )

    def test_unknown_game_fallback_action_independent(self, client):
        """The 'Unknown Game' fallback is independent of action type.

        Both 'play' and 'buy' interactions for the same unknown app_id
        must each carry title='Unknown Game'.
        """
        user_id = 1005
        unknown_app_id = 0

        _post_interaction(client, user_id, unknown_app_id, action="play")
        _post_interaction(client, user_id, unknown_app_id, action="buy")

        records = _get_interactions(client, user_id)

        matching = [r for r in records if r.get("app_id") == unknown_app_id]
        assert len(matching) == 2, (
            f"Expected 2 records for app_id={unknown_app_id} but found "
            f"{len(matching)}. Records: {records}"
        )
        for record in matching:
            assert record.get("title") == "Unknown Game", (
                f"Expected title='Unknown Game' for action={record.get('action')!r} "
                f"but got title={record.get('title')!r}. Record: {record}"
            )

    def test_mixed_known_and_unknown_app_ids(self, client):
        """Known app_ids resolve to their real titles; unknown app_ids fall back to 'Unknown Game'.

        This confirms the fallback does not corrupt title resolution for
        known games in the same interaction log.
        """
        user_id = 1006
        known_app_id = 10   # "Alpha Game" in FAKE_GAMES_DF
        unknown_app_id = 0  # Not in FAKE_GAMES_DF

        _post_interaction(client, user_id, known_app_id)
        _post_interaction(client, user_id, unknown_app_id)

        records = _get_interactions(client, user_id)

        # Known app_id must resolve to its real title
        known_record = _find_record_for_app(records, known_app_id)
        assert known_record is not None, (
            f"No record for known app_id={known_app_id}. Records: {records}"
        )
        assert known_record.get("title") == KNOWN_TITLES[known_app_id], (
            f"Known app_id={known_app_id}: expected title="
            f"{KNOWN_TITLES[known_app_id]!r} but got "
            f"title={known_record.get('title')!r}."
        )

        # Unknown app_id must fall back to "Unknown Game"
        unknown_record = _find_record_for_app(records, unknown_app_id)
        assert unknown_record is not None, (
            f"No record for unknown app_id={unknown_app_id}. Records: {records}"
        )
        assert unknown_record.get("title") == "Unknown Game", (
            f"Unknown app_id={unknown_app_id}: expected title='Unknown Game' "
            f"but got title={unknown_record.get('title')!r}."
        )

    def test_response_envelope_unchanged_for_unknown_game(self, client):
        """The response envelope structure is unchanged when the fallback is triggered."""
        user_id = 1007
        unknown_app_id = 0

        _post_interaction(client, user_id, unknown_app_id)

        resp = client.get(f"/interactions/{user_id}")
        assert resp.status_code == 200
        body = resp.get_json()

        # Envelope keys must remain exactly {status, data, message}
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response envelope keys: {set(body.keys())}"
        )
        assert body["status"] == "success", (
            f"Expected status='success' but got '{body['status']}'."
        )

        records = body["data"]
        assert isinstance(records, list) and len(records) == 1, (
            f"Expected exactly 1 record but got {len(records)}. Records: {records}"
        )

        record = records[0]
        # The enriched record must contain all standard fields plus title
        for field in ("user_id", "app_id", "action", "timestamp", "title"):
            assert field in record, (
                f"Field '{field}' missing from enriched record. Record: {record}"
            )

        assert record["title"] == "Unknown Game", (
            f"Expected title='Unknown Game' but got {record['title']!r}."
        )

    def test_multiple_unknown_app_ids_all_fallback(self, client):
        """Multiple distinct unknown app_ids all receive title='Unknown Game'."""
        user_id = 1008

        for unknown_app_id in UNKNOWN_APP_IDS:
            _post_interaction(client, user_id, unknown_app_id)

        records = _get_interactions(client, user_id)

        for unknown_app_id in UNKNOWN_APP_IDS:
            record = _find_record_for_app(records, unknown_app_id)
            assert record is not None, (
                f"No record for unknown app_id={unknown_app_id}. Records: {records}"
            )
            assert record.get("title") == "Unknown Game", (
                f"Unknown app_id={unknown_app_id}: expected title='Unknown Game' "
                f"but got title={record.get('title')!r}. Record: {record}"
            )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 18 across multiple unknown app_ids
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, unknown_app_id)
PARAMETRISED_UNKNOWN_CASES = [
    (f"unknown_app_id_{app_id}", 2000 + i, app_id)
    for i, app_id in enumerate(UNKNOWN_APP_IDS)
]


@pytest.mark.parametrize(
    "test_id,user_id,unknown_app_id",
    PARAMETRISED_UNKNOWN_CASES,
    ids=[c[0] for c in PARAMETRISED_UNKNOWN_CASES],
)
def test_unknown_game_fallback_parametrised(
    test_id: str,
    user_id: int,
    unknown_app_id: int,
):
    """Property 18 (parametrised): title='Unknown Game' for any app_id not in games_df.

    **Validates: Requirements 28.6**

    For each unknown app_id, assert:
    - POST /interactions returns HTTP 200 with status='success'
    - GET /interactions/<user_id> returns HTTP 200 with status='success'
    - The returned record for that app_id has title == 'Unknown Game'
    - The title field is a non-empty string
    """
    with _make_client() as c:
        # POST the interaction for the unknown app_id
        post_resp = c.post(
            "/interactions",
            json={"user_id": user_id, "app_id": unknown_app_id, "action": "play"},
        )
        assert post_resp.status_code == 200, (
            f"[{test_id}] POST /interactions failed for user_id={user_id}, "
            f"app_id={unknown_app_id}. Body: {post_resp.get_data(as_text=True)}"
        )
        assert post_resp.get_json()["status"] == "success", (
            f"[{test_id}] Expected status='success' from POST but got "
            f"'{post_resp.get_json()['status']}'."
        )

        # GET the interactions for this user
        get_resp = c.get(f"/interactions/{user_id}")
        assert get_resp.status_code == 200, (
            f"[{test_id}] GET /interactions/{user_id} returned HTTP "
            f"{get_resp.status_code}. Body: {get_resp.get_data(as_text=True)}"
        )

        body = get_resp.get_json()
        assert body is not None, f"[{test_id}] Response body is not valid JSON."
        assert body["status"] == "success", (
            f"[{test_id}] Expected status='success' from GET but got "
            f"'{body['status']}'."
        )

        records = body["data"]
        assert isinstance(records, list), (
            f"[{test_id}] Expected 'data' to be a list, got {type(records)}."
        )

        # Locate the record for this unknown app_id
        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"[{test_id}] No record with app_id={unknown_app_id} found in "
            f"GET /interactions/{user_id} response. Records: {records}"
        )

        # Core property: title must be "Unknown Game"
        actual_title = record.get("title")
        assert actual_title == "Unknown Game", (
            f"[{test_id}] app_id={unknown_app_id}: expected title='Unknown Game' "
            f"but got title={actual_title!r}. Record: {record}"
        )

        # Title must be a non-empty string
        assert isinstance(actual_title, str) and actual_title.strip(), (
            f"[{test_id}] Title for unknown app_id={unknown_app_id} is not a "
            f"non-empty string: {actual_title!r}"
        )
