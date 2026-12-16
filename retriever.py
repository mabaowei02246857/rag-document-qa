"""retriever.py —— 检索模块薄封装：问题 -> 相关片段列表与拼接材料。"""
from __future__ import annotations

from typing import List, Dict

import config
import embed_store


def retrieve(question: str, top_k: int | None = None, collection_name: str = "rag_corpus") -> List[Dict]:
    """返回相关片段列表（含文本、出处、相似度得分），限定在指定项目集合内。"""
    return embed_store.search(question, top_k=top_k or config.TOP_K, collection_name=collection_name)


def format_contexts(hits: List[Dict]) -> str:
    """把命中片段拼接成供大模型参考的材料文本，逐条标注出处。"""
    if not hits:
        return "（未检索到相关资料）"

    blocks: List[str] = []
    for idx, hit in enumerate(hits, start=1):
        meta = hit["metadata"]
        source = f"{meta.get('source', '')} 第{meta.get('page', '?')}页"
        blocks.append(f"[资料{idx}]（出处：{source}）\n{hit['text']}")
    return "\n\n".join(blocks)
