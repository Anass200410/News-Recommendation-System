from __future__ import annotations

import csv
import hashlib
import html
import json
import math
import os
import re
import secrets
import sqlite3
from collections import Counter
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator, Literal
from urllib.parse import urlparse

from dotenv import load_dotenv
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from nrcls_inference import NRCLSRuntime


ROOT = Path(__file__).resolve().parent
FEATURE_IMAGE_PATHS = {
    "N10960": ROOT / "frontend" / "public" / "images" / "lead-story-n10960-autumn-soup.png",
}
load_dotenv(ROOT / ".env")
NEWS_PATH = Path(os.getenv("NEWS_PATH", ROOT / "data" / "test" / "news.tsv"))
BEHAVIORS_PATH = Path(os.getenv("BEHAVIORS_PATH", ROOT / "data" / "train" / "behaviors.tsv"))


def default_artifact_dir() -> Path:
    filenames = NRCLSRuntime.REQUIRED_FILES
    for candidate in (ROOT / "Output", ROOT / "OUTPUT", ROOT, ROOT / "nrcls_v3"):
        if all((candidate / filename).is_file() for filename in filenames):
            return candidate
    return ROOT


ARTIFACT_DIR = Path(os.getenv("NRCLS_ARTIFACT_DIR") or default_artifact_dir())
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", ROOT / "lebrief_local.sqlite3"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
CATEGORY_IMAGE_DIR = ROOT / "Category Images"

def clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    value = html.unescape(value)
    value = re.sub(r"<[^>]+>|https?://\S+", " ", value)
    return " ".join(value.split())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime | None = None) -> str:
    return (value or utc_now()).isoformat(timespec="seconds")


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database() -> None:
    with database() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                preferences TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                news_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                impression_id INTEGER,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_interactions_user_time
                ON interactions(user_id, created_at DESC);
            CREATE TABLE IF NOT EXISTS feed_impressions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                candidate_ids TEXT NOT NULL,
                mode TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )


def password_digest(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return f"{salt.hex()}${digest.hex()}"


def password_matches(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        candidate = password_digest(password, bytes.fromhex(salt_hex)).split("$", 1)[1]
        return secrets.compare_digest(candidate, digest_hex)
    except (ValueError, TypeError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class ArticleCatalog:
    def __init__(self, news_path: Path, behaviors_path: Path, artifact_dir: Path) -> None:
        self.runtime: NRCLSRuntime | None = None
        self.model_error: str | None = None
        self.popularity: Counter[str] = Counter()
        self.news: list[dict[str, Any]] = []
        self.by_id: dict[str, dict[str, Any]] = {}
        self.news_path = news_path
        self.behaviors_path = behaviors_path

        try:
            self.runtime = NRCLSRuntime(artifact_dir)
            self.news = [self._from_model_row(row) for row in self.runtime.catalog]
            print(f"NRCLS chargé depuis {artifact_dir}")
        except Exception as exc:
            self.model_error = str(exc)
            self.news = self._read_news(news_path)
            print(f"NRCLS indisponible ; recommandations de démonstration activées : {exc}")

        self.by_id = {article["news_id"]: article for article in self.news}
        self._read_popularity(behaviors_path)
        self.categories = self._make_categories()

    def _from_model_row(self, row: dict[str, Any]) -> dict[str, Any]:
        news_id = str(row["news_id"])
        idx = self.runtime.nid2idx.get(news_id, 0) if self.runtime else 0
        image_value = row.get("image_url") or row.get("image")
        image_url = image_value if isinstance(image_value, str) and image_value else ""
        featured_image = FEATURE_IMAGE_PATHS.get(news_id)
        if not image_url and featured_image and featured_image.is_file():
            image_url = f"/images/{featured_image.name}"
        date = None
        if self.runtime and idx < len(self.runtime.first_seen):
            raw_date = self.runtime.first_seen[idx]
            if not np_is_nat(raw_date):
                date = str(raw_date.astype("datetime64[D]"))
        return {
            "news_id": news_id,
            "category": str(row.get("category") or "unknown"),
            "subcategory": str(row.get("subcategory") or "unknown"),
            "title": clean_text(row.get("title")) or "Article sans titre",
            "abstract": clean_text(row.get("abstract")),
            "url": str(row.get("url") or ""),
            "image_url": image_url,
            "published_at": date,
            "source": source_name(str(row.get("url") or "")),
        }

    def _read_news(self, path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            raise FileNotFoundError(f"Catalogue d'articles introuvable : {path}")
        articles: list[dict[str, Any]] = []
        # TSV lines contain JSON entity columns with commas, so only read the first six fields.
        import pandas as pd

        frame = pd.read_csv(
            path,
            sep="\t",
            names=["news_id", "category", "subcategory", "title", "abstract", "url", "title_entities", "abstract_entities"],
            usecols=["news_id", "category", "subcategory", "title", "abstract", "url"],
            quoting=csv.QUOTE_NONE,
            keep_default_na=False,
        )
        frame = frame.drop_duplicates("news_id")
        for row in frame.to_dict(orient="records"):
            articles.append(
                {
                    "news_id": str(row["news_id"]),
                    "category": clean_text(row["category"]).lower() or "unknown",
                    "subcategory": clean_text(row["subcategory"]).lower() or "unknown",
                    "title": clean_text(row["title"]) or "Article sans titre",
                    "abstract": clean_text(row["abstract"]),
                    "url": str(row["url"] or ""),
                    "published_at": None,
                    "source": source_name(str(row["url"] or "")),
                }
            )
        return articles

    def _read_popularity(self, path: Path) -> None:
        if not path.is_file():
            return
        try:
            with path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle, delimiter="\t")
                for row in reader:
                    if len(row) < 5:
                        continue
                    for impression in row[4].split():
                        try:
                            news_id, label = impression.rsplit("-", 1)
                            if label == "1":
                                self.popularity[news_id] += 1
                        except ValueError:
                            continue
        except OSError as exc:
            print(f"Impossible de lire les comportements MIND : {exc}")

    def _make_categories(self) -> list[dict[str, Any]]:
        counts: dict[str, Counter[str]] = {}
        for article in self.news:
            category = article["category"]
            counts.setdefault(category, Counter())[article["subcategory"]] += 1
        return [
            {
                "name": category,
                "count": sum(subcategories.values()),
                "subcategories": [
                    {"name": name, "count": count}
                    for name, count in subcategories.most_common()
                ],
            }
            for category, subcategories in sorted(counts.items(), key=lambda item: item[0])
        ]

    def list_articles(
        self,
        category: str | None = None,
        subcategory: str | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 24,
    ) -> list[dict[str, Any]]:
        category_key = category.lower() if category else None
        subcategory_key = subcategory.lower() if subcategory else None
        query_key = query.strip().casefold() if query else None
        rows = self.news
        if category_key:
            rows = [row for row in rows if row["category"] == category_key]
        if subcategory_key:
            rows = [row for row in rows if row["subcategory"] == subcategory_key]
        if query_key:
            rows = [row for row in rows if query_key in row["title"].casefold() or query_key in row["abstract"].casefold()]
        return rows[offset : offset + limit]

    def candidate_pool(
        self,
        history_ids: list[str],
        preferences: list[str],
        limit: int = 1200,
    ) -> list[dict[str, Any]]:
        read = set(history_ids)
        categories = Counter(preferences)
        for news_id in history_ids[-50:]:
            row = self.by_id.get(news_id)
            if row:
                categories[row["category"]] += 1.5
        if not categories:
            categories = Counter()

        max_pop = max(self.popularity.values(), default=1)
        scored: list[tuple[float, int, dict[str, Any]]] = []
        for order, article in enumerate(self.news):
            if article["news_id"] in read:
                continue
            popularity = math.log1p(self.popularity.get(article["news_id"], 0)) / math.log1p(max_pop)
            category_score = float(categories.get(article["category"], 0))
            scored.append((category_score * 2.0 + popularity, order, article))
        scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
        # Keep candidate generation bounded before the neural model ranks the pool.
        return [item[2] for item in scored[:limit]]

    def recommend(
        self,
        history_ids: list[str],
        preferences: list[str],
        limit: int,
    ) -> tuple[list[dict[str, Any]], str, str]:
        candidates = self.candidate_pool(history_ids, preferences)
        if not candidates:
            return [], "cold_start", "Aucun article disponible pour ces critères."

        if self.runtime and history_ids:
            scores = self.runtime.rank(history_ids, [item["news_id"] for item in candidates])
            by_id = {news_id: score for news_id, score in scores}
            candidates.sort(key=lambda item: by_id.get(item["news_id"], float("-inf")), reverse=True)
            mode = "model"
            reason = "Classé par NRCLS à partir de votre historique de lecture."
        else:
            mode = "fallback"
            if history_ids:
                reason = "Le modèle NRCLS n'est pas encore chargé ; classement basé sur vos thèmes et lectures."
            else:
                reason = "Nouveau profil : articles populaires et thèmes choisis, en attendant votre historique."

        selected = diversify(candidates, limit)
        return selected, mode, reason


def np_is_nat(value: Any) -> bool:
    import numpy as np

    return bool(np.isnat(value))


def source_name(url: str) -> str:
    try:
        hostname = urlparse(url).netloc.lower().removeprefix("www.")
        if "msn.com" in hostname:
            return "MSN"
        return hostname.split(".")[0].replace("msn", "MSN").title() if hostname else "LeBrief"
    except ValueError:
        return "LeBrief"


def diversify(items: list[dict[str, Any]], limit: int, max_per_category: int = 5) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    for item in items:
        category = item["category"]
        if counts[category] < max_per_category and len(selected) < limit:
            selected.append(item)
            counts[category] += 1
        else:
            deferred.append(item)
    if len(selected) < limit:
        selected.extend(deferred[: limit - len(selected)])
    return selected[:limit]


catalog: ArticleCatalog | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global catalog
    init_database()
    catalog = ArticleCatalog(NEWS_PATH, BEHAVIORS_PATH, ARTIFACT_DIR)
    yield


app = FastAPI(title="LeBrief — API de recommandations", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN, "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def active_catalog() -> ArticleCatalog:
    if catalog is None:
        raise HTTPException(status_code=503, detail="Le catalogue n'est pas encore prêt.")
    return catalog


def user_payload(row: sqlite3.Row) -> dict[str, Any]:
    preferences = json.loads(row["preferences"] or "[]")
    with database() as conn:
        history_count = conn.execute(
            "SELECT COUNT(DISTINCT news_id) FROM interactions WHERE user_id=? AND kind IN ('click','like','save')",
            (row["id"],),
        ).fetchone()[0]
        saved_count = conn.execute(
            "SELECT COUNT(DISTINCT news_id) FROM interactions WHERE user_id=? AND kind='save'",
            (row["id"],),
        ).fetchone()[0]
    return {
        "id": row["id"],
        "email": row["email"],
        "display_name": row["display_name"],
        "preferences": preferences,
        "history_count": history_count,
        "saved_count": saved_count,
        "created_at": row["created_at"],
    }


def issue_session(user_id: int) -> str:
    token = secrets.token_urlsafe(36)
    expires_at = (utc_now() + timedelta(days=14)).isoformat(timespec="seconds")
    with database() as conn:
        conn.execute(
            "INSERT INTO sessions(token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_digest(token), user_id, expires_at),
        )
    return token


def get_current_user(authorization: str | None = Header(default=None)) -> sqlite3.Row:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Connecte-toi pour continuer.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Session invalide.")
    with database() as conn:
        row = conn.execute(
            """SELECT users.* FROM sessions JOIN users ON users.id=sessions.user_id
               WHERE sessions.token_hash=? AND sessions.expires_at>?""",
            (token_digest(token), iso()),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Session expirée. Reconnecte-toi.")
    return row


def user_history(user_id: int, limit: int = 50, kind: str | None = None) -> list[dict[str, Any]]:
    sql = "SELECT news_id, kind, created_at FROM interactions WHERE user_id=?"
    args: list[Any] = [user_id]
    if kind == "saved":
        sql += " AND kind='save'"
    elif kind == "liked":
        sql += " AND kind='like'"
    elif kind == "history":
        sql += " AND kind IN ('click','like','save')"
    sql += " ORDER BY created_at DESC, id DESC LIMIT ?"
    args.append(limit)
    with database() as conn:
        rows = conn.execute(sql, args).fetchall()
    result = []
    seen: set[str] = set()
    for row in rows:
        if row["news_id"] in seen:
            continue
        seen.add(row["news_id"])
        article = active_catalog().by_id.get(row["news_id"])
        if article:
            result.append({**article, "interaction": row["kind"], "read_at": row["created_at"]})
    return result


class AuthRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=6, max_length=128)


class RegisterRequest(AuthRequest):
    display_name: str = Field(min_length=2, max_length=60)
    preferences: list[str] = Field(default_factory=list, max_length=20)


class PreferencesRequest(BaseModel):
    categories: list[str] = Field(default_factory=list, max_length=20)


class InteractionRequest(BaseModel):
    news_id: str
    kind: Literal["click", "like", "save", "dismiss"]
    impression_id: int | None = None


@app.get("/api/health")
def health(store: ArticleCatalog = Depends(active_catalog)) -> dict[str, Any]:
    return {
        "status": "ok",
        "news_count": len(store.news),
        "model_loaded": store.runtime is not None,
        "recommendation_mode": "nrcls" if store.runtime else "fallback",
        "model_message": None if store.runtime else store.model_error,
        "artifact_dir": str(ARTIFACT_DIR),
    }


@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, store: ArticleCatalog = Depends(active_catalog)) -> dict[str, Any]:
    email = payload.email.strip().lower()
    valid_categories = {item["name"] for item in store.categories}
    preferences = [item for item in dict.fromkeys(payload.preferences) if item in valid_categories]
    with database() as conn:
        try:
            cursor = conn.execute(
                "INSERT INTO users(email, display_name, password_hash, preferences, created_at) VALUES (?, ?, ?, ?, ?)",
                (email, payload.display_name.strip(), password_digest(payload.password), json.dumps(preferences), iso()),
            )
            user_id = cursor.lastrowid
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Cette adresse e-mail possède déjà un compte.") from exc
        user = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    return {"token": issue_session(user_id), "user": user_payload(user)}


@app.post("/api/auth/login")
def login(payload: AuthRequest) -> dict[str, Any]:
    with database() as conn:
        user = conn.execute("SELECT * FROM users WHERE email=?", (payload.email.strip().lower(),)).fetchone()
    if user is None or not password_matches(payload.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Adresse e-mail ou mot de passe incorrect.")
    return {"token": issue_session(user["id"]), "user": user_payload(user)}


@app.post("/api/auth/logout")
def logout(user: sqlite3.Row = Depends(get_current_user), authorization: str | None = Header(default=None)) -> dict[str, bool]:
    token = authorization.split(" ", 1)[1].strip() if authorization else ""
    with database() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))
    return {"ok": True}


@app.get("/api/me")
def me(user: sqlite3.Row = Depends(get_current_user)) -> dict[str, Any]:
    return user_payload(user)


@app.get("/api/categories")
def categories(store: ArticleCatalog = Depends(active_catalog)) -> list[dict[str, Any]]:
    return store.categories


@app.get("/api/articles")
def articles(
    category: str | None = None,
    subcategory: str | None = None,
    q: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(24, ge=1, le=60),
    store: ArticleCatalog = Depends(active_catalog),
) -> dict[str, Any]:
    rows = store.list_articles(category, subcategory, q, offset, limit)
    return {"items": rows, "offset": offset, "limit": limit, "count": len(rows)}


@app.get("/api/articles/{news_id}")
def article(news_id: str, store: ArticleCatalog = Depends(active_catalog)) -> dict[str, Any]:
    row = store.by_id.get(news_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Article introuvable.")
    return row


@app.get("/api/category-images/{category}/{filename}")
def category_image_asset(category: str, filename: str) -> FileResponse:
    if not re.fullmatch(r"[a-z0-9-]+", category) or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Image de rubrique introuvable.")
    image_path = (CATEGORY_IMAGE_DIR / category / filename).resolve()
    if CATEGORY_IMAGE_DIR.resolve() not in image_path.parents or not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image de rubrique introuvable.")
    return FileResponse(image_path, headers={"Cache-Control": "public, max-age=0, must-revalidate"})


@app.get("/api/recommendations")
def recommendations(
    limit: int = Query(18, ge=1, le=40),
    user: sqlite3.Row = Depends(get_current_user),
    store: ArticleCatalog = Depends(active_catalog),
) -> dict[str, Any]:
    preferences = json.loads(user["preferences"] or "[]")
    history = user_history(user["id"], limit=100, kind="history")
    history_ids = [item["news_id"] for item in reversed(history)]
    items, mode, reason = store.recommend(history_ids, preferences, limit)
    with database() as conn:
        cursor = conn.execute(
            "INSERT INTO feed_impressions(user_id, candidate_ids, mode, created_at) VALUES (?, ?, ?, ?)",
            (user["id"], json.dumps([item["news_id"] for item in items]), mode, iso()),
        )
        impression_id = cursor.lastrowid
    return {"items": items, "mode": mode, "reason": reason, "impression_id": impression_id}


@app.get("/api/history")
def history(
    kind: Literal["history", "saved", "liked"] = "history",
    limit: int = Query(50, ge=1, le=100),
    user: sqlite3.Row = Depends(get_current_user),
) -> dict[str, Any]:
    return {"items": user_history(user["id"], limit=limit, kind=kind)}


@app.post("/api/interactions", status_code=status.HTTP_201_CREATED)
def add_interaction(
    payload: InteractionRequest,
    user: sqlite3.Row = Depends(get_current_user),
    store: ArticleCatalog = Depends(active_catalog),
) -> dict[str, Any]:
    if payload.news_id not in store.by_id:
        raise HTTPException(status_code=404, detail="Article introuvable.")
    if payload.impression_id is not None:
        with database() as conn:
            impression = conn.execute(
                "SELECT id FROM feed_impressions WHERE id=? AND user_id=?",
                (payload.impression_id, user["id"]),
            ).fetchone()
        if impression is None:
            raise HTTPException(status_code=404, detail="Session de recommandations introuvable.")
    with database() as conn:
        conn.execute(
            "INSERT INTO interactions(user_id, news_id, kind, impression_id, created_at) VALUES (?, ?, ?, ?, ?)",
            (user["id"], payload.news_id, payload.kind, payload.impression_id, iso()),
        )
    return {"ok": True}


@app.put("/api/preferences")
def update_preferences(
    payload: PreferencesRequest,
    user: sqlite3.Row = Depends(get_current_user),
    store: ArticleCatalog = Depends(active_catalog),
) -> dict[str, Any]:
    valid_categories = {item["name"] for item in store.categories}
    preferences = [item for item in dict.fromkeys(payload.categories) if item in valid_categories]
    with database() as conn:
        conn.execute("UPDATE users SET preferences=? WHERE id=?", (json.dumps(preferences), user["id"]))
        updated = conn.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
    return user_payload(updated)


@app.get("/api/admin/metrics")
def admin_metrics(store: ArticleCatalog = Depends(active_catalog)) -> dict[str, Any]:
    with database() as conn:
        impressions = conn.execute("SELECT COUNT(*) FROM feed_impressions").fetchone()[0]
        served = conn.execute("SELECT candidate_ids FROM feed_impressions").fetchall()
        click_rows = conn.execute(
            "SELECT COUNT(DISTINCT impression_id) FROM interactions WHERE kind='click' AND impression_id IS NOT NULL"
        ).fetchone()[0]
        accounts = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        interactions = conn.execute("SELECT COUNT(*) FROM interactions").fetchone()[0]
        modes = conn.execute("SELECT mode, COUNT(*) AS count FROM feed_impressions GROUP BY mode").fetchall()
    item_count = sum(len(json.loads(row["candidate_ids"] or "[]")) for row in served)
    return {
        "users": accounts,
        "feed_sessions": impressions,
        "articles_shown": item_count,
        "click_sessions": click_rows,
        "ctr": round(100 * click_rows / impressions, 1) if impressions else 0,
        "interactions": interactions,
        "model_loaded": store.runtime is not None,
        "modes": {row["mode"]: row["count"] for row in modes},
    }
