"""embed_store.py —— 本地嵌入模型 + Chroma 向量库（多项目 / 多 collection 隔离）。

- 嵌入：SentenceTransformers 中文小模型，CPU 本地运行；
- 向量库：Chroma 持久化到项目 data/chroma 目录；
- 每个项目对应一个独立 collection（安全 ID），检索与入库互不影响；
- 相似度：余弦相似度（向量归一化后入库）。
"""
from __future__ import annotations

from typing import List, Dict
import os
import uuid

# 确保在加载嵌入模型前，国内镜像环境变量已生效
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
# 模型权重已缓存到本地；强制设为离线模式，避免每次加载都尝试联网校验
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import chromadb
from sentence_transformers import SentenceTransformer

import config

# 嵌入模型单例
_model: SentenceTransformer | None = None
# Chroma 客户端单例
_client = None
# 按 collection 名缓存集合对象，避免重复 get
_collections: Dict[str, object] = {}


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        print(f"[嵌入] 加载模型: {config.EMBED_MODEL}")
        # local_files_only=True 强制只用本地缓存，完全跳过联网检查
        _model = SentenceTransformer(config.EMBED_MODEL, local_files_only=True)
    return _model


def _get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    return _client


def _get_collection(collection_name: str):
    """按 collection 名获取（或创建）集合，带缓存。"""
    if collection_name not in _collections:
        _collections[collection_name] = _get_client().get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"},
        )
    return _collections[collection_name]


def _embed(texts: List[str]) -> List[List[float]]:
    """文本列表 -> 归一化向量列表。"""
    model = _get_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return vectors.tolist()


def _write_chunks(chunks: List[Dict], collection_name: str) -> int:
    """把片段追加写入指定 collection。返回写入条数。"""
    if not chunks:
        return 0
    collection = _get_collection(collection_name)
    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    embeddings = _embed(texts)
    # UUID 生成唯一 id，避免历史删除空洞导致 id 撞车
    ids = [f"{collection_name}-{uuid.uuid4().hex[:12]}" for _ in chunks]
    collection.add(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)
    return len(chunks)


def add_chunks(collection_name: str, chunks: List[Dict]) -> int:
    """向指定项目追加片段。"""
    n = _write_chunks(chunks, collection_name)
    print(f"[入库] {collection_name} 追加 {n} 个片段")
    return n


def rebuild_project(collection_name: str, chunks: List[Dict]) -> int:
    """重建指定项目的库（清空后写入全部片段）。"""
    collection = _get_collection(collection_name)
    existing_ids = collection.get(include=[]).get("ids", [])
    if existing_ids:
        collection.delete(ids=existing_ids)
    n = _write_chunks(chunks, collection_name)
    print(f"[入库] {collection_name} 重建写入 {n} 个片段")
    return n


def delete_collection(collection_name: str) -> None:
    """删除项目对应的 collection，并清缓存。"""
    try:
        _get_client().delete_collection(name=collection_name)
    except Exception:
        pass
    _collections.pop(collection_name, None)


def delete_by_source(collection_name: str, source_name: str) -> int:
    """按出处文件名删除该文件的所有片段，返回删除条数。"""
    collection = _get_collection(collection_name)
    data = collection.get(include=["metadatas"])
    ids = [i for i, m in zip(data["ids"], data["metadatas"]) if m.get("source") == source_name]
    if ids:
        collection.delete(ids=ids)
    return len(ids)


def search(query: str, top_k: int | None = None, collection_name: str = "rag_corpus") -> List[Dict]:
    """在指定项目集合内检索最相关的 Top-K 片段。"""
    collection = _get_collection(collection_name)
    if collection.count() == 0:
        return []
    k = top_k or config.TOP_K
    query_vectors = _embed([query])

    result = collection.query(
        query_embeddings=query_vectors,
        n_results=min(k, collection.count()),
    )

    hits: List[Dict] = []
    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]

    for doc, meta, dist in zip(documents, metadatas, distances):
        # 余弦距离越小越相似，转换为 0~1 的相似度得分
        score = 1.0 - float(dist)
        hits.append({"text": doc, "metadata": meta, "score": round(score, 4)})
    return hits


def corpus_size(collection_name: str = "rag_corpus") -> int:
    """指定项目库内片段数量。"""
    return _get_collection(collection_name).count()
