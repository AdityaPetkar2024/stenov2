"""Embeddings + cross-encoder reranking. Cohere (multilingual, 1024-d) or Jina; local fallbacks are labelled."""
from __future__ import annotations

import hashlib
import math
import re

from .. import config
from . import providers

DIM = 1024
PREPROCESSING_VERSION = "header+content/v1"  # what text is embedded for a chunk: "[contextual header]\n<content>"

# What each provider embeds with. Part of the index fingerprint, so a change of model, size or task never
# lets old vectors be searched with new query vectors.
SPECS = {
    "cohere": {"model": "embed-multilingual-v3.0", "dimensions": 1024,
               "document_task": "search_document", "query_task": "search_query"},
    "jina": {"model": "jina-embeddings-v3", "dimensions": DIM,
             "document_task": "retrieval.passage", "query_task": "retrieval.query"},
    "openai": {"model": None, "dimensions": DIM, "document_task": None, "query_task": None},
    "local_hash": {"model": "md5-word+trigram/v1", "dimensions": DIM, "document_task": None, "query_task": None},
}


class EmbeddingUnavailable(RuntimeError):
    """The embedding provider the index was built with cannot embed this query right now."""


def provider() -> str:
    """The embedding provider the configuration asks for (the index may record a fallback: see spec)."""
    if config.COHERE_API_KEY:
        return "cohere"
    if config.JINA_API_KEY:
        return "jina"
    return "openai" if config.OPENAI_API_KEY else "local_hash"


def spec(name: str | None = None) -> dict:
    name = name or provider()
    s = dict(SPECS[name])
    if name == "openai":
        s["model"] = config.OPENAI_EMBED_MODEL
    return {"provider": name, **s, "preprocessing_version": PREPROCESSING_VERSION}


def reranker() -> str:
    """The cross-encoder the configuration asks for, or 'local' when none is configured."""
    if config.COHERE_API_KEY:
        return "cohere"
    if config.JINA_API_KEY:
        return "jina"
    return "local"


def has_cross_encoder() -> bool:
    return reranker() != "local" and not providers.is_open(reranker() + "_rerank")


def _local_embed(text: str) -> list[float]:
    """Hashed word + char-trigram vector. Not semantic; only for offline development."""
    v = [0.0] * DIM
    toks = re.findall(r"\w+", text.lower())
    grams = toks + [t[i:i + 3] for t in toks for i in range(max(1, len(t) - 2))]
    for g in grams:
        h = int(hashlib.md5(g.encode()).hexdigest(), 16)
        v[h % DIM] += 1.0 if (h >> 12) & 1 else -1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def embed(texts: list[str], input_type: str, name: str | None = None) -> list[list[float]]:
    """input_type: 'search_document' or 'search_query'. name: the provider to use (default: the configured one).
    Never switches provider by itself: a failure raises EmbeddingUnavailable, and the caller decides (the index
    build records a labelled fallback, a query falls back to keyword search). Vectors are validated."""
    name = name or provider()
    if name == "local_hash":
        return [_local_embed(t) for t in texts]
    try:
        if name == "cohere":
            out = []
            for i in range(0, len(texts), 90):
                body = providers.call("cohere_embed", "https://api.cohere.com/v2/embed",
                                      headers={"Authorization": f"Bearer {config.COHERE_API_KEY}"},
                                      json={"model": SPECS["cohere"]["model"], "texts": texts[i:i + 90],
                                            "input_type": input_type, "embedding_types": ["float"]})
                out += body["embeddings"]["float"]
        elif name == "jina":
            task = SPECS["jina"]["document_task"] if input_type == "search_document" else SPECS["jina"]["query_task"]
            out = []
            for i in range(0, len(texts), 64):
                body = providers.call("jina_embed", "https://api.jina.ai/v1/embeddings",
                                      headers={"Authorization": f"Bearer {config.JINA_API_KEY}"},
                                      json={"model": SPECS["jina"]["model"], "task": task, "dimensions": DIM,
                                            "input": texts[i:i + 64]})
                out += [d["embedding"] for d in body["data"]]
        elif name == "openai":
            out = _openai_embed(texts)
        else:
            raise EmbeddingUnavailable(f"unknown embedding provider {name}")
    except providers.ProviderError as e:
        raise EmbeddingUnavailable(str(e)) from e
    except (KeyError, TypeError) as e:
        raise EmbeddingUnavailable(f"{name}: unexpected response shape ({e})") from e
    validate(out, len(texts), SPECS[name]["dimensions"])
    return out


def validate(vecs: list[list[float]], count: int, dim: int) -> None:
    """Vector count, dimension and finite values. A bad batch is never written to, or searched against, the index."""
    if len(vecs) != count:
        raise EmbeddingUnavailable(f"expected {count} vectors, got {len(vecs)}")
    for i, v in enumerate(vecs):
        if len(v) != dim:
            raise EmbeddingUnavailable(f"vector {i} has {len(v)} dimensions, expected {dim}")
        if not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v):
            raise EmbeddingUnavailable(f"vector {i} has a non-finite value")
        if not any(v):
            raise EmbeddingUnavailable(f"vector {i} is all zeros")


def _openai_embed(texts: list[str]) -> list[list[float]]:
    out = []
    for i in range(0, len(texts), 96):
        body = providers.call("openai_embed", f"{config.OPENAI_BASE_URL}/embeddings",
                              headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
                              json={"model": config.OPENAI_EMBED_MODEL, "input": texts[i:i + 96], "dimensions": DIM})
        out += [d["embedding"] for d in sorted(body["data"], key=lambda d: d["index"])]
    return out


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


STOP = set("a an the of to in on for by with is are be or and any as at from that this it its which shall may "
           "under such not no if than other into been has have was were will can what how my me i do does".split())


def keywords(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]


def _stem(w: str) -> str:
    for suf in ("ation", "ions", "ing", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _local_rerank(query: str, docs: list[str], lexical: list[str]) -> list[float]:
    """Deterministic lexical-coverage score in [0, 1]. Used only when no cross-encoder is configured."""
    q = {_stem(w) for w in keywords(query + " " + " ".join(lexical))}
    if not q:
        return [0.0] * len(docs)
    scores = []
    for d in docs:
        dset = {_stem(w) for w in keywords(d)}
        hit = len(q & dset)
        scores.append(round(hit / len(q), 4))
    return scores


def rerank(query: str, docs: list[str], lexical: list[str] | None = None) -> tuple[list[float], str]:
    """Cross-encoder scores in [0, 1]. Raises providers.ProviderError when the configured cross-encoder fails;
    the retriever then uses its own local reranker and records why."""
    name = reranker()
    if not docs:
        return [], name
    if name == "cohere":
        body = providers.call("cohere_rerank", "https://api.cohere.com/v2/rerank", timeout=15,
                              headers={"Authorization": f"Bearer {config.COHERE_API_KEY}"},
                              json={"model": "rerank-v3.5", "query": query, "documents": docs, "top_n": len(docs)})
        model = "cohere-rerank-v3.5"
    elif name == "jina":
        body = providers.call("jina_rerank", "https://api.jina.ai/v1/rerank", timeout=15,
                              headers={"Authorization": f"Bearer {config.JINA_API_KEY}"},
                              json={"model": "jina-reranker-v2-base-multilingual", "query": query, "documents": docs,
                                    "top_n": len(docs)})
        model = "jina-reranker-v2"
    else:
        return _local_rerank(query, docs, lexical or []), "local_lexical"
    scores = [0.0] * len(docs)
    for it in body["results"]:
        scores[it["index"]] = it["relevance_score"]
    return scores, model


def threshold(model: str | None = None) -> float:
    """The abstention threshold for the reranker that actually scored the candidates."""
    if model is None:
        model = "cross" if has_cross_encoder() else "local"
    if model.startswith(("cohere", "jina", "cross")):
        return config.RERANK_THRESHOLD
    # OpenAI has no reranker, so with OpenAI embeddings the calibrated local reranker (and its threshold) is used
    return config.LLM_LOCAL_RERANK_THRESHOLD if config.llm_provider() != "deterministic_fallback" \
        else config.LOCAL_RERANK_THRESHOLD
