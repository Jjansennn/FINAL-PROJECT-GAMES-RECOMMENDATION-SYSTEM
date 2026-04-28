"""
Game Recommender System — Flask REST API
========================================
Loads all trained model artefacts on startup and exposes REST endpoints
for game recommendations.

Endpoints
---------
GET /recommend/user/<user_id>          — Hybrid (known) or cold-start (unknown) recs
GET /recommend/game/<app_id>           — Content-based similar games
GET /recommend/popular                 — Top-20 most recommended games
GET /games/search?q=<query>            — Case-insensitive partial title search
GET /games/<app_id>                    — Full game details
GET /games/browse?filter=free|top|new  — Browse games by filter (up to 40)
GET /games/browse?category=<tag>       — Browse games by genre/tag (up to 40)
GET /games/categories                  — All unique tags with per-tag game count
POST /interactions                     — Record a play or buy interaction
GET  /interactions/<user_id>           — All recorded interactions for a user
"""

import logging
import os
import sys

from flask import Flask, jsonify, request
from flask_cors import CORS

# ---------------------------------------------------------------------------
# App initialisation
# ---------------------------------------------------------------------------

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Resolve paths relative to this file so the API can be started from any cwd
# ---------------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "..", "models")
DATASETS_DIR = os.path.join(BASE_DIR, "..", "datasets")

# Add the project root to sys.path so `from models.xxx import ...` works
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# ---------------------------------------------------------------------------
# Artefact registry
# Each key maps to the loaded object (or None if loading failed).
# `_unavailable` tracks which logical groups are broken so endpoints can
# return 503 instead of crashing.
# ---------------------------------------------------------------------------

models = {
    "svd": None,
    "nmf": None,
    "tfidf": None,
    "cosine_sim": None,
    "ncf": None,
    "user_encoder": None,
    "item_encoder": None,
}

# Tracks which artefacts failed to load
_unavailable: set = set()

# DataFrames loaded at startup
games_df = None
recommendations_df = None

# In-memory metadata cache: { app_id (int) -> {"tags": [...], "description": "..."} }
metadata_by_id: dict = {}

# Valid filter values for the browse endpoint
VALID_FILTERS = {"free", "top", "new"}

# Valid action values for the interaction tracking endpoint
VALID_ACTIONS = {"play", "buy"}

# In-memory interaction log — list of dicts, not persisted across restarts
# Each record: {"user_id": int, "app_id": int, "action": str, "timestamp": str}
interaction_log: list = []


# ---------------------------------------------------------------------------
# Helper: consistent JSON response
# ---------------------------------------------------------------------------

def make_response(status: str, data=None, message: str = "", http_code: int = 200):
    """Return a Flask JSON response with a consistent envelope.

    Parameters
    ----------
    status : str
        ``"success"`` or ``"error"``.
    data : list or dict or None
        The payload to return under the ``"data"`` key.
    message : str
        Human-readable description.
    http_code : int
        HTTP status code.

    Returns
    -------
    flask.Response
    """
    body = {
        "status": status,
        "data": data if data is not None else [],
        "message": message,
    }
    return jsonify(body), http_code


# ---------------------------------------------------------------------------
# Global error handler — catches any unhandled exception
# ---------------------------------------------------------------------------

@app.errorhandler(Exception)
def handle_unexpected_error(exc):
    logger.exception("Unhandled exception: %s", exc)
    return make_response(
        "error",
        message="An unexpected error occurred. Please try again later.",
        http_code=500,
    )


# ---------------------------------------------------------------------------
# Model loading helpers
# ---------------------------------------------------------------------------

def _load_py_module_artefact(import_path: str, loader_fn: str, key: str):
    """Import a .py model module and call its loader function.

    Parameters
    ----------
    import_path : str
        Dotted import path, e.g. ``"models.svd_model"``.
    loader_fn : str
        Name of the loader function inside the module.
    key : str
        Key in the ``models`` dict to populate.
    """
    import importlib

    try:
        module = importlib.import_module(import_path)
        loader = getattr(module, loader_fn)
        models[key] = loader()
        logger.info("Loaded artefact '%s' via %s.%s()", key, import_path, loader_fn)
    except Exception as exc:
        logger.error(
            "Failed to load artefact '%s' from %s: %s",
            key,
            import_path,
            exc,
        )
        _unavailable.add(key)


def _load_pickle_artefact(file_path: str, key: str):
    """Load a pickled artefact from a .pkl file (fallback for legacy files).

    Parameters
    ----------
    file_path : str
        Absolute path to the .pkl file.
    key : str
        Key in the ``models`` dict to populate.
    """
    import pickle

    try:
        with open(file_path, "rb") as fh:
            models[key] = pickle.load(fh)
        logger.info("Loaded artefact '%s' from %s", key, file_path)
    except Exception as exc:
        logger.error(
            "Failed to load artefact '%s' from %s: %s",
            key,
            file_path,
            exc,
        )
        _unavailable.add(key)


def _load_keras_artefact(file_path: str, key: str):
    """Load a Keras model from a .keras / .h5 / SavedModel path.

    Parameters
    ----------
    file_path : str
        Absolute path to the Keras model file or directory.
    key : str
        Key in the ``models`` dict to populate.
    """
    try:
        import tensorflow as tf  # noqa: F401 — imported for side-effects

        models[key] = tf.keras.models.load_model(file_path)
        logger.info("Loaded Keras artefact '%s' from %s", key, file_path)
    except Exception as exc:
        logger.error(
            "Failed to load Keras artefact '%s' from %s: %s",
            key,
            file_path,
            exc,
        )
        _unavailable.add(key)


# ---------------------------------------------------------------------------
# Startup: load all artefacts
# ---------------------------------------------------------------------------

def load_all_artefacts():
    """Load every model artefact and both datasets.

    Each artefact is loaded independently — a failure in one does not prevent
    the others from loading.  Failed artefacts are recorded in ``_unavailable``
    so that affected endpoints can return 503.
    """
    global games_df, recommendations_df

    # --- SVD model (.py module) ---
    _load_py_module_artefact("models.svd_model", "load_model", "svd")

    # --- NMF model (.py module) ---
    _load_py_module_artefact("models.nmf_model", "load_model", "nmf")

    # --- TF-IDF matrix (.py module preferred, .pkl fallback) ---
    tfidf_py = os.path.join(MODELS_DIR, "tfidf_matrix.py")
    tfidf_pkl = os.path.join(MODELS_DIR, "tfidf_matrix.pkl")
    if os.path.isfile(tfidf_py):
        _load_py_module_artefact("models.tfidf_matrix", "load_matrix", "tfidf")
    elif os.path.isfile(tfidf_pkl):
        logger.warning(
            "tfidf_matrix.py not found; falling back to tfidf_matrix.pkl"
        )
        _load_pickle_artefact(tfidf_pkl, "tfidf")
    else:
        logger.error("No tfidf_matrix artefact found (neither .py nor .pkl)")
        _unavailable.add("tfidf")

    # --- Cosine similarity matrix (.py module preferred, .pkl fallback) ---
    cosine_py = os.path.join(MODELS_DIR, "cosine_similarity_matrix.py")
    cosine_pkl = os.path.join(MODELS_DIR, "cosine_similarity_matrix.pkl")
    if os.path.isfile(cosine_py):
        _load_py_module_artefact(
            "models.cosine_similarity_matrix", "load_matrix", "cosine_sim"
        )
    elif os.path.isfile(cosine_pkl):
        logger.warning(
            "cosine_similarity_matrix.py not found; falling back to .pkl"
        )
        _load_pickle_artefact(cosine_pkl, "cosine_sim")
    else:
        logger.error(
            "No cosine_similarity_matrix artefact found (neither .py nor .pkl)"
        )
        _unavailable.add("cosine_sim")

    # --- NCF model (.py module preferred, .keras / SavedModel fallback) ---
    ncf_py = os.path.join(MODELS_DIR, "ncf_model.py")
    ncf_keras = os.path.join(MODELS_DIR, "ncf_model.keras")
    ncf_savedmodel = os.path.join(MODELS_DIR, "ncf_model")
    if os.path.isfile(ncf_py):
        _load_py_module_artefact("models.ncf_model", "load_model", "ncf")
    elif os.path.isfile(ncf_keras):
        logger.warning("ncf_model.py not found; falling back to ncf_model.keras")
        _load_keras_artefact(ncf_keras, "ncf")
    elif os.path.isdir(ncf_savedmodel):
        logger.warning(
            "ncf_model.py not found; falling back to SavedModel directory"
        )
        _load_keras_artefact(ncf_savedmodel, "ncf")
    else:
        logger.error("No NCF model artefact found")
        _unavailable.add("ncf")

    # --- User label encoder (.py module) ---
    _load_py_module_artefact("models.user_encoder", "load_encoder", "user_encoder")

    # --- Item label encoder (.py module) ---
    _load_py_module_artefact("models.item_encoder", "load_encoder", "item_encoder")

    # --- Datasets ---
    import pandas as pd

    games_path = os.path.join(DATASETS_DIR, "games.csv")
    recs_path = os.path.join(DATASETS_DIR, "recommendations.csv")

    try:
        games_df = pd.read_csv(games_path)
        logger.info("Loaded games_df (%d rows)", len(games_df))
    except Exception as exc:
        logger.error("Failed to load games.csv: %s", exc)
        _unavailable.add("games_df")

    try:
        recommendations_df = pd.read_csv(recs_path)
        logger.info("Loaded recommendations_df (%d rows)", len(recommendations_df))
    except Exception as exc:
        logger.error("Failed to load recommendations.csv: %s", exc)
        _unavailable.add("recommendations_df")

    if _unavailable:
        logger.warning(
            "The following artefacts are unavailable: %s",
            ", ".join(sorted(_unavailable)),
        )
    else:
        logger.info("All artefacts loaded successfully.")

    # Load metadata for browse/category endpoints (task 28.1)
    _load_metadata()


# ---------------------------------------------------------------------------
# Utility: check artefact availability
# ---------------------------------------------------------------------------

def _check_available(*keys: str):
    """Return a 503 response if any of the required artefact keys are missing.

    Returns ``None`` if all keys are available, otherwise returns a Flask
    response tuple that the caller should return immediately.
    """
    missing = [k for k in keys if k in _unavailable or models.get(k) is None]
    if missing:
        return make_response(
            "error",
            message=(
                f"Service temporarily unavailable: the following model artefacts "
                f"could not be loaded: {', '.join(missing)}."
            ),
            http_code=503,
        )
    return None


# ---------------------------------------------------------------------------
# Recommendation logic helpers
# ---------------------------------------------------------------------------

def _get_content_scores(game_title: str):
    """Return a dict mapping app_id → cosine similarity score for *game_title*.

    Returns an empty dict if the game is not found or artefacts are missing.
    """
    import numpy as np
    import pandas as pd

    cosine_sim = models["cosine_sim"]
    if cosine_sim is None or games_df is None:
        return {}

    # Build a title→index map from games_df aligned with the cosine_sim matrix
    # The cosine_sim matrix rows/cols correspond to games_metadata order; we
    # use games_df as the reference since it's always loaded.
    title_col = _detect_title_col(games_df)
    if title_col is None:
        return {}

    titles = games_df[title_col].tolist()
    title_lower = game_title.strip().lower()
    matches = [i for i, t in enumerate(titles) if str(t).lower() == title_lower]
    if not matches:
        return {}

    idx = matches[0]
    n_rows = cosine_sim.shape[0] if hasattr(cosine_sim, "shape") else len(cosine_sim)
    if idx >= n_rows:
        return {}

    scores = cosine_sim[idx]
    app_ids = games_df["app_id"].tolist()
    return {
        app_id: float(scores[i])
        for i, app_id in enumerate(app_ids)
        if i < len(scores)
    }


def _get_collab_scores(user_id: int):
    """Return a dict mapping app_id → SVD predicted rating for *user_id*.

    Returns an empty dict if the user is unknown or artefacts are missing.
    """
    svd = models["svd"]
    if svd is None or games_df is None:
        return {}

    try:
        trainset = svd.trainset
    except AttributeError:
        return {}

    try:
        inner_uid = trainset.to_inner_uid(user_id)  # noqa: F841 — validates user
    except ValueError:
        return {}

    app_ids = games_df["app_id"].tolist()
    scores = {}
    for app_id in app_ids:
        try:
            pred = svd.predict(user_id, app_id)
            scores[int(app_id)] = pred.est
        except Exception:
            scores[int(app_id)] = 0.0
    return scores


def _get_user_interactions(user_id: int) -> set:
    """Return the set of app_ids the user has already interacted with.

    Combines training-set interactions (recommendations_df) with in-memory
    interaction_log entries so that play/buy actions recorded via
    ``POST /interactions`` are immediately excluded from recommendations.
    """
    seen: set = set()

    # From training data
    if recommendations_df is not None:
        user_recs = recommendations_df[recommendations_df["user_id"] == user_id]
        seen.update(user_recs["app_id"].tolist())

    # From in-memory interaction log (Req 25.6)
    for record in interaction_log:
        if record["user_id"] == user_id:
            seen.add(record["app_id"])

    return seen


def _get_last_interacted_title(user_id: int) -> str | None:
    """Return the title of the most recently interacted game for user_id.
    
    Checks interaction_log first (most recent runtime interactions),
    then falls back to recommendations_df (training data).
    Returns None if no interactions found.
    """
    # Check interaction_log first (runtime interactions, most recent)
    user_logs = [r for r in interaction_log if r["user_id"] == user_id]
    if user_logs:
        # interaction_log is appended in order, so last entry is most recent
        last_app_id = user_logs[-1]["app_id"]
        if games_df is not None:
            title_col = _detect_title_col(games_df)
            if title_col:
                row = games_df[games_df["app_id"] == last_app_id]
                if not row.empty:
                    return str(row.iloc[0][title_col])
    
    # Fallback to recommendations_df (training data)
    if recommendations_df is not None:
        user_recs = recommendations_df[recommendations_df["user_id"] == user_id]
        if not user_recs.empty and games_df is not None:
            title_col = _detect_title_col(games_df)
            if title_col:
                last_app_id = user_recs.iloc[-1]["app_id"]
                row = games_df[games_df["app_id"] == last_app_id]
                if not row.empty:
                    return str(row.iloc[0][title_col])
    
    return None


def _detect_title_col(df) -> str | None:
    """Return the name of the title column in *df*, or None if not found."""
    for candidate in ("title", "name", "game_title", "Title", "Name"):
        if candidate in df.columns:
            return candidate
    return None


def _minmax_normalise(scores: dict) -> dict:
    """Apply min-max normalisation to a dict of scores."""
    if not scores:
        return {}
    values = list(scores.values())
    lo, hi = min(values), max(values)
    if hi == lo:
        return {k: 0.0 for k in scores}
    return {k: (v - lo) / (hi - lo) for k, v in scores.items()}


def _games_to_records(app_ids, limit: int = None) -> list:
    """Convert a list of app_ids to game detail dicts using games_df."""
    if games_df is None:
        return []
    records = []
    for app_id in app_ids:
        row = games_df[games_df["app_id"] == app_id]
        if row.empty:
            continue
        row = row.iloc[0]
        record = {
            "app_id": int(app_id),
            "title": _safe_val(row, "title") or _safe_val(row, "name") or "",
            "positive_ratio": _safe_val(row, "positive_ratio"),
            "price_final": _safe_val(row, "price_final"),
            "date_release": str(_safe_val(row, "date_release") or ""),
        }
        records.append(record)
        if limit and len(records) >= limit:
            break
    return records


def _safe_val(row, col):
    """Return row[col] if the column exists, else None."""
    if col in row.index:
        val = row[col]
        # Convert numpy scalars to Python natives
        try:
            import math
            if isinstance(val, float) and math.isnan(val):
                return None
        except Exception:
            pass
        try:
            return val.item()
        except AttributeError:
            return val
    return None


# ---------------------------------------------------------------------------
# Cold-start helper
# ---------------------------------------------------------------------------

def _recommend_cold_start(top_n: int = 20) -> list:
    """Return top-N popular game app_ids by recommendation count."""
    if recommendations_df is None or games_df is None:
        return []
    popular = (
        recommendations_df[recommendations_df["is_recommended"] == 1]
        .groupby("app_id")["is_recommended"]
        .count()
        .sort_values(ascending=False)
        .head(top_n)
        .index.tolist()
    )
    return popular


# ---------------------------------------------------------------------------
# Popular fallback helper
# ---------------------------------------------------------------------------

def _get_popular_fallback(interacted: set, exclude_ids: list, limit: int) -> list:
    """Return popular game IDs not in interacted set and not in exclude_ids.
    
    If no non-interacted popular games are available, falls back to returning
    popular games regardless of interacted status (last-resort fallback to
    ensure the recommendation list is never completely empty).
    """
    popular = _recommend_cold_start(top_n=30)
    exclude = set(exclude_ids) | interacted
    result = [aid for aid in popular if aid not in exclude]
    return result[:limit]


def _get_last_resort_fallback(exclude_ids: list, limit: int) -> list:
    """Return popular game IDs not in exclude_ids, ignoring interacted set.
    
    This is a last-resort fallback used only when top_ids is completely empty
    (no recommendations at all). It ensures the list is never empty even when
    all games have been interacted with.
    """
    popular = _recommend_cold_start(top_n=30)
    exclude = set(exclude_ids)
    result = [aid for aid in popular if aid not in exclude]
    return result[:limit]


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.route("/recommend/user/<int:user_id>", methods=["GET"])
def recommend_user(user_id: int):
    """Return top-10 personalised recommendations for *user_id*.

    Uses the Hybrid recommender for known users and cold-start (popularity)
    for unknown users.
    """
    # Determine if user is known
    is_known = False
    if models["svd"] is not None:
        try:
            models["svd"].trainset.to_inner_uid(user_id)
            is_known = True
        except (ValueError, AttributeError):
            is_known = False

    if not is_known:
        interacted = _get_user_interactions(user_id)
        
        # If user has interactions, use last interacted game as content anchor
        last_title = _get_last_interacted_title(user_id)
        if last_title and models.get("cosine_sim") is not None:
            content_scores = _get_content_scores(last_title)
            if content_scores:
                content_norm = _minmax_normalise(content_scores)
                scored = [
                    (app_id, score)
                    for app_id, score in content_norm.items()
                    if app_id not in interacted
                ]
                scored.sort(key=lambda x: x[1], reverse=True)
                top_ids = [app_id for app_id, _ in scored[:10]]

                # Fallback: if fewer than 10 content-based results, pad with popular games
                fallback_count = 0
                if len(top_ids) < 10:
                    fallback = _get_popular_fallback(interacted, top_ids, 10 - len(top_ids))
                    top_ids.extend(fallback)
                    fallback_count = len(fallback)
                # Last-resort: if still empty, return popular games ignoring interacted set
                if not top_ids:
                    top_ids = _get_last_resort_fallback([], 10)
                    fallback_count = len(top_ids)

                records = _games_to_records(top_ids, limit=10)
                history_link = "/history" if interacted else None
                if fallback_count > 0:
                    n = len(top_ids) - fallback_count
                    msg = f"Top-{n} content-based + {fallback_count} popular fallback recommendations for user {user_id}."
                else:
                    msg = f"Content-based recommendations for user {user_id}."
                resp_body = {
                    "status": "success",
                    "data": records,
                    "message": msg,
                }
                if history_link is not None:
                    resp_body["history_link"] = history_link
                return jsonify(resp_body), 200
        
        # No interactions or cosine_sim unavailable: fall back to popular games
        popular_ids = [
            aid for aid in _recommend_cold_start(top_n=20)
            if aid not in interacted
        ][:10]

        # Fallback: if fewer than 10 popular results, try a wider popular pool
        if len(popular_ids) < 10:
            fallback = _get_popular_fallback(interacted, popular_ids, 10 - len(popular_ids))
            popular_ids.extend(fallback)
        # Last-resort: if still empty, return popular games ignoring interacted set
        if not popular_ids:
            popular_ids = _get_last_resort_fallback([], 10)

        records = _games_to_records(popular_ids, limit=10)
        history_link = "/history" if interacted else None
        resp_body = {
            "status": "success",
            "data": records,
            "message": f"User {user_id} not found; returning popular games.",
        }
        if history_link is not None:
            resp_body["history_link"] = history_link
        return jsonify(resp_body), 200

    # Hybrid recommender
    unavail = _check_available("svd", "cosine_sim")
    if unavail:
        return unavail

    title_col = _detect_title_col(games_df) if games_df is not None else None
    if title_col is None:
        return make_response("error", message="Game title column not found.", http_code=500)

    # Use the last interacted game as the content anchor; fall back to the
    # first game in the dataset for backward compatibility when no interactions exist.
    anchor_title = _get_last_interacted_title(user_id) or (
        str(games_df.iloc[0][title_col]) if games_df is not None else ""
    )

    content_scores = _get_content_scores(anchor_title)
    collab_scores = _get_collab_scores(user_id)

    if not collab_scores:
        return make_response(
            "error",
            message=f"Could not generate collaborative scores for user {user_id}.",
            http_code=500,
        )

    content_norm = _minmax_normalise(content_scores)
    collab_norm = _minmax_normalise(collab_scores)

    interacted = _get_user_interactions(user_id)
    all_app_ids = set(collab_norm.keys())

    scored = []
    for app_id in all_app_ids:
        if app_id in interacted:
            continue
        c_score = content_norm.get(app_id, 0.0)
        col_score = collab_norm.get(app_id, 0.0)
        final = 0.5 * c_score + 0.5 * col_score
        scored.append((app_id, final))

    scored.sort(key=lambda x: x[1], reverse=True)
    top_ids = [app_id for app_id, _ in scored[:10]]

    # Fallback: if fewer than 10 hybrid results, pad with popular games
    fallback_count = 0
    if len(top_ids) < 10:
        fallback = _get_popular_fallback(interacted, top_ids, 10 - len(top_ids))
        top_ids.extend(fallback)
        fallback_count = len(fallback)

    records = _games_to_records(top_ids)

    # Include history_link when the user has at least one recorded interaction
    # (Req 30.2): the recommendations page must show a "View your full history"
    # link to /history when the user has interactions.
    history_link = "/history" if interacted else None
    n = len(top_ids) - fallback_count
    if fallback_count > 0:
        msg = f"Top-{n} hybrid + {fallback_count} popular fallback recommendations for user {user_id}."
    else:
        msg = f"Top-10 hybrid recommendations for user {user_id}."
    resp_body = {
        "status": "success",
        "data": records,
        "message": msg,
    }
    if history_link is not None:
        resp_body["history_link"] = history_link
    return jsonify(resp_body), 200


@app.route("/recommend/game/<int:app_id>", methods=["GET"])
def recommend_game(app_id: int):
    """Return top-10 content-based similar games for *app_id*."""
    unavail = _check_available("cosine_sim")
    if unavail:
        return unavail

    if games_df is None or "games_df" in _unavailable:
        return make_response("error", message="Games dataset unavailable.", http_code=503)

    # Look up game title
    row = games_df[games_df["app_id"] == app_id]
    if row.empty:
        return make_response(
            "error",
            message=f"Game with app_id {app_id} not found.",
            http_code=404,
        )

    title_col = _detect_title_col(games_df)
    if title_col is None:
        return make_response("error", message="Game title column not found.", http_code=500)

    game_title = str(row.iloc[0][title_col])
    content_scores = _get_content_scores(game_title)

    if not content_scores:
        return make_response(
            "error",
            message=f"Could not compute content scores for '{game_title}'.",
            http_code=500,
        )

    # Exclude the input game itself
    content_scores.pop(app_id, None)
    sorted_ids = sorted(content_scores, key=content_scores.get, reverse=True)[:10]
    records = _games_to_records(sorted_ids)

    return make_response(
        "success",
        data=records,
        message=f"Top-10 similar games for '{game_title}'.",
    )


@app.route("/recommend/popular", methods=["GET"])
def recommend_popular():
    """Return the top-20 most recommended games."""
    if "recommendations_df" in _unavailable or recommendations_df is None:
        return make_response("error", message="Recommendations dataset unavailable.", http_code=503)

    popular_ids = _recommend_cold_start(top_n=20)
    records = _games_to_records(popular_ids, limit=20)

    return make_response(
        "success",
        data=records,
        message="Top-20 popular games.",
    )


@app.route("/games/search", methods=["GET"])
def search_games():
    """Return up to 20 games whose titles match the query string."""
    query = request.args.get("q", "").strip()
    if not query:
        return make_response("error", message="Query parameter 'q' is required.", http_code=400)

    if games_df is None or "games_df" in _unavailable:
        return make_response("error", message="Games dataset unavailable.", http_code=503)

    title_col = _detect_title_col(games_df)
    if title_col is None:
        return make_response("error", message="Game title column not found.", http_code=500)

    mask = games_df[title_col].str.contains(query, case=False, na=False)
    results = games_df[mask].head(20)

    records = []
    for _, row in results.iterrows():
        records.append(
            {
                "app_id": int(row["app_id"]),
                "title": _safe_val(row, title_col) or "",
                "positive_ratio": _safe_val(row, "positive_ratio"),
                "price_final": _safe_val(row, "price_final"),
                "date_release": str(_safe_val(row, "date_release") or ""),
            }
        )

    return make_response(
        "success",
        data=records,
        message=f"{len(records)} game(s) found for query '{query}'.",
    )


@app.route("/games/<int:app_id>", methods=["GET"])
def game_detail(app_id: int):
    """Return full details for a single game."""
    if games_df is None or "games_df" in _unavailable:
        return make_response("error", message="Games dataset unavailable.", http_code=503)

    row = games_df[games_df["app_id"] == app_id]
    if row.empty:
        return make_response(
            "error",
            message=f"Game with app_id {app_id} not found.",
            http_code=404,
        )

    row = row.iloc[0]
    title_col = _detect_title_col(games_df) or "title"

    # Prefer in-memory metadata cache; fall back to reading the file directly
    meta = metadata_by_id.get(app_id, {})
    tags = meta.get("tags") if meta else None
    description = meta.get("description") if meta else None

    if tags is None and description is None:
        try:
            import pandas as pd

            meta_path = os.path.join(DATASETS_DIR, "games_metadata.json")
            if os.path.isfile(meta_path):
                meta_df = pd.read_json(meta_path, lines=True)
                meta_row = meta_df[meta_df["app_id"] == app_id]
                if not meta_row.empty:
                    tags = _safe_val(meta_row.iloc[0], "tags")
                    description = _safe_val(meta_row.iloc[0], "description")
        except Exception as exc:
            logger.warning("Could not load metadata for app_id %s: %s", app_id, exc)

    record = {
        "app_id": int(app_id),
        "title": _safe_val(row, title_col) or "",
        "tags": tags,
        "description": description,
        "positive_ratio": _safe_val(row, "positive_ratio"),
        "price_final": _safe_val(row, "price_final"),
        "date_release": str(_safe_val(row, "date_release") or ""),
    }

    return make_response(
        "success",
        data=record,
        message=f"Details for game {app_id}.",
    )


# ---------------------------------------------------------------------------
# Metadata loading (task 28.1)
# ---------------------------------------------------------------------------

def _load_metadata():
    """Load games_metadata.json into the module-level ``metadata_by_id`` dict.

    Each entry is stored as ``{"tags": [...], "description": "..."}``.
    Tags are normalised from list, JSON string, or comma-separated string
    formats.  Logs a descriptive error and returns without raising if the
    file is missing or malformed.
    """
    global metadata_by_id
    import json as _json
    import pandas as pd

    meta_path = os.path.join(DATASETS_DIR, "games_metadata.json")
    if not os.path.isfile(meta_path):
        logger.error(
            "_load_metadata: games_metadata.json not found at %s — "
            "browse category features will be unavailable.",
            meta_path,
        )
        return

    try:
        meta_df = pd.read_json(meta_path, lines=True)
    except Exception as exc:
        logger.error("_load_metadata: failed to read games_metadata.json: %s", exc)
        return

    loaded = 0
    for _, row in meta_df.iterrows():
        try:
            aid = int(row["app_id"])
        except (KeyError, ValueError, TypeError):
            continue

        # Normalise tags to a plain Python list of strings/dicts
        raw_tags = row.get("tags", []) if hasattr(row, "get") else []
        if isinstance(raw_tags, str):
            # Could be a JSON-encoded list or a comma-separated string
            stripped = raw_tags.strip()
            if stripped.startswith("["):
                try:
                    raw_tags = _json.loads(stripped)
                except Exception:
                    raw_tags = [t.strip() for t in stripped.split(",") if t.strip()]
            else:
                raw_tags = [t.strip() for t in stripped.split(",") if t.strip()]
        elif not isinstance(raw_tags, list):
            raw_tags = []

        description = ""
        try:
            description = str(row.get("description", "") or "")
        except Exception:
            pass

        metadata_by_id[aid] = {
            "tags": raw_tags,
            "description": description,
        }
        loaded += 1

    logger.info("_load_metadata: loaded metadata for %d games.", loaded)


# ---------------------------------------------------------------------------
# Browse helpers (task 28.2)
# ---------------------------------------------------------------------------

def _browse_record(row) -> dict:
    """Build a standard browse response record with exactly six fields.

    Fields: ``app_id``, ``title``, ``positive_ratio``, ``price_final``,
    ``date_release``, ``tags``.  Tags are resolved from the in-memory
    ``metadata_by_id`` cache.
    """
    app_id = int(row["app_id"])
    meta = metadata_by_id.get(app_id, {})
    title_col = _detect_title_col(games_df) or "title"
    return {
        "app_id": app_id,
        "title": _safe_val(row, title_col) or _safe_val(row, "title") or _safe_val(row, "name") or "",
        "positive_ratio": _safe_val(row, "positive_ratio"),
        "price_final": _safe_val(row, "price_final"),
        "date_release": str(_safe_val(row, "date_release") or ""),
        "tags": meta.get("tags", []),
    }


# ---------------------------------------------------------------------------
# Browse endpoint (tasks 28.2 + 28.3)
# ---------------------------------------------------------------------------

@app.route("/games/browse", methods=["GET"])
def browse_games():
    """Browse games by filter or category.

    Query parameters
    ----------------
    filter : str, optional
        One of ``free``, ``top``, ``new``.  Returns up to 40 games.
    category : str, optional
        A tag/genre string.  Returns up to 40 matching games sorted by
        descending ``positive_ratio``.

    Exactly one of ``filter`` or ``category`` must be provided.
    """
    import pandas as pd

    if games_df is None or "games_df" in _unavailable:
        return make_response("error", message="Games dataset unavailable.", http_code=503)

    filter_val = request.args.get("filter", "").strip().lower()
    category_val = request.args.get("category", "").strip()

    # ------------------------------------------------------------------ #
    # filter mode                                                          #
    # ------------------------------------------------------------------ #
    if filter_val:
        if filter_val not in VALID_FILTERS:
            return make_response(
                "error",
                message=(
                    f"Invalid filter '{filter_val}'. "
                    f"Valid values: {', '.join(sorted(VALID_FILTERS))}."
                ),
                http_code=400,
            )

        if filter_val == "free":
            subset = games_df[games_df["price_final"] == 0].copy()
            subset = subset.sort_values("positive_ratio", ascending=False).head(40)

        elif filter_val == "top":
            if recommendations_df is None or "recommendations_df" in _unavailable:
                return make_response(
                    "error",
                    message="Recommendations dataset unavailable.",
                    http_code=503,
                )
            counts = (
                recommendations_df[recommendations_df["is_recommended"] == 1]
                .groupby("app_id")["is_recommended"]
                .count()
                .sort_values(ascending=False)
                .head(40)
            )
            top_ids = counts.index.tolist()
            subset = games_df[games_df["app_id"].isin(top_ids)].copy()
            # Preserve popularity order
            order_map = {aid: i for i, aid in enumerate(top_ids)}
            subset["_order"] = subset["app_id"].map(order_map)
            subset = subset.sort_values("_order").head(40)

        else:  # new
            subset = games_df.copy()
            subset["_date"] = pd.to_datetime(subset["date_release"], errors="coerce")
            subset = subset.sort_values("_date", ascending=False).head(40)

        records = [_browse_record(row) for _, row in subset.iterrows()]
        return make_response(
            "success",
            data=records,
            message=f"{len(records)} game(s) for filter '{filter_val}'.",
        )

    # ------------------------------------------------------------------ #
    # category mode                                                        #
    # ------------------------------------------------------------------ #
    if category_val:
        tag_lower = category_val.lower()
        matched_rows = []
        for _, row in games_df.iterrows():
            aid = int(row["app_id"])
            tags = metadata_by_id.get(aid, {}).get("tags", [])
            tag_strings = []
            for t in tags:
                if isinstance(t, dict):
                    label = str(t.get("description", "")).lower()
                else:
                    label = str(t).lower()
                tag_strings.append(label)
            if tag_lower in tag_strings:
                matched_rows.append(row)

        if not matched_rows:
            return make_response(
                "success",
                data=[],
                message=f"No games found for category '{category_val}'.",
            )

        import pandas as _pd
        subset = _pd.DataFrame(matched_rows)
        subset = subset.sort_values("positive_ratio", ascending=False).head(40)
        records = [_browse_record(row) for _, row in subset.iterrows()]
        return make_response(
            "success",
            data=records,
            message=f"{len(records)} game(s) in category '{category_val}'.",
        )

    # ------------------------------------------------------------------ #
    # Neither filter nor category provided                                 #
    # ------------------------------------------------------------------ #
    return make_response(
        "error",
        message="Provide either 'filter' (free|top|new) or 'category' query parameter.",
        http_code=400,
    )


# ---------------------------------------------------------------------------
# Categories endpoint (task 28.3)
# ---------------------------------------------------------------------------

@app.route("/games/categories", methods=["GET"])
def list_categories():
    """Return all unique game tags with per-tag game counts, sorted alphabetically."""
    if not metadata_by_id:
        return make_response(
            "error",
            message="Metadata not loaded; category listing is unavailable.",
            http_code=503,
        )

    tag_counts: dict = {}
    for meta in metadata_by_id.values():
        for t in meta.get("tags", []):
            if isinstance(t, dict):
                label = str(t.get("description", "")).strip()
            else:
                label = str(t).strip()
            if label:
                tag_counts[label] = tag_counts.get(label, 0) + 1

    categories = [
        {"tag": tag, "count": count}
        for tag, count in sorted(tag_counts.items(), key=lambda x: x[0])
    ]
    return make_response(
        "success",
        data=categories,
        message=f"{len(categories)} unique category/categories.",
    )


# ---------------------------------------------------------------------------
# Interaction tracking endpoints (task 29)
# ---------------------------------------------------------------------------

@app.route("/interactions", methods=["POST"])
def record_interaction():
    """Record a play or buy interaction for a user.

    Request body (JSON)
    -------------------
    user_id : int  (required)
    app_id  : int  (required)
    action  : str  (required) — one of ``"play"``, ``"buy"``

    Returns
    -------
    200  — interaction recorded; ``data`` contains the stored record.
    400  — missing fields, invalid action, or non-integer ids.
    """
    from datetime import datetime, timezone

    body = request.get_json(silent=True) or {}

    # Validate required fields are present
    missing = [f for f in ("user_id", "app_id", "action") if f not in body]
    if missing:
        return make_response(
            "error",
            message=f"Missing required fields: {', '.join(missing)}.",
            http_code=400,
        )

    # Validate action value
    action = str(body["action"]).lower()
    if action not in VALID_ACTIONS:
        return make_response(
            "error",
            message=(
                f"Invalid action '{body['action']}'. "
                f"Valid values: {', '.join(sorted(VALID_ACTIONS))}."
            ),
            http_code=400,
        )

    # Cast user_id and app_id to int
    try:
        user_id = int(body["user_id"])
        app_id = int(body["app_id"])
    except (ValueError, TypeError):
        return make_response(
            "error",
            message="user_id and app_id must be integers.",
            http_code=400,
        )

    record = {
        "user_id": user_id,
        "app_id": app_id,
        "action": action,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    interaction_log.append(record)
    logger.info(
        "Interaction recorded: user=%d app=%d action=%s", user_id, app_id, action
    )

    return make_response(
        "success",
        data=record,
        message="Interaction recorded successfully.",
    )


@app.route("/interactions/<int:user_id>", methods=["GET"])
def get_interactions(user_id: int):
    """Return recorded interactions for *user_id*, descending by timestamp.

    Optional query param:
      ``action`` — filter to only ``play`` or ``buy`` interactions.
                   Returns 400 if an unrecognised value is supplied.

    Each record is enriched with a ``title`` field resolved from
    ``games_df``; falls back to ``"Unknown Game"`` when the app_id is
    not present in the dataset.

    Returns an empty ``data`` array (with a descriptive message) when no
    records exist for the given user / filter combination.
    """
    # --- optional action filter ---
    action_filter = request.args.get("action", "").strip().lower()
    if action_filter and action_filter not in VALID_ACTIONS:
        return make_response(
            "error",
            message=(
                f"Invalid action '{action_filter}'. "
                f"Valid values: {', '.join(sorted(VALID_ACTIONS))}."
            ),
            http_code=400,
        )

    # --- collect and filter records ---
    user_records = [r for r in interaction_log if r["user_id"] == user_id]
    if action_filter:
        user_records = [r for r in user_records if r["action"] == action_filter]

    # --- sort descending by timestamp ---
    user_records.sort(key=lambda r: r["timestamp"], reverse=True)

    # --- enrich with game title ---
    title_col = _detect_title_col(games_df) if games_df is not None else None
    enriched: list[dict] = []
    for record in user_records:
        enriched_record = dict(record)
        title = "Unknown Game"
        if title_col is not None:
            match = games_df[games_df["app_id"] == record["app_id"]]
            if not match.empty:
                title = str(match.iloc[0][title_col])
        enriched_record["title"] = title
        enriched.append(enriched_record)

    # --- build message ---
    filter_info = f" (action={action_filter})" if action_filter else ""
    if not enriched:
        return make_response(
            "success",
            data=[],
            message=f"No interactions found for user {user_id}{filter_info}.",
        )

    return make_response(
        "success",
        data=enriched,
        message=f"{len(enriched)} interaction(s) for user {user_id}{filter_info}.",
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    load_all_artefacts()
    app.run(host="0.0.0.0", port=5000, debug=False)
