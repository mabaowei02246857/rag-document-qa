"""main.py —— 命令行问答入口（无界面调试用）。

运行方式（在项目目录的 .venv 中）：
    python main.py [项目名]
输入问题后回车查看答案；输入 exit 退出。省略项目名时使用项目列表中的第一个项目。
"""
from __future__ import annotations

import sys

import embed_store
import retriever
import generator
import projects


def _resolve_project() -> tuple[str | None, str | None]:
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
    return name, projects.collection_of(name)


def main() -> None:
    project, collection = _resolve_project()
    if not collection:
        return
    if embed_store.corpus_size(collection) == 0:
        print(f"[提示] 项目「{project}」向量库为空，请先在网页界面中向该项目导入文件。")

    print("=" * 60)
    print(f"项目：{project} | 课程资料 RAG 问答（输入 exit 退出）")
    print("=" * 60)

    while True:
        question = input("\n问题: ").strip()
        if question.lower() in {"exit", "quit", "q"}:
            print("再见。")
            break
        if not question:
            continue

        hits = retriever.retrieve(question, collection_name=collection)
        contexts = retriever.format_contexts(hits)
        answer = generator.answer_with_context(question, contexts)

        print(f"\n[答案] {answer}")
        if hits:
            print("[出处]")
            for h in hits:
                print(f"  - {h['metadata'].get('source', '')} 第{h['metadata'].get('page', '?')}页")
        else:
            print("[出处] 未检索到相关资料。")


if __name__ == "__main__":
    main()