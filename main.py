"""main.py —— 命令行问答入口（无界面调试用）。

运行方式（在项目目录的 .venv 中）：
    python main.py
输入问题后回车查看答案；输入 exit 退出。
"""
from __future__ import annotations

import embed_store
import retriever
import generator


def main() -> None:
    if embed_store.corpus_size() == 0:
        print("[提示] 向量库为空，建议先运行 python build_index.py 建立索引。")

    print("=" * 60)
    print("课程资料 RAG 问答（输入 exit 退出）")
    print("=" * 60)

    while True:
        question = input("\n问题: ").strip()
        if question.lower() in {"exit", "quit", "q"}:
            print("再见。")
            break
        if not question:
            continue

        hits = retriever.retrieve(question)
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
