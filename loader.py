"""loader.py —— 解析课程 PPTX，按幻灯片抽取文本并组织成检索片段。

设计要点（对应定稿方案）：
- 只读引用外部语料目录，不修改原文件；
- 以"整张幻灯片"为一个片段（chunk）；
- 标题层级回填：片段前置章节名 + 页标题，弥补 PPT 要点式短句语义单薄的问题；
- 每个片段记录出处（文件名、章节、页码），便于答案回引。
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Dict

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from docx import Document
import pymupdf  # PyMuPDF，用于 PDF 文本提取

import config

# 支持的文件后缀
SUPPORTED_EXTS = {".pptx", ".txt", ".md", ".docx", ".pdf"}
# 单块最大字符数，超过则二次切分；相邻块保留少量重叠避免切断语义
MAX_CHARS = 400
OVERLAP = 50


def _clean_text(text: str) -> str:
    """清洗文本：去除多余空白与空行，合并为单行要点。"""
    if not text:
        return ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return " ".join(lines).strip()


def _chapter_name(file_path: Path) -> str:
    """从文件名提取章节名，如 '第1章 需求工程概述(1).pptx' -> '第1章 需求工程概述'。"""
    stem = file_path.stem
    # 去掉常见的尾部副本标记，如 "(1)"、"- 副本"
    for suffix in ["(1)", "(2)", "- 副本", " 副本"]:
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)].strip()
    return stem


def _extract_shape_text(shape) -> List[str]:
    """从单个形状抽取文本，返回要点列表；支持文本框与表格。"""
    points: List[str] = []

    if shape.has_table:
        # 表格：逐行拼接单元格
        table = shape.table
        for row in table.rows:
            cells = [_clean_text(cell.text) for cell in row.cells]
            cells = [c for c in cells if c]
            if cells:
                points.append(" | ".join(cells))
        return points

    if shape.has_text_frame:
        text = _clean_text(shape.text_frame.text)
        if text:
            points.append(text)

    # 递归处理组合形状
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for sub in shape.shapes:
            points.extend(_extract_shape_text(sub))

    return points


def _is_title_shape(shape) -> bool:
    """判断形状是否为标题占位符。"""
    try:
        if shape.is_placeholder:
            return shape.placeholder_format.type in (
                13,  # PP_PLACEHOLDER.TITLE
                15,  # PP_PLACEHOLDER.CENTER_TITLE
            )
    except Exception:
        pass
    return False


def parse_pptx(file_path: Path) -> List[Dict]:
    """解析单个 PPTX，返回该文件的片段列表。

    每个片段结构：
    {
        "text": 片段正文（含章节/标题回填）,
        "metadata": {"source": 文件名, "chapter": 章节, "page": 页码}
    }
    """
    chunks: List[Dict] = []
    chapter = _chapter_name(file_path)
    presentation = Presentation(str(file_path))

    for page_idx, slide in enumerate(presentation.slides, start=1):
        title = ""
        body_points: List[str] = []

        for shape in slide.shapes:
            points = _extract_shape_text(shape)
            if not points:
                continue
            if _is_title_shape(shape) and not title:
                title = points[0]
            else:
                body_points.extend(points)

        # 标题缺失时，用第一条要点充当标题
        if not title and body_points:
            title = body_points.pop(0)

        if not title and not body_points:
            continue  # 跳过空白页

        # 回填章节与标题，正文要点补全为带上下文的短句
        header = f"【{chapter}】第{page_idx}页"
        if title:
            header += f"：{title}"
        body = "\n".join(f"- {p}" for p in body_points) if body_points else ""
        text = header + ("\n" + body if body else "")

        chunks.append(
            {
                "text": text,
                "metadata": {
                    "source": file_path.name,
                    "chapter": chapter,
                    "page": page_idx,
                },
            }
        )

    return chunks


def load_all_chunks() -> List[Dict]:
    """遍历配置的所有语料目录，加载全部片段（兼容旧流程，仅 PPTX）。"""
    all_chunks: List[Dict] = []
    for doc_dir in config.DOC_DIRS:
        if not doc_dir.exists():
            print(f"[警告] 语料目录不存在，已跳过: {doc_dir}")
            continue
        for pptx_file in sorted(doc_dir.glob("*.pptx")):
            chunks = parse_pptx(pptx_file)
            print(f"[解析] {pptx_file.name} -> {len(chunks)} 个片段")
            all_chunks.extend(chunks)
    print(f"[汇总] 共加载 {len(all_chunks)} 个片段")
    return all_chunks


# ---------------- 多格式解析（段落优先，过长再按字数切） ----------------

def _split_long(text: str) -> List[str]:
    """段落过长时按字数二次切分，带少量重叠。"""
    if len(text) <= MAX_CHARS:
        return [text]
    parts: List[str] = []
    step = MAX_CHARS - OVERLAP
    for start in range(0, len(text), step):
        parts.append(text[start:start + MAX_CHARS])
    return parts


def _text_to_chunks(text: str, source: str, chapter: str) -> List[Dict]:
    """把纯文本按段落切块，段落过长再按字数切分，记录段落号作为出处。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: List[Dict] = []
    seq = 0
    for para in paragraphs:
        for piece in _split_long(para):
            seq += 1
            chunks.append({
                "text": f"【{chapter}】{source} 第{seq}段\n{piece}",
                "metadata": {"source": source, "chapter": chapter, "page": seq},
            })
    return chunks


def _read_text_file(file_path: Path) -> str:
    """读取 TXT/Markdown：UTF-8 优先，GBK 兜底。"""
    raw = file_path.read_bytes()
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="ignore")


def parse_text_file(file_path: Path) -> List[Dict]:
    return _text_to_chunks(_read_text_file(file_path), file_path.name, file_path.stem)


def parse_docx(file_path: Path) -> List[Dict]:
    """解析 DOCX：段落 + 表格单元格文本。"""
    doc = Document(str(file_path))
    parts: List[str] = []
    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            parts.append(t)
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return _text_to_chunks("\n\n".join(parts), file_path.name, file_path.stem)


def parse_pdf(file_path: Path) -> List[Dict]:
    """解析 PDF：逐页提取文本，页内段落优先、过长再按字数切分，保留真实页码。"""
    chunks: List[Dict] = []
    chapter = file_path.stem
    doc = pymupdf.open(str(file_path))
    total_text = 0
    try:
        for page_idx, page in enumerate(doc, start=1):
            text = page.get_text("text").replace("\r\n", "\n").replace("\r", "\n")
            if not text.strip():
                continue  # 跳过无文本页（图片页/空白页）
            total_text += len(text.strip())
            # 按空行拆段，页内再切分；保留 PDF 真实页码作为出处
            paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
            seq = 0
            for para in paragraphs:
                # 段内多行合并为单行，保留可读性
                para = " ".join(line.strip() for line in para.splitlines() if line.strip())
                for piece in _split_long(para):
                    seq += 1
                    chunks.append({
                        "text": f"【{chapter}】{file_path.name} 第{page_idx}页 第{seq}段\n{piece}",
                        "metadata": {"source": file_path.name, "chapter": chapter, "page": page_idx},
                    })
    finally:
        doc.close()
    if total_text < 10:
        print(f"[提示] {file_path.name} 几乎无可提取文本，疑似扫描件（当前不支持 OCR）")
    return chunks


def parse_file(file_path: Path) -> List[Dict]:
    """统一入口：按后缀解析单个文件。"""
    ext = file_path.suffix.lower()
    if ext == ".pptx":
        return parse_pptx(file_path)
    if ext in (".txt", ".md"):
        return parse_text_file(file_path)
    if ext == ".docx":
        return parse_docx(file_path)
    if ext == ".pdf":
        return parse_pdf(file_path)
    raise ValueError(f"不支持的文件格式: {file_path.name}")


def parse_dir(doc_dir: Path) -> List[Dict]:
    """遍历目录，解析所有受支持格式的文件。"""
    chunks: List[Dict] = []
    if not doc_dir.exists():
        return chunks
    for f in sorted(doc_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in SUPPORTED_EXTS:
            try:
                c = parse_file(f)
                print(f"[解析] {f.name} -> {len(c)} 个片段")
                chunks.extend(c)
            except Exception as e:
                print(f"[跳过] {f.name}: {e}")
    return chunks


if __name__ == "__main__":
    # 单独运行：抽查解析出的片段文本
    chunks = load_all_chunks()
    for c in chunks[:3]:
        print("-" * 60)
        print(c["text"])
        print("出处:", c["metadata"])
