"""projects.py —— 多项目管理：项目清单、collection 映射、文件级引用与入库。

设计要点：
- 项目元数据存 data/projects.json（显示名、collection ID、文件引用列表）；
- 中文项目名映射为安全 collection ID（如 proj_proj），界面仍显示中文名；
- 资源文件一律按“单个文件的绝对路径”登记在 files 中，只读引用外部原件，不复制归档；
- 删除项目只清向量库与记录，不动外部文件；删除文件只清该文件对应的向量片段。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

import config
import loader
import embed_store

DATA_DIR = config.BASE_DIR / "data"
REGISTRY = DATA_DIR / "projects.json"
DEFAULT_PROJECT = "默认项目"
DEFAULT_COLLECTION = "proj_default"


# ---------------- 清单读写 ----------------

def _load() -> Dict:
    if REGISTRY.exists():
        try:
            data = json.loads(REGISTRY.read_text(encoding="utf-8"))
            for p in data.get("projects", {}).values():
                p.pop("dirs", None)          # 清理旧版“目录引用”字段
                p.setdefault("files", [])
            return data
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


# ---------------- 文件级引用与入库 ----------------

def _normalize_path(raw: str) -> Optional[Path]:
    """把用户输入规范为绝对路径；空值或相对路径返回 None。"""
    s = (raw or "").strip().strip('"').strip("'")
    if not s:
        return None
    p = Path(s)
    return p if p.is_absolute() else None


def add_files(name: str, file_paths: List[str]) -> tuple[bool, str]:
    """把若干文件的绝对路径登记到项目并解析入库（只读引用原件，不复制）。"""
    data = _load()
    p = data["projects"].get(name)
    if not p:
        return False, "项目不存在"

    total = 0        # 新增片段数
    added = 0        # 新增文件数
    dup = 0          # 已登记而跳过的文件数
    bad: List[str] = []   # 无效 / 不支持 / 解析失败的文件

    for raw in file_paths:
        f = _normalize_path(raw)
        if f is None or not f.exists() or not f.is_file():
            bad.append(Path(str(raw)).name or str(raw))
            continue
        if f.suffix.lower() not in loader.SUPPORTED_EXTS:
            bad.append(f.name)
            continue
        key = str(f)
        if key in p["files"]:
            dup += 1
            continue
        try:
            chunks = loader.parse_file(f)
        except Exception as e:  # noqa: BLE001
            print(f"[跳过] {f.name}: {e}")
            bad.append(f.name)
            continue
        if not chunks:
            bad.append(f.name)
            continue
        total += embed_store.add_chunks(p["collection"], chunks)
        p["files"].append(key)
        added += 1

    _save(data)

    parts = [f"新增 {added} 个文件 / {total} 个片段"]
    if dup:
        parts.append(f"跳过已登记 {dup} 个")
    if bad:
        shown = "、".join(bad[:5]) + ("…" if len(bad) > 5 else "")
        parts.append(f"无效或未解析 {len(bad)} 个：{shown}")
    if added == 0 and dup == 0:
        return False, "未导入任何文件（" + "；".join(parts) + "）"
    return True, "已导入：" + "；".join(parts)


def add_paths(name: str, paths_text: str) -> tuple[bool, str]:
    """解析一段“文件绝对路径”文本（分号或换行分隔）并逐个登记入库。"""
    raw = (paths_text or "").replace("；", ";").replace("\r", ";").replace("\n", ";")
    paths = [x.strip() for x in raw.split(";") if x.strip()]
    if not paths:
        return False, "请输入至少一个文件的绝对路径"
    return add_files(name, paths)


def project_info(name: str) -> Dict:
    """项目详情：片段数、引用文件数。"""
    p = get_project(name)
    if not p:
        return {"count": 0, "files": 0}
    return {
        "count": embed_store.corpus_size(p["collection"]),
        "files": len(p["files"]),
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


# ---------------- 默认项目 ----------------

def ensure_default_project() -> None:
    """首次运行：没有任何项目时创建一个空的默认项目（不再自动导入语料）。"""
    data = _load()
    if data["projects"]:
        return
    create_project(DEFAULT_PROJECT)
    data = _load()
    p = data["projects"][DEFAULT_PROJECT]
    used = {x["collection"] for k, x in data["projects"].items() if k != DEFAULT_PROJECT}
    if DEFAULT_COLLECTION not in used:
        p["collection"] = DEFAULT_COLLECTION
    _save(data)