"""
Property 9: Browse Category Filter Returns Only Matching Games
==============================================================
Validates Requirement 23.4:

    GET /games/browse?category=<tag> must return only games whose ``tags``
    list contains the requested tag (case-insensitive).  No game that lacks
    the tag may appear in the response.

Strategy
--------
We use Flask's built-in test client so no running server is needed.
All model artefacts and datasets are replaced with lightweight fakes via
monkeypatching, which keeps the tests fast and self-contained.

The core property is:

    ∀ record ∈ response["data"] :
        tag.lower() ∈ {t.lower() for t in record["tags"]}

This is verified in three ways:

1. A direct unit test against a canonical dataset with three distinct tags
   (Action, RPG, Strategy) — confirms only matching games are returned for
   each tag.

2. Case-insensitivity tests — the same tag queried in different cases
   (e.g. "action", "ACTION", "Action") must all return the same set of
   matching games.

3. A parametrised sweep over several synthetic datasets with different tag
   distributions, confirming the invariant holds regardless of dataset
   composition.
"""

import sys
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Canonical fake dataset
# ---------------------------------------------------------------------------

# Three games, each with a distinct primary tag:
#   app_id 10 → "Action"
#   app_id 20 → "RPG"
#   app_id 30 → "Strategy"
# app_id 40 has two tags: "Action" and "RPG" — tests multi-tag matching.
FAKE_GAMES_DF = pd.DataFrame(
    {
        "app_id": [10, 20, 30, 40],
        "title": ["Action Hero", "RPG Quest", "Strategy Wars", "Action RPG"],
        "positive_ratio": [90.0, 80.0, 70.0, 85.0],
        "price_final": [9.99, 0.0, 14.99, 4.99],
        "date_release": ["2020-01-01", "2021-06-15", "2022-03-10", "2023-07-01"],
    }
)

FAKE_RECS_DF = pd.DataFrame(
    {
        "user_id": [1, 1, 2, 2],
        "app_id": [10, 20, 30, 40],
        "is_recommended": [1, 1, 1, 1],
    }
)

# metadata_by_id: tags stored as plain strings (the most common format)
FAKE_METADATA = {
    10: {"tags": ["Action"], "description": "An action game."},
    20: {"tags": ["RPG"], "description": "A role-playing game."},
    30: {"tags": ["Strategy"], "description": "A strategy game."},
    40: {"tags": ["Action", "RPG"], "description": "An action RPG."},
}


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


def _make_client(
    games_df: pd.DataFrame,
    recs_df: pd.DataFrame | None = None,
    metadata: dict | None = None,
):
    """Return a Flask test client with injected fake artefacts.

    Parameters
    ----------
    games_df:
        The games dataset to inject.
    recs_df:
        The recommendations dataset to inject.  Defaults to FAKE_RECS_DF.
    metadata:
        The ``metadata_by_id`` dict to inject.  Defaults to FAKE_METADATA.
    """
    if recs_df is None:
        recs_df = FAKE_RECS_DF
    if metadata is None:
        metadata = FAKE_METADATA

    # Reload the app module fresh to avoid state bleed between tests
    if "api.app" in sys.modules:
        del sys.modules["api.app"]

    with patch("api.app.load_all_artefacts", return_value=None):
        import api.app as app_module

    # Inject fake models
    app_module.models["svd"] = _make_fake_svd()
    app_module.models["cosine_sim"] = np.eye(min(len(games_df), 3))
    app_module.models["tfidf"] = MagicMock()
    app_module.models["nmf"] = MagicMock()
    app_module.models["ncf"] = MagicMock()
    app_module.models["user_encoder"] = MagicMock()
    app_module.models["item_encoder"] = MagicMock()
    app_module._unavailable.clear()

    # Inject fake DataFrames and metadata
    app_module.games_df = games_df.copy()
    app_module.recommendations_df = recs_df.copy()
    app_module.metadata_by_id = metadata

    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def _extract_tag_strings(tags: list) -> list[str]:
    """Normalise a tags list to lowercase strings.

    Handles both plain strings and dict entries with a ``description`` key,
    mirroring the normalisation logic in ``_browse_record`` / ``browse_games``.
    """
    result = []
    for t in tags:
        if isinstance(t, dict):
            label = str(t.get("description", "")).lower()
        else:
            label = str(t).lower()
        result.append(label)
    return result


# ---------------------------------------------------------------------------
# Fixture: patched Flask test client backed by the canonical dataset
# ---------------------------------------------------------------------------


@pytest.fixture()
def client():
    """Yield a Flask test client backed by the canonical FAKE_GAMES_DF."""
    with _make_client(FAKE_GAMES_DF) as c:
        yield c


# ---------------------------------------------------------------------------
# Property 9 — core tests
# ---------------------------------------------------------------------------


class TestBrowseCategoryFilterReturnsOnlyMatchingGames:
    """Property 9: GET /games/browse?category=<tag> returns only matching games.

    **Validates: Requirements 23.4**
    """

    def test_category_action_returns_only_action_games(self, client):
        """Every record returned for category=Action must have 'action' in its tags."""
        response = client.get("/games/browse?category=Action")

        assert response.status_code == 200, (
            f"Expected HTTP 200 but got {response.status_code}. "
            f"Body: {response.get_data(as_text=True)}"
        )

        body = response.get_json()
        assert body is not None, "Response body is not valid JSON."
        assert body["status"] == "success", (
            f"Expected status='success' but got '{body['status']}'. Body: {body}"
        )

        data = body["data"]
        assert isinstance(data, list), f"Expected 'data' to be a list, got {type(data)}."
        assert len(data) > 0, (
            "Expected at least one Action game in the response, but 'data' is empty."
        )

        # Core property: every returned record must have the requested tag
        for record in data:
            tag_strings = _extract_tag_strings(record["tags"])
            assert "action" in tag_strings, (
                f"Record with app_id={record['app_id']} does not have 'action' in its "
                f"tags. tags={record['tags']}"
            )

    def test_category_rpg_returns_only_rpg_games(self, client):
        """Every record returned for category=RPG must have 'rpg' in its tags."""
        response = client.get("/games/browse?category=RPG")

        assert response.status_code == 200
        body = response.get_json()
        assert body["status"] == "success"

        data = body["data"]
        assert len(data) > 0, "Expected at least one RPG game in the response."

        for record in data:
            tag_strings = _extract_tag_strings(record["tags"])
            assert "rpg" in tag_strings, (
                f"Record with app_id={record['app_id']} does not have 'rpg' in its "
                f"tags. tags={record['tags']}"
            )

    def test_category_strategy_returns_only_strategy_games(self, client):
        """Every record returned for category=Strategy must have 'strategy' in its tags."""
        response = client.get("/games/browse?category=Strategy")

        assert response.status_code == 200
        body = response.get_json()
        assert body["status"] == "success"

        data = body["data"]
        assert len(data) > 0, "Expected at least one Strategy game in the response."

        for record in data:
            tag_strings = _extract_tag_strings(record["tags"])
            assert "strategy" in tag_strings, (
                f"Record with app_id={record['app_id']} does not have 'strategy' in "
                f"its tags. tags={record['tags']}"
            )

    def test_category_excludes_non_matching_games(self, client):
        """Games without the requested tag must not appear in the response."""
        response = client.get("/games/browse?category=Strategy")
        body = response.get_json()

        # app_id 10 (Action) and 20 (RPG) must not appear
        returned_ids = {r["app_id"] for r in body["data"]}
        assert 10 not in returned_ids, (
            "app_id=10 (Action game) should not appear in Strategy category results."
        )
        assert 20 not in returned_ids, (
            "app_id=20 (RPG game) should not appear in Strategy category results."
        )

    def test_multi_tag_game_appears_in_both_categories(self, client):
        """A game with multiple tags (Action + RPG) must appear in both category queries."""
        # app_id=40 has tags ["Action", "RPG"]
        action_resp = client.get("/games/browse?category=Action")
        rpg_resp = client.get("/games/browse?category=RPG")

        action_ids = {r["app_id"] for r in action_resp.get_json()["data"]}
        rpg_ids = {r["app_id"] for r in rpg_resp.get_json()["data"]}

        assert 40 in action_ids, (
            "app_id=40 (Action+RPG game) should appear in Action category results."
        )
        assert 40 in rpg_ids, (
            "app_id=40 (Action+RPG game) should appear in RPG category results."
        )

    def test_unknown_category_returns_empty_data(self, client):
        """A category with no matching games must return an empty data list with HTTP 200."""
        response = client.get("/games/browse?category=NonExistentGenre")

        assert response.status_code == 200
        body = response.get_json()
        assert body["status"] == "success", (
            f"Expected status='success' for empty category, got '{body['status']}'."
        )
        assert body["data"] == [], (
            f"Expected empty data list for unknown category, got {body['data']}."
        )

    def test_response_envelope_keys(self, client):
        """Response must contain exactly the keys: status, data, message."""
        response = client.get("/games/browse?category=Action")
        body = response.get_json()
        assert set(body.keys()) == {"status", "data", "message"}, (
            f"Unexpected response keys: {set(body.keys())}"
        )


# ---------------------------------------------------------------------------
# Case-insensitivity tests
# ---------------------------------------------------------------------------


class TestBrowseCategoryFilterCaseInsensitivity:
    """Property 9 (case-insensitivity): the tag match is case-insensitive.

    Querying "action", "ACTION", "Action", and "aCtIoN" must all return
    the same set of matching games.
    """

    @pytest.mark.parametrize(
        "tag_variant",
        ["action", "ACTION", "Action", "aCtIoN", "ACTION"],
        ids=["lowercase", "uppercase", "titlecase", "mixedcase", "all_caps"],
    )
    def test_case_insensitive_match(self, tag_variant: str):
        """category=<tag_variant> returns the same Action games regardless of case."""
        with _make_client(FAKE_GAMES_DF) as c:
            response = c.get(f"/games/browse?category={tag_variant}")

        assert response.status_code == 200, (
            f"Expected HTTP 200 for category={tag_variant!r} but got "
            f"{response.status_code}."
        )

        body = response.get_json()
        assert body["status"] == "success"

        data = body["data"]
        assert len(data) > 0, (
            f"Expected Action games for category={tag_variant!r} but got empty data."
        )

        # Core property: every record must have the tag (case-insensitive)
        for record in data:
            tag_strings = _extract_tag_strings(record["tags"])
            assert "action" in tag_strings, (
                f"Record app_id={record['app_id']} missing 'action' tag when queried "
                f"with category={tag_variant!r}. tags={record['tags']}"
            )

    def test_case_variants_return_same_app_ids(self):
        """All case variants of the same tag must return the same set of app_ids."""
        variants = ["action", "ACTION", "Action"]
        result_sets = []

        for variant in variants:
            with _make_client(FAKE_GAMES_DF) as c:
                resp = c.get(f"/games/browse?category={variant}")
            ids = {r["app_id"] for r in resp.get_json()["data"]}
            result_sets.append(ids)

        # All variants must return the same set of app_ids
        for i in range(1, len(result_sets)):
            assert result_sets[0] == result_sets[i], (
                f"category='action' returned {result_sets[0]} but "
                f"category={variants[i]!r} returned {result_sets[i]}."
            )


# ---------------------------------------------------------------------------
# Parametrised sweep — Property 9 across varied tag distributions
# ---------------------------------------------------------------------------


def _make_tagged_dataset(tag_assignments: list[tuple[int, str, list[str]]]) -> tuple:
    """Build a (games_df, metadata) pair from a list of (app_id, title, tags) tuples."""
    games_rows = []
    metadata = {}
    for i, (app_id, title, tags) in enumerate(tag_assignments):
        games_rows.append(
            {
                "app_id": app_id,
                "title": title,
                "positive_ratio": float(90 - i * 5),
                "price_final": 0.0 if i % 2 == 0 else float(i * 2.99),
                "date_release": f"202{i % 4}-01-01",
            }
        )
        metadata[app_id] = {"tags": tags, "description": ""}
    return pd.DataFrame(games_rows), metadata


# Each entry: (test_id, tag_to_query, tag_assignments)
# tag_assignments is a list of (app_id, title, tags) tuples.
PARAMETRISED_DATASETS = [
    (
        "single_tag_per_game",
        "Puzzle",
        [
            (1, "Puzzle Master", ["Puzzle"]),
            (2, "Action Hero", ["Action"]),
            (3, "Puzzle Mania", ["Puzzle"]),
            (4, "RPG World", ["RPG"]),
        ],
    ),
    (
        "multi_tag_games",
        "Indie",
        [
            (10, "Indie Action", ["Indie", "Action"]),
            (11, "Indie RPG", ["Indie", "RPG"]),
            (12, "Pure Action", ["Action"]),
            (13, "Indie Puzzle", ["Indie", "Puzzle"]),
        ],
    ),
    (
        "all_games_share_tag",
        "Multiplayer",
        [
            (20, "MP Game A", ["Multiplayer", "Action"]),
            (21, "MP Game B", ["Multiplayer", "RPG"]),
            (22, "MP Game C", ["Multiplayer"]),
        ],
    ),
    (
        "no_games_have_tag",
        "Horror",
        [
            (30, "Action Game", ["Action"]),
            (31, "RPG Game", ["RPG"]),
        ],
    ),
    (
        "mixed_case_tags_in_metadata",
        "adventure",
        [
            (40, "Adventure Quest", ["Adventure"]),   # stored as titlecase
            (41, "ADVENTURE LAND", ["ADVENTURE"]),    # stored as uppercase
            (42, "Action Game", ["Action"]),
        ],
    ),
    (
        "dict_tag_format",
        "Sports",
        [
            # Tags stored as dicts with a "description" key (alternate format)
            (50, "Sports Sim", [{"description": "Sports"}, {"description": "Simulation"}]),
            (51, "Sports Action", [{"description": "Sports"}, {"description": "Action"}]),
            (52, "Pure Action", [{"description": "Action"}]),
        ],
    ),
    (
        "large_dataset_many_tags",
        "Strategy",
        [
            (100 + i, f"Game {i}", ["Strategy"] if i % 3 == 0 else ["Action", "RPG"])
            for i in range(20)
        ],
    ),
]


@pytest.mark.parametrize(
    "test_id,tag,tag_assignments",
    PARAMETRISED_DATASETS,
    ids=[d[0] for d in PARAMETRISED_DATASETS],
)
def test_browse_category_filter_property_across_datasets(
    test_id: str, tag: str, tag_assignments: list
):
    """Property 9 (parametrised): category filter returns only matching games.

    **Validates: Requirements 23.4**

    For each dataset composition, assert:
    - HTTP 200
    - status == "success"
    - Every record in data has the queried tag in its tags list (case-insensitive)
    """
    games_df, metadata = _make_tagged_dataset(tag_assignments)

    with _make_client(games_df, metadata=metadata) as c:
        response = c.get(f"/games/browse?category={tag}")

    assert response.status_code == 200, (
        f"[{test_id}] Expected HTTP 200 for category={tag!r} but got "
        f"{response.status_code}. Body: {response.get_data(as_text=True)}"
    )

    body = response.get_json()
    assert body is not None, f"[{test_id}] Response body is not valid JSON."
    assert body["status"] == "success", (
        f"[{test_id}] Expected status='success' but got '{body['status']}'."
    )

    data = body["data"]
    assert isinstance(data, list), (
        f"[{test_id}] Expected 'data' to be a list, got {type(data)}."
    )

    # Determine which app_ids should have the tag
    tag_lower = tag.lower()
    expected_ids = set()
    for app_id, _, tags in tag_assignments:
        tag_strings = _extract_tag_strings(tags)
        if tag_lower in tag_strings:
            expected_ids.add(app_id)

    if not expected_ids:
        # No games have this tag — expect empty data
        assert data == [], (
            f"[{test_id}] Expected empty data for tag={tag!r} (no matching games) "
            f"but got {data}."
        )
        return

    # Core property: every returned record must have the queried tag
    for record in data:
        tag_strings = _extract_tag_strings(record["tags"])
        assert tag_lower in tag_strings, (
            f"[{test_id}] Record app_id={record['app_id']} does not have tag "
            f"{tag!r} in its tags. tags={record['tags']}"
        )

    # No record outside the expected set should appear
    returned_ids = {r["app_id"] for r in data}
    unexpected = returned_ids - expected_ids
    assert not unexpected, (
        f"[{test_id}] Records with app_ids {unexpected} appeared in the response "
        f"but do not have tag {tag!r}."
    )
