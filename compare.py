"""compare.py —— 对比实验：同一批问题分别走"裸 API"与"RAG 增强"两条链路。

输出：
- 控制台逐条打印对照结果；
- 写入 report/compare_result.csv，便于整理实验报告。

运行前需先执行 build_index.py 建立向量库。
"""
from __future__ import annotations

import csv
from pathlib import Path

import config
import embed_store
import retriever
import generator
from questions import QUESTIONS

REPORT_DIR = config.BASE_DIR / "report"
CSV_PATH = REPORT_DIR / "compare_result.csv"


def run_compare() -> None:
    if embed_store.corpus_size() == 0:
        print("[错误] 向量库为空，请先运行 python build_index.py")
        return

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []

    for idx, question in enumerate(QUESTIONS, start=1):
        print(f"\n===== 问题 {idx}/{len(QUESTIONS)}: {question} =====")

        # 裸 API 链路
        direct_answer = generator.answer_direct(question)

        # RAG 链路
        hits = retriever.retrieve(question)
        contexts = retriever.format_contexts(hits)
        rag_answer = generator.answer_with_context(question, contexts)
        sources = "; ".join(
            f"{h['metadata'].get('source', '')} 第{h['metadata'].get('page', '?')}页"
            for h in hits
        )

        print(f"[裸 API] {direct_answer}")
        print(f"[RAG]    {rag_answer}")
        print(f"[RAG 出处] {sources or '无'}")

        rows.append(
            {
                "序号": idx,
                "问题": question,
                "裸API回答": direct_answer,
                "RAG回答": rag_answer,
                "RAG出处": sources,
                "是否检索到资料": "是" if hits else "否",
            }
        )

    # 写入 CSV（UTF-8-SIG，便于 Excel 直接打开）
    with open(CSV_PATH, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n[完成] 对比结果已写入: {CSV_PATH}")


if __name__ == "__main__":
    run_compare()
