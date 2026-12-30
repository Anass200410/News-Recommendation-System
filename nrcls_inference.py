"""CPU inference adapter for the NRCLS artifacts exported by system01.ipynb."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

import joblib
import numpy as np
import pandas as pd
import torch
from torch import nn
import torch.nn.functional as F


def masked_softmax(scores: torch.Tensor, mask: torch.Tensor, dim: int = -1) -> torch.Tensor:
    scores = scores.float().masked_fill(~mask, -1e9)
    weights = torch.softmax(scores, dim) * mask
    return weights / weights.sum(dim=dim, keepdim=True).clamp_min(1e-9)


class AdditiveAttention(nn.Module):
    def __init__(self, dim: int, units: int = 200) -> None:
        super().__init__()
        self.proj = nn.Linear(dim, units)
        self.score = nn.Linear(units, 1, bias=False)

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        weights = masked_softmax(self.score(torch.tanh(self.proj(x))).squeeze(-1), mask)
        return (weights.to(x.dtype)[..., None] * x).sum(-2)


class CandidateGAT(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.d = dim
        self.W1 = nn.Linear(dim, dim, bias=False)
        self.W2 = nn.Linear(dim, dim, bias=False)
        self.ffn = nn.Sequential(nn.Linear(2 * dim, dim), nn.ReLU(), nn.Linear(dim, dim))

    def forward(self, center: torch.Tensor, neigh: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        scores = (self.W1(center)[:, :, None] * self.W2(neigh)).sum(-1).float() / self.d**0.5
        agg = (masked_softmax(scores, mask).to(neigh.dtype)[..., None] * neigh).sum(2)
        return center + mask.any(-1, keepdim=True) * self.ffn(torch.cat([center, agg], -1))


class LongTermEncoder(nn.Module):
    def __init__(self, dim: int, n_layers: int = 3) -> None:
        super().__init__()
        self.d = dim
        self.init_pool = AdditiveAttention(dim)
        self.q = nn.ModuleList([nn.Linear(dim, dim, bias=False) for _ in range(n_layers)])
        self.k = nn.ModuleList([nn.Linear(dim, dim, bias=False) for _ in range(n_layers)])
        self.up = nn.ModuleList([nn.Linear(2 * dim, dim) for _ in range(n_layers)])
        self.norm = nn.ModuleList([nn.LayerNorm(dim) for _ in range(n_layers)])

    def forward(self, clicks: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        user = self.init_pool(clicks, mask)
        for q, k, up, norm in zip(self.q, self.k, self.up, self.norm):
            weights = masked_softmax((q(user)[:, None] * k(clicks)).sum(-1) / self.d**0.5, mask)
            agg = (weights.to(clicks.dtype)[..., None] * clicks).sum(1)
            user = norm(user + up(F.relu(torch.cat([user, agg], -1))))
        return user


class ShortTermEncoder(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.d = dim
        self.pad_news = nn.Parameter(torch.randn(dim) * 0.02)
        self.topic_pool = AdditiveAttention(dim)
        self.W5 = nn.Linear(dim, dim, bias=False)
        self.W6 = nn.Linear(dim, dim, bias=False)
        self.W7 = nn.Linear(dim, dim, bias=False)
        self.W8 = nn.Linear(2 * dim, dim, bias=False)
        self.q = nn.Linear(dim, 1, bias=False)
        self.conv = nn.Conv1d(3 * dim, dim, 3, padding=1)
        self.cnn_att = AdditiveAttention(dim)
        self.W9 = nn.Linear(2 * dim, dim)

    def forward(
        self,
        recent: torch.Tensor,
        recent_mask: torch.Tensor,
        groups: torch.Tensor,
        candidate: torch.Tensor,
        candidate_sub: torch.Tensor,
    ) -> torch.Tensor:
        batch, candidates, dim = candidate.shape
        length = recent.shape[1]
        valid = groups >= 0
        rows = torch.arange(batch, device=groups.device)[:, None, None]
        grouped = recent[rows, groups.clamp_min(0)]
        grouped = torch.where(valid[..., None], grouped, self.pad_news.to(grouped.dtype))
        active = valid.any(-1)
        topic = self.topic_pool(grouped, torch.ones_like(valid))
        affinity = torch.tanh(
            (
                torch.einsum("bfd,bcd->bcf", self.W5(topic), candidate)
                + torch.einsum("bfd,bcd->bcf", self.W6(topic), candidate_sub)
            )
            / self.d**0.5
        )
        candidate_projection = self.W8(torch.cat([candidate, candidate_sub], -1))
        interaction = self.W7(topic)[:, None] + candidate_projection[:, :, None] * affinity[..., None]
        scores = self.q(torch.tanh(interaction)).squeeze(-1)
        topic_weights = masked_softmax(scores, active[:, None].expand_as(scores))
        user_topic = torch.einsum("bcf,bfd->bcd", topic_weights.to(topic.dtype), topic)

        history = recent[:, None].expand(batch, candidates, length, dim)
        candidate_seq = candidate[:, :, None].expand(batch, candidates, length, dim)
        mask = recent_mask[:, None].expand(batch, candidates, length).reshape(batch * candidates, length)
        conv_input = torch.cat([history, candidate_seq, history * candidate_seq], -1)
        conv_input = conv_input.reshape(batch * candidates, length, 3 * dim) * mask[..., None]
        conv_output = F.relu(self.conv(conv_input.transpose(1, 2))).transpose(1, 2)
        user_cnn = self.cnn_att(conv_output, mask).reshape(batch, candidates, dim)
        return self.W9(torch.cat([user_topic, user_cnn], -1))


class NRCLSScorer(nn.Module):
    """The scoring-side modules; article vectors are exported by the notebook."""

    def __init__(self, cfg: dict[str, Any], n_subcategories: int, neighbors: np.ndarray) -> None:
        super().__init__()
        dim = int(cfg["DIM"])
        self.cfg = dict(cfg)
        self.gat = CandidateGAT(dim)
        self.long = LongTermEncoder(dim)
        self.short = ShortTermEncoder(dim)
        self.topic_emb = nn.Embedding(n_subcategories + 1, dim)
        self.fnn = nn.Sequential(
            nn.Linear(2 * dim, dim),
            nn.ReLU(),
            nn.Dropout(cfg["DROPOUT"]),
            nn.Linear(dim, dim),
        )
        self.recency = nn.Sequential(nn.Linear(1, 16), nn.ReLU(), nn.Linear(16, 1))
        self.register_buffer("NB", torch.as_tensor(neighbors, dtype=torch.long))

    def score(
        self,
        history: torch.Tensor,
        groups: torch.Tensor,
        candidates: torch.Tensor,
        age: torch.Tensor,
        history_vectors: torch.Tensor,
        candidate_vectors: torch.Tensor,
        all_vectors: torch.Tensor,
        sub_ids: torch.Tensor,
    ) -> torch.Tensor:
        mask = history > 0
        neighbors = self.NB[history]
        clicks = history_vectors
        if self.cfg["USE_GAT"]:
            clicks = self.gat(history_vectors, all_vectors[neighbors], neighbors > 0)

        user_long = torch.zeros_like(candidate_vectors)
        user_short = torch.zeros_like(candidate_vectors)
        if self.cfg["USE_LONG"]:
            user_long = self.long(clicks, mask)[:, None].expand_as(candidate_vectors)
        if self.cfg["USE_SHORT"]:
            candidate_sub = self.topic_emb(sub_ids[candidates])
            user_short = self.short(
                history_vectors[:, -self.cfg["RECENT_L"] :],
                mask[:, -self.cfg["RECENT_L"] :],
                groups,
                candidate_vectors,
                candidate_sub,
            )

        user = self.fnn(torch.cat([user_long, user_short], -1))
        scores = (user.float() * candidate_vectors.float()).sum(-1) / self.cfg["DIM"] ** 0.5
        if self.cfg["USE_RECENCY"]:
            scores = scores + self.recency(age[..., None]).squeeze(-1).float()
        return scores


class NRCLSRuntime:
    """Loads the three files exported at the end of ``system01.ipynb``."""

    REQUIRED_FILES = ("nrcls.pt", "news_vectors.npy", "bundle.joblib")

    def __init__(self, artifact_dir: str | Path) -> None:
        self.artifact_dir = Path(artifact_dir)
        missing = [name for name in self.REQUIRED_FILES if not (self.artifact_dir / name).is_file()]
        if missing:
            raise FileNotFoundError(f"Artefacts NRCLS absents : {', '.join(missing)}")

        self.bundle = joblib.load(self.artifact_dir / "bundle.joblib")
        self.cfg = dict(self.bundle["config"])
        self.news = self.bundle["news"].reset_index(drop=True).copy()
        self.nid2idx = {str(key): int(value) for key, value in self.bundle["nid2idx"].items()}
        self.idx2nid = {value: key for key, value in self.nid2idx.items()}
        self.cat2idx = dict(self.bundle["cat2idx"])
        self.sub2idx = dict(self.bundle["sub2idx"])
        self.first_seen = np.asarray(self.bundle["first_seen"], dtype="datetime64[s]")
        self.neighbors = np.asarray(self.bundle["neighbors"], dtype=np.int64)
        self.vectors = np.load(self.artifact_dir / "news_vectors.npy").astype(np.float32, copy=False)
        if self.vectors.shape[0] != len(self.first_seen) or len(self.idx2nid) + 1 != self.vectors.shape[0]:
            raise ValueError("Les identifiants, le bundle et news_vectors.npy ne correspondent pas.")

        subcategory_ids = [self.sub2idx.get(value, 0) for value in self.news["subcategory"].fillna("unknown")]
        self.sub_ids = torch.as_tensor([0, *subcategory_ids], dtype=torch.long)
        if len(self.sub_ids) != len(self.vectors):
            raise ValueError("La table de catégories ne correspond pas aux vecteurs exportés.")

        self.vector_tensor = torch.from_numpy(self.vectors)
        self.scorer = NRCLSScorer(self.cfg, len(self.sub2idx), self.neighbors)
        try:
            state = torch.load(self.artifact_dir / "nrcls.pt", map_location="cpu", weights_only=True)
        except TypeError:  # compatibility with older PyTorch versions
            state = torch.load(self.artifact_dir / "nrcls.pt", map_location="cpu")
        missing_keys, _unexpected = self.scorer.load_state_dict(state, strict=False)
        if missing_keys:
            raise ValueError(f"Poids NRCLS manquants pour l'inférence : {missing_keys}")
        self.scorer.eval()

        self.catalog = []
        for row in self.news.to_dict(orient="records"):
            row["news_id"] = str(row["news_id"])
            self.catalog.append(row)
        self.by_id = {row["news_id"]: row for row in self.catalog}

    def history_indices(self, history_ids: Iterable[str]) -> list[int]:
        return [self.nid2idx[str(news_id)] for news_id in history_ids if str(news_id) in self.nid2idx]

    def _history_groups(self, history: np.ndarray) -> np.ndarray:
        length = int(self.cfg["MAX_HISTORY"])
        recent_length = int(self.cfg["RECENT_L"])
        n_groups = int(self.cfg["F_SUB"])
        per_group = int(self.cfg["N_PER_SUB"])
        groups = np.full((1, n_groups, per_group), -1, dtype=np.int64)
        grouped_positions: dict[int, list[int]] = {}
        recent_start = length - recent_length
        for position in range(recent_length - 1, -1, -1):
            news_idx = int(history[recent_start + position])
            if news_idx:
                subcategory = int(self.sub_ids[news_idx])
                grouped_positions.setdefault(subcategory, []).append(position)
        ordered = sorted(grouped_positions.values(), key=len, reverse=True)[:n_groups]
        for group_idx, positions in enumerate(ordered):
            groups[0, group_idx, : min(len(positions), per_group)] = positions[:per_group]
        return groups

    @torch.inference_mode()
    def rank(
        self,
        history_ids: Iterable[str],
        candidate_ids: Iterable[str],
        now: Any = None,
        chunk_size: int = 256,
    ) -> list[tuple[str, float]]:
        history = self.history_indices(history_ids)[-int(self.cfg["MAX_HISTORY"]) :]
        candidates = list(dict.fromkeys(str(item) for item in candidate_ids if str(item) in self.nid2idx))
        if not candidates:
            return []

        max_history = int(self.cfg["MAX_HISTORY"])
        history_array = np.zeros((1, max_history), dtype=np.int64)
        if history:
            history_array[0, -len(history) :] = history
        groups = torch.from_numpy(self._history_groups(history_array[0]))
        history_tensor = torch.from_numpy(history_array)
        history_vectors = self.vector_tensor[history_tensor]

        if now is None:
            now = pd.Timestamp.utcnow().tz_localize(None).to_datetime64().astype("datetime64[s]")
        elif hasattr(now, "tzinfo") and now.tzinfo is not None:
            now = now.replace(tzinfo=None)
        current = np.asarray([now], dtype="datetime64[s]")
        ranked: list[tuple[str, float]] = []
        for start in range(0, len(candidates), max(1, chunk_size)):
            batch_ids = candidates[start : start + max(1, chunk_size)]
            candidate_indices = np.asarray([self.nid2idx[item] for item in batch_ids], dtype=np.int64)
            candidate_tensor = torch.from_numpy(candidate_indices[None, :])
            candidate_vectors = self.vector_tensor[candidate_tensor]
            elapsed_hours = (current[:, None] - self.first_seen[candidate_indices][None, :]).astype(np.float32) / 3600
            age = torch.from_numpy((np.log1p(np.maximum(elapsed_hours, 0)) / 5).astype(np.float32))
            scores = self.scorer.score(
                history_tensor,
                groups,
                candidate_tensor,
                age,
                history_vectors,
                candidate_vectors,
                self.vector_tensor,
                self.sub_ids,
            )[0]
            ranked.extend((news_id, float(score)) for news_id, score in zip(batch_ids, scores.tolist()))
        ranked.sort(key=lambda pair: pair[1], reverse=True)
        return ranked
