"""build_index.py —— 离线建库入口：解析 PPT 语料并写入向量库。

运行方式（在项目目录的 .venv 中）：
    python build_index.py
"""
from __future__ import annotations

import loader
import embed_store


def main() -> None:
    chunks = loader.load_all_chunks()
    if not chunks:
        print("[错误] 未解析到任何片段，请检查 DOC_DIRS 配置与语料文件。")
        return
    count = embed_store.build_index(chunks)
    print(f"[完成] 向量库已建立，共 {count} 个片段。")


if __name__ == "__main__":
    main()
