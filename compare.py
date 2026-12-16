"""compare.py —— 对比实验：同一批问题分别走"裸 API"与"RAG 增强"两条链路。

输出：
- 控制台逐条打印对照结果；
- 写入 report/compare_result.csv，便于整理实验报告。

运行前需先在网页界面中向目标项目添加文件并完成入库。
用法：python compare.py [项目名]（省略项目名时使用项目列表中的第一个项目）
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import config
import embed_store
import retriever
import generator
import projects
from questions import QUESTIONS

REPORT_DIR = config.BASE_DIR / "report"
CSV_PATH = REPORT_DIR / "compare_result.csv"


def _resolve_project() -> tuple[str | None, str | None]:
    """解析要实验的项目名与 collection；省略参数时取第一个项目。"""
    names = projects.project_names()
    if not names:
        print("[错误] 当前没有任何项目，请先启动 app.py 新建项目并导入文件。")
        return None, None
    if len(sys.argv) > 1:
        name = sys.argv[1]
        if name not in names:
            print(f"[错误] 项目不存在：{name}；可选项目：{'、'.join(names)}")
            return None, None
    else:
        name = names[0]
        print(f"[提示] 未指定项目名，使用第一个项目「{name}」")
    return name, projects.collection_of(name)


def run_compare() -> None:
    project, collection = _resolve_project()
    if not collection:
        return
    if embed_store.corpus_size(collection) == 0:
        print(f"[错误] 项目「{project}」向量库为空，请先在网页界面中向该项目导入文件。")
        return

    print(f"[项目] {project}（collection: {collection}）")
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []

    for idx, question in enumerate(QUESTIONS, start=1):
        print(f"\n===== 问题 {idx}/{len(QUESTIONS)}: {question} =====")

        # 裸 API 链路
        direct_answer = generator.answer_direct(question)

        # RAG 链路
        hits = retriever.retrieve(question, collection_name=collection)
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