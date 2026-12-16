"""generator.py —— 大模型答案生成（DeepSeek API，兼容 OpenAI SDK）。

提供两条链路：
- answer_with_context: RAG 链路，结合检索到的材料作答；
- answer_direct: 裸 API 链路，不带任何材料（用于对比实验）。
"""
from __future__ import annotations

from openai import OpenAI

import config

_client: OpenAI | None = None

RAG_SYSTEM_PROMPT = """你是一个课程资料答疑助手。请严格遵守以下规则：
1. 仅根据下面提供的【参考资料】回答问题；
2. 如果参考资料中没有足够依据，请明确说明“资料中未提及”，不要编造内容；
3. 回答尽量分点、简洁准确，并与资料出处保持一致；
4. 不要输出与问题无关的内容。"""

DIRECT_SYSTEM_PROMPT = "你是一个答疑助手，请根据你的知识简洁准确地回答问题。"


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url=config.DEEPSEEK_BASE_URL,
        )
    return _client


def _chat(system_prompt: str, user_prompt: str) -> str:
    client = _get_client()
    response = client.chat.completions.create(
        model=config.DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=800,
    )
    return response.choices[0].message.content.strip()


def answer_with_context(question: str, contexts: str) -> str:
    """RAG：结合检索材料生成答案。"""
    user_prompt = f"【参考资料】\n{contexts}\n\n【问题】\n{question}"
    return _chat(RAG_SYSTEM_PROMPT, user_prompt)


def answer_direct(question: str) -> str:
    """裸 API：不带材料直接回答（对比实验用）。"""
    return _chat(DIRECT_SYSTEM_PROMPT, question)
