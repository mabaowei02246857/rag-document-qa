"""app.py —— Gradio 本地问答界面（仿豆包布局 + 多项目隔离）。

布局：
- 左侧栏：项目 Radio 列表（选中即切换）+ 删除选中项目 + 展开式新建项目；
           资源文件 Radio 列表（选中查看地址）+ 删除选中文件；导入目录/上传；
- 中间主区：标题 + 对话滚动区 + 底部输入框与发送按钮；
- 问答只在当前所选项目的 collection 内检索，项目间互不串库；
- 每条 AI 回答下方可展开查看引用出处。

运行方式（在项目目录的 .venv 中）：
    python app.py
"""
from __future__ import annotations

import gradio as gr

import config
import embed_store
import retriever
import generator
import projects

# 初始化默认项目（迁移旧库 / 配置语料）
projects.ensure_default_project()


# ---------------- 后端逻辑 ----------------

def ask(question: str, messages: list, top_k: int, project: str):
    """处理一次问答，返回 (清空后的输入框, 更新后的 messages)。"""
    question = (question or "").strip()
    if not question:
        return "", messages

    collection = projects.collection_of(project)
    if embed_store.corpus_size(collection) == 0:
        answer = f"⚠️ 项目「{project}」库为空，请先导入目录或上传文件。"
        messages = messages + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]
        return "", messages

    try:
        hits = retriever.retrieve(question, top_k=top_k, collection_name=collection)
        contexts = retriever.format_contexts(hits)
        answer = generator.answer_with_context(question, contexts)

        if hits:
            source_lines = [
                f"- {h['metadata'].get('source', '')} 第{h['metadata'].get('page', '?')}页"
                f"（相似度 {h['score']}）"
                for h in hits
            ]
            sources_md = "\n".join(source_lines)
            answer += (
                "\n\n<details><summary>📚 查看出处</summary>\n\n"
                + sources_md
                + "\n</details>"
            )
        else:
            answer += "\n\n*未检索到相关资料。*"
    except Exception as e:  # noqa: BLE001
        answer = f"❌ 调用失败：{e}"

    messages = messages + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ]
    return "", messages


def file_label(path: str) -> str:
    """文件路径 -> 列表里显示的文件名。"""
    return path.replace("\\", "/").rstrip("/").split("/")[-1]


def file_choices(project: str):
    """资源文件列表的 Radio choices：(显示名, 完整路径)。"""
    return [(file_label(f), f) for f in projects.list_files(project)]


def refresh_all(project: str):
    """统一刷新：项目 Radio、文件 Radio、文档信息。"""
    names = projects.project_names()
    sel = project if project in names else (names[0] if names else None)
    info = projects.project_info(sel) if sel else {"count": 0, "files": 0, "dirs": 0}
    return (
        gr.Radio(choices=names, value=sel),           # 项目列表
        gr.Radio(choices=file_choices(sel), value=None),  # 文件列表
        info["count"], info["files"], info["dirs"],
    )


def switch_project(project: str):
    """切换项目：刷新文件列表/文档信息，清空对话。"""
    info = projects.project_info(project) if project else {"count": 0, "files": 0, "dirs": 0}
    return (
        gr.Radio(choices=file_choices(project), value=None),
        info["count"], info["files"], info["dirs"],
        [], "",   # 清空对话与输入
        "",       # 清空文件地址显示
    )


def show_file_addr(project: str, selected: str):
    """选中文件 -> 显示完整地址。"""
    return selected or ""


def do_create_project(name: str):
    """新建项目（展开式输入区确定）。"""
    ok, msg = projects.create_project(name)
    radio, files, c, f, d = refresh_all(name if ok else None)
    return msg, radio, files, c, f, d, "", gr.Column(visible=False)


def do_delete_project(project: str):
    ok, msg = projects.delete_project(project)
    names = projects.project_names()
    sel = names[0] if names else None
    radio, files, c, f, d = refresh_all(sel)
    return msg, radio, files, c, f, d, [], ""


def do_import_dir(project: str, dir_path: str):
    if not project:
        return "请先选择项目", gr.Radio(), gr.Radio(), 0, 0, 0
    ok, msg = projects.add_dir(project, dir_path)
    radio, files, c, f, d = refresh_all(project)
    return msg, radio, files, c, f, d


def do_upload(project: str, files):
    if not project:
        return "请先选择项目", gr.Radio(), gr.Radio(), 0, 0, 0, None
    if not files:
        return "未选择文件", *refresh_all(project), None
    paths = [f.name for f in files] if isinstance(files, list) else [files.name]
    ok, msg = projects.add_files(project, paths)
    radio, files, c, f, d = refresh_all(project)
    # 末尾 None 清空 upload 拖拽区，避免已添加文件信息残留
    return msg, radio, files, c, f, d, None


def do_delete_file(project: str, selected: str):
    if not selected:
        return "请先在列表中选中一个文件", gr.Radio(), 0, 0, 0, ""
    ok, msg = projects.remove_file(project, selected)
    radio, files, c, f, d = refresh_all(project)
    # 输出顺序：status, file_radio, doc_count, file_count, dir_count, file_addr
    return msg, files, c, f, d, ""


# ---------------- 自定义样式 ----------------

CUSTOM_CSS = """
.gradio-container { max-width: 100% !important; padding: 0 12px !important; }
#main-row { flex-wrap: nowrap !important; align-items: stretch; }

/* 左侧栏 */
#sidebar-panel { min-width: 270px; max-width: 310px; }
#sidebar-panel .panel-body { gap: 6px; }
.section-title { font-weight: 600; margin: 8px 0 2px; font-size: 14px; }

/* 顶栏 */
#topbar { align-items: center; gap: 10px; margin-bottom: 4px; }
#topbar h2 { margin: 0; font-size: 20px; }
#menu-btn { min-width: 38px; flex: 0 0 38px; }

/* 对话区随窗口高度拉伸 */
#chatbox { height: calc(100vh - 220px) !important; min-height: 380px; }

/* 输入区 */
#input-row { align-items: flex-end; gap: 8px; }

/* 出处折叠区 */
details summary { cursor: pointer; color: #1976d2; }
details[open] summary { margin-bottom: 6px; }

/* 隐藏 Gradio 默认页脚 */
footer { display: none !important; }
"""


# ---------------- 界面构建 ----------------

def build_ui() -> gr.Blocks:
    names = projects.project_names()
    default = names[0] if names else None

    with gr.Blocks(title="课程资料 RAG 问答") as demo:
        with gr.Row(equal_height=False, elem_id="main-row"):
            # ===== 左侧功能栏 =====
            with gr.Column(scale=0, min_width=270, visible=True, elem_id="sidebar-panel") as sidebar:

                # ---- 项目列表 ----
                gr.Markdown("📦 **项目**", elem_classes="section-title")
                project_radio = gr.Radio(choices=names, value=default, show_label=False)
                del_btn = gr.Button("🗑️ 删除选中项目", size="sm", variant="stop")

                # 新建项目：点击展开输入区（模拟弹框）
                new_toggle = gr.Button("➕ 新建项目", size="sm")
                with gr.Column(visible=False) as new_box:
                    new_name = gr.Textbox(label="项目名称", placeholder="输入新项目名称", lines=1)
                    with gr.Row():
                        create_ok = gr.Button("确定", size="sm", variant="primary")
                        create_cancel = gr.Button("取消", size="sm")

                # ---- 资源文件列表 ----
                gr.Markdown("📄 **资源文件**", elem_classes="section-title")
                file_radio = gr.Radio(choices=file_choices(default), show_label=False)
                file_addr = gr.Textbox(label="文件地址", interactive=False, lines=2)
                del_file_btn = gr.Button("🗑️ 删除选中文件", size="sm", variant="stop")

                # ---- 导入资料 ----
                gr.Markdown("📂 **导入资料**（仅引用原件）", elem_classes="section-title")
                dir_path = gr.Textbox(show_label=False, placeholder="本地文件夹绝对路径，如 D:\\资料\\课件", lines=1)
                import_btn = gr.Button("导入目录", size="sm")
                upload = gr.File(show_label=False, file_count="multiple",
                                 file_types=[".pptx", ".txt", ".md", ".docx", ".pdf"],
                                 label="选择文件后自动上传")

                # ---- 设置 ----
                gr.Markdown("⚙️ **设置**", elem_classes="section-title")
                top_k = gr.Slider(1, 10, value=config.TOP_K, step=1, label="检索片段数 Top-K")
                doc_count = gr.Number(label="片段数", interactive=False)
                file_count = gr.Number(label="引用文件数", interactive=False)
                dir_count = gr.Number(label="引用目录数", interactive=False)

                status = gr.Markdown("")

            # ===== 中间主对话区 =====
            with gr.Column(scale=1):
                with gr.Row(equal_height=False, elem_id="topbar"):
                    menu_btn = gr.Button("≡", elem_id="menu-btn")
                    gr.Markdown("## 课程资料 RAG 问答")

                chatbot = gr.Chatbot(show_label=False, elem_id="chatbox")

                with gr.Row(equal_height=False, elem_id="input-row"):
                    question = gr.Textbox(
                        placeholder="请输入问题，回车发送…",
                        show_label=False, scale=8, lines=1,
                    )
                    send_btn = gr.Button("发送", variant="primary", scale=1, min_width=90)

        history_state = gr.State([])
        sidebar_state = gr.State(True)

        # ---------------- 事件绑定 ----------------
        def toggle_sidebar(visible: bool):
            new_vis = not visible
            return new_vis, gr.Column(visible=new_vis)

        menu_btn.click(toggle_sidebar, inputs=sidebar_state, outputs=[sidebar_state, sidebar])

        # 问答
        send_btn.click(
            ask, inputs=[question, history_state, top_k, project_radio],
            outputs=[question, history_state],
        ).then(lambda h: h, inputs=history_state, outputs=chatbot)

        question.submit(
            ask, inputs=[question, history_state, top_k, project_radio],
            outputs=[question, history_state],
        ).then(lambda h: h, inputs=history_state, outputs=chatbot)

        # 切换项目
        project_radio.change(
            switch_project, inputs=project_radio,
            outputs=[file_radio, doc_count, file_count, dir_count, history_state, question, file_addr],
        ).then(lambda h: h, inputs=history_state, outputs=chatbot)

        # 新建项目：展开/收起输入区
        new_toggle.click(lambda: gr.Column(visible=True), outputs=new_box)
        create_cancel.click(lambda: (gr.Column(visible=False), ""), outputs=[new_box, new_name])
        create_ok.click(
            do_create_project, inputs=new_name,
            outputs=[status, project_radio, file_radio, doc_count, file_count, dir_count, new_name, new_box],
        )

        # 删除项目
        del_btn.click(
            do_delete_project, inputs=project_radio,
            outputs=[status, project_radio, file_radio, doc_count, file_count, dir_count, history_state, question],
        ).then(lambda h: h, inputs=history_state, outputs=chatbot)

        # 选中文件 -> 显示地址
        file_radio.change(show_file_addr, inputs=[project_radio, file_radio], outputs=file_addr)

        # 删除文件
        del_file_btn.click(
            do_delete_file, inputs=[project_radio, file_radio],
            outputs=[status, file_radio, doc_count, file_count, dir_count, file_addr],
        )

        # 导入目录 / 上传文件
        import_btn.click(
            do_import_dir, inputs=[project_radio, dir_path],
            outputs=[status, project_radio, file_radio, doc_count, file_count, dir_count],
        )
        # 选中文件后自动上传（关闭系统对话框即触发，无需再点按钮）
        upload.upload(
            do_upload, inputs=[project_radio, upload],
            outputs=[status, project_radio, file_radio, doc_count, file_count, dir_count, upload],
        )

        # 初始化
        demo.load(refresh_all, inputs=project_radio,
                  outputs=[project_radio, file_radio, doc_count, file_count, dir_count])

    return demo


if __name__ == "__main__":
    demo = build_ui()
    demo.launch(inbrowser=True, show_error=True, css=CUSTOM_CSS)
