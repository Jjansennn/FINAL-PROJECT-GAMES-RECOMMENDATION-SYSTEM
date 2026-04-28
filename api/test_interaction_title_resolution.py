"""
Property 17: Title Resolution for Known Games
==============================================
Validates Requirements 28.1:

    POST an interaction for an ``app_id`` known to exist in ``games_df``.
    GET ``/interactions/<user_id>`` and assert the returned record's
    ``title`` matches the title stored in ``games_df`` for that ``app_id``.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ app_id ∈ games_df["app_id"] :
        ∀ record ∈ GET /interactions/<user_id>["data"]
            where record["app_id"] == app_id :
                record["title"] == games_df.loc[games_df["app_id"] == app_id, "title"].iloc[0]

This is verified in several ways:

1. A direct title-resolution test for each known app_id in the fake
   games_df, confirming the title field matches exactly.

2. A test confirming that multiple interactions for the same user each
   carry the correct title for their respective app_id.

3. A test confirming that the title field is present on every returned
   record (not missing or None).

4. A test confirming that an interaction for an app_id NOT in games_df
   falls back to ``"Unknown Game"`` rather than raising an error.

5. A parametrised sweep over all (user_id, app_id) combinations in the
   fake dataset, confirming the invariant holds regardless of input values.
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

# Build a convenient lookup: app_id -> expected title
EXPECTED_TITLES: dict[int, str] = dict(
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
# Property 17 — core title resolution tests
# ---------------------------------------------------------------------------


class TestTitleResolutionForKnownGames:
    """Property 17: GET /interactions/<user_id> enriches records with the correct title.

    **Validates: Requirements 28.1**
    """

    def test_title_matches_games_df_for_known_app_id(self, client):
        """POST an interaction for a known app_id; GET returns a record with the correct title."""
        user_id = 42
        app_id = 10  # "Alpha Game" in FAKE_GAMES_DF
        expected_title = EXPECTED_TITLES[app_id]

        _post_interaction(client, user_id, app_id)
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, app_id)
        assert record is not None, (
            f"No record with app_id={app_id} found in GET /interactions/{user_id} "
            f"response. Records: {records}"
        )

        # Core property: title must match games_df
        assert record.get("title") == expected_title, (
            f"Expected title={expected_title!r} for app_id={app_id} but got "
            f"title={record.get('title')!r}. Record: {record}"
        )

    def test_title_present_on_every_record(self, client):
        """Every record returned by GET /interactions/<user_id> must have a non-None title field."""
        user_id = 55

        for app_id in FAKE_GAMES_DF["app_id"].tolist():
            _post_interaction(client, user_id, app_id)

        records = _get_interactions(client, user_id)

        assert len(records) > 0, "Expected at least one record but got an empty list."
        for record in records:
            assert "title" in record, (
                f"Record is missing the 'title' field. Record: {record}"
            )
            assert record["title"] is not None, (
                f"Record has a None 'title'. Record: {record}"
            )

    def test_each_app_id_resolves_to_its_own_title(self, client):
        """Multiple interactions for different app_ids each resolve to their own title."""
        user_id = 77

        # Post one interaction per known app_id
        for app_id in FAKE_GAMES_DF["app_id"].tolist():
            _post_interaction(client, user_id, app_id)

        records = _get_interactions(client, user_id)

        # Verify every posted app_id has the correct title in the response
        for app_id, expected_title in EXPECTED_TITLES.items():
            record = _find_record_for_app(records, app_id)
            assert record is not None, (
                f"No record found for app_id={app_id} in GET /interactions/{user_id}. "
                f"Records: {records}"
            )
            assert record.get("title") == expected_title, (
                f"app_id={app_id}: expected title={expected_title!r} but got "
                f"title={record.get('title')!r}. Record: {record}"
            )

    def test_title_is_string_not_empty(self, client):
        """The title field for a known app_id must be a non-empty string."""
        user_id = 88
        app_id = 20  # "Beta Game"

        _post_interaction(client, user_id, app_id)
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, app_id)
        assert record is not None, (
            f"No record with app_id={app_id} found. Records: {records}"
        )

        title = record.get("title")
        assert isinstance(title, str), (
            f"Expected title to be a str but got {type(title)}. Record: {record}"
        )
        assert title.strip() != "", (
            f"Expected a non-empty title for app_id={app_id} but got an empty "
            f"string. Record: {record}"
        )

    def test_title_unchanged_by_action_type(self, client):
        """Title resolution is independent of the action value (play vs buy)."""
        user_id = 99
        app_id = 30  # "Gamma Game"
        expected_title = EXPECTED_TITLES[app_id]

        # Post the same app_id with both action types
        _post_interaction(client, user_id, app_id, action="play")
        _post_interaction(client, user_id, app_id, action="buy")

        records = _get_interactions(client, user_id)

        # Both records should carry the same correct title
        matching = [r for r in records if r.get("app_id") == app_id]
        assert len(matching) == 2, (
            f"Expected 2 records for app_id={app_id} but found {len(matching)}. "
            f"Records: {records}"
        )
        for record in matching:
            assert record.get("title") == expected_title, (
                f"Expected title={expected_title!r} for app_id={app_id} "
                f"(action={record.get('action')!r}) but got "
                f"title={record.get('title')!r}. Record: {record}"
            )

    def test_unknown_app_id_falls_back_to_unknown_game(self, client):
        """POST an interaction for an app_id not in games_df; GET returns title='Unknown Game'."""
        user_id = 111
        unknown_app_id = 99999  # Not in FAKE_GAMES_DF

        _post_interaction(client, user_id, unknown_app_id)
        records = _get_interactions(client, user_id)

        record = _find_record_for_app(records, unknown_app_id)
        assert record is not None, (
            f"No record with app_id={unknown_app_id} found. Records: {records}"
        )

        assert record.get("title") == "Unknown Game", (
            f"Expected title='Unknown Game' for unknown app_id={unknown_app_id} "
            f"but got title={record.get('title')!r}. Record: {record}"
        )

    def test_mixed_known_and_unknown_app_ids(self, client):
        """Known app_ids resolve to their titles; unknown app_ids fall back to 'Unknown Game'."""
        user_id = 222
        known_app_id = 40  # "Delta Game"
        unknown_app_id = 0  # Not in FAKE_GAMES_DF

        _post_interaction(client, user_id, known_app_id)
        _post_interaction(client, user_id, unknown_app_id)

        records = _get_interactions(client, user_id)

        # Known app_id must resolve correctly
        known_record = _find_record_for_app(records, known_app_id)
        assert known_record is not None, (
            f"No record for known app_id={known_app_id}. Records: {records}"
        )
        assert known_record.get("title") == EXPECTED_TITLES[known_app_id], (
            f"Known app_id={known_app_id}: expected title="
            f"{EXPECTED_TITLES[known_app_id]!r} but got "
            f"title={known_record.get('title')!r}."
        )

        # Unknown app_id must fall back
        unknown_record = _find_record_for_app(records, unknown_app_id)
        assert unknown_record is not None, (
            f"No record for unknown app_id={unknown_app_id}. Records: {records}"
        )
        assert unknown_record.get("title") == "Unknown Game", (
            f"Unknown app_id={unknown_app_id}: expected title='Unknown Game' "
            f"but got title={unknown_record.get('title')!r}."
        )

    def test_title_field_in_response_envelope(self, client):
        """The response envelope keys are unchanged when title enrichment is applied."""
        user_id = 333
        app_id = 50  # "Epsilon Game"

        _post_interaction(client, user_id, app_id)

        resp = client.get(f"/interactions/{user_id}")
        assert resp.status_code == 200
        body = resp.get_json()

        # Envelope keys must remain exactly {status, data, message}
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response envelope keys: {set(body.keys())}"
        )

        records = body["data"]
        assert len(records) == 1, (
            f"Expected exactly 1 record but got {len(records)}. Records: {records}"
        )

        record = records[0]
        # The record must contain the title field alongside the standard fields
        for field in ("user_id", "app_id", "action", "timestamp", "title"):
            assert field in record, (
                f"Field '{field}' missing from enriched record. Record: {record}"
            )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 17 across all known app_ids
# ---------------------------------------------------------------------------

# Each entry: (test_id, user_id, app_id, expected_title)
PARAMETRISED_CASES = [
    (f"app_{app_id}_{title.lower().replace(' ', '_')}", 1000 + i, app_id, title)
    for i, (app_id, title) in enumerate(EXPECTED_TITLES.items())
]


@pytest.mark.parametrize(
    "test_id,user_id,app_id,expected_title",
    PARAMETRISED_CASES,
    ids=[c[0] for c in PARAMETRISED_CASES],
)
def test_title_resolution_parametrised(
    test_id: str,
    user_id: int,
    app_id: int,
    expected_title: str,
):
    """Property 17 (parametrised): title in GET /interactions/<user_id> matches games_df.

    **Validates: Requirements 28.1**

    For each known (app_id, expected_title) pair, assert:
    - POST /interactions returns HTTP 200 with status='success'
    - GET /interactions/<user_id> returns HTTP 200 with status='success'
    - The returned record for that app_id has title == expected_title
    - The title field is a non-empty string
    """
    with _make_client() as c:
        # POST the interaction
        post_resp = c.post(
            "/interactions",
            json={"user_id": user_id, "app_id": app_id, "action": "play"},
        )
        assert post_resp.status_code == 200, (
            f"[{test_id}] POST /interactions failed for user_id={user_id}, "
            f"app_id={app_id}. Body: {post_resp.get_data(as_text=True)}"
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

        # Locate the record for this app_id
        record = _find_record_for_app(records, app_id)
        assert record is not None, (
            f"[{test_id}] No record with app_id={app_id} found in "
            f"GET /interactions/{user_id} response. Records: {records}"
        )

        # Core property: title must match games_df
        actual_title = record.get("title")
        assert actual_title == expected_title, (
            f"[{test_id}] app_id={app_id}: expected title={expected_title!r} "
            f"but got title={actual_title!r}. Record: {record}"
        )

        # Title must be a non-empty string
        assert isinstance(actual_title, str) and actual_title.strip(), (
            f"[{test_id}] Title for app_id={app_id} is not a non-empty string: "
            f"{actual_title!r}"
        )
