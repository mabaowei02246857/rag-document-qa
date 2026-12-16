"""projects.py —— 多项目管理：项目清单、collection 映射、文件引用与入库。

设计要点：
- 项目元数据存 data/projects.json（显示名、collection ID、文件/目录引用列表）；
- 中文项目名映射为安全 collection ID（如 proj_001），界面仍显示中文名；
- 文件/目录只读引用外部原件，不复制归档；删除项目只清向量库与记录，不动外部文件；
- 首次运行把旧单库 rag_corpus 迁移为默认项目"需求工程课程"。
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Dict, List, Optional

import config
import loader
import embed_store

DATA_DIR = config.BASE_DIR / "data"
REGISTRY = DATA_DIR / "projects.json"
DEFAULT_PROJECT = "需求工程课程"
DEFAULT_COLLECTION = "proj_default"
LEGACY_COLLECTION = "rag_corpus"


# ---------------- 清单读写 ----------------

def _load() -> Dict:
    if REGISTRY.exists():
        try:
            return json.loads(REGISTRY.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"projects": {}}


def _save(data: Dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def list_projects() -> List[Dict]:
    """返回项目列表（按创建顺序）。"""
    data = _load()
    return list(data["projects"].values())


def project_names() -> List[str]:
    return [p["name"] for p in list_projects()]


def get_project(name: str) -> Optional[Dict]:
    return _load()["projects"].get(name)


def collection_of(name: str) -> str:
    p = get_project(name)
    return p["collection"] if p else DEFAULT_COLLECTION


# ---------------- 创建 / 删除 ----------------

def _safe_id(name: str) -> str:
    """把项目名映射为合法 collection ID。"""
    slug = re.sub(r"[^a-zA-Z0-9_-]", "_", name).strip("_") or "proj"
    return f"proj_{slug[:24]}"


def _unique_collection(base: str, existing: Dict) -> str:
    cid = base
    i = 1
    used = {p["collection"] for p in existing.values()}
    while cid in used:
        i += 1
        cid = f"{base}_{i}"
    return cid


def create_project(name: str) -> tuple[bool, str]:
    """新建项目。返回 (是否成功, 提示信息)。"""
    name = (name or "").strip()
    if not name:
        return False, "项目名不能为空"
    data = _load()
    if name in data["projects"]:
        return False, f"项目「{name}」已存在"
    cid = _unique_collection(_safe_id(name), data["projects"])
    data["projects"][name] = {
        "name": name,
        "collection": cid,
        "files": [],   # 引用的单个文件绝对路径
        "dirs": [],    # 引用的目录绝对路径
    }
    _save(data)
    return True, f"已创建项目「{name}」"


def delete_project(name: str) -> tuple[bool, str]:
    """删除项目：清向量集合 + 清单记录，不删外部原件；至少保留一个项目。"""
    data = _load()
    if name not in data["projects"]:
        return False, "项目不存在"
    if len(data["projects"]) <= 1:
        return False, "至少需保留一个项目，不能删除最后一个"
    cid = data["projects"][name]["collection"]
    embed_store.delete_collection(cid)
    del data["projects"][name]
    _save(data)
    return True, f"已删除项目「{name}」（外部文件未改动）"


# ---------------- 文件引用与入库 ----------------

def add_dir(name: str, dir_path: str) -> tuple[bool, str]:
    """把一个本地目录登记到项目，并解析入库。"""
    data = _load()
    p = data["projects"].get(name)
    if not p:
        return False, "项目不存在"
    d = Path(dir_path.strip().strip('"'))
    # 拒绝空路径 / 相对路径 / 项目自身目录，防止误解析代码仓库污染知识库
    if not dir_path.strip():
        return False, "目录路径不能为空"
    if not d.is_absolute():
        return False, "请使用绝对路径（如 D:\\资料\\课件），不接受相对路径"
    if d.resolve() == config.BASE_DIR.resolve():
        return False, "不能导入项目自身目录，请指定外部资料目录"
    if not d.exists() or not d.is_dir():
        return False, f"目录不存在：{d}"
    chunks = loader.parse_dir(d)
    if not chunks:
        return False, "该目录下没有可解析的文件（支持 pptx/txt/md/docx）"
    n = embed_store.add_chunks(p["collection"], chunks)
    if str(d) not in p["dirs"]:
        p["dirs"].append(str(d))
    _save(data)
    return True, f"目录已导入：{n} 个片段"


def add_files(name: str, file_paths: List[str]) -> tuple[bool, str]:
    """把若干文件登记到项目并解析入库。只读引用原件，不复制、不改动外部文件。"""
    data = _load()
    p = data["projects"].get(name)
    if not p:
        return False, "项目不存在"
    total = 0
    for fp in file_paths:
        f = Path(fp)
        if not f.exists():
            continue
        # 只读引用原件路径，直接解析，不复制归档
        chunks = loader.parse_file(f)
        total += embed_store.add_chunks(p["collection"], chunks)
        if str(f) not in p["files"]:
            p["files"].append(str(f))
    _save(data)
    if total == 0:
        return False, "没有可解析的内容"
    return True, f"已导入 {total} 个片段"


def project_info(name: str) -> Dict:
    """项目详情：片段数、文件数、目录数。"""
    p = get_project(name)
    if not p:
        return {"count": 0, "files": 0, "dirs": 0}
    return {
        "count": embed_store.corpus_size(p["collection"]),
        "files": len(p["files"]),
        "dirs": len(p["dirs"]),
    }


def list_files(name: str) -> List[str]:
    """返回项目引用的文件路径列表。"""
    p = get_project(name)
    return p["files"] if p else []


def remove_file(name: str, file_path: str) -> tuple[bool, str]:
    """从项目移除一个文件记录，并删除其对应向量片段（不删外部原件）。"""
    data = _load()
    p = data["projects"].get(name)
    if not p:
        return False, "项目不存在"
    if file_path not in p["files"]:
        return False, "该文件不在项目中"
    # 用文件名匹配向量片段的 source 元数据并删除
    fname = Path(file_path).name
    removed = embed_store.delete_by_source(p["collection"], fname)
    p["files"].remove(file_path)
    _save(data)
    return True, f"已移除「{fname}」（删除 {removed} 个片段，原件未改动）"


# ---------------- 默认项目迁移 ----------------

def ensure_default_project() -> None:
    """首次运行：把旧单库或配置的语料目录迁移为默认项目。"""
    data = _load()
    if data["projects"]:
        return
    create_project(DEFAULT_PROJECT)
    data = _load()
    p = data["projects"][DEFAULT_PROJECT]
    # 旧库 rag_corpus 若有数据，直接沿用为默认项目集合，避免重复嵌入
    try:
        legacy_count = embed_store.corpus_size(LEGACY_COLLECTION)
    except Exception:
        legacy_count = 0
    if legacy_count > 0:
        p["collection"] = LEGACY_COLLECTION
    else:
        # 从配置目录解析入库
        for d in config.DOC_DIRS:
            if d.exists():
                chunks = loader.parse_dir(d)
                embed_store.add_chunks(p["collection"], chunks)
                p["dirs"].append(str(d))
    _save(data)
