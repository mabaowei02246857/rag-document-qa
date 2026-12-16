# 基于 RAG 的智能文档问答系统（多项目 / 多知识库）

## 一、项目简介

本系统是一个检索增强生成（Retrieval-Augmented Generation, RAG）应用：先把文档解析、切分并向量化存入本地向量库；用户提问时检索最相关的片段，拼入提示词后调用大模型（DeepSeek）生成有据可依的答案，并附引用出处。

系统支持**多项目（多知识库）隔离**：可新建多个项目，每个项目引用不同的本地资料，问答只在当前项目内检索，互不串库。系统不训练模型，聚焦"文档处理 → 检索 → 增强生成"的完整 RAG 流程。

## 二、功能

- **多格式文档解析**：PPTX / PDF / DOCX / TXT / Markdown，按页或段落抽取文本并记录出处（文件名 + 页码/段落号）；
- **多项目隔离**：每个项目对应独立的 Chroma collection，项目间互不影响；
- **文件级只读引用**：每个资源文件按绝对路径登记（files），只读解析，不复制、不修改外部文件；
- 本地中文嵌入模型向量化，Chroma 本地持久化存储；
- 相似度召回 Top-K 相关片段（界面可调 1–10）；
- 大模型依据资料作答，资料不足时明确说明、不编造；
- **Gradio 网页界面**：项目列表切换 / 新建与删除、资源文件列表、文件地址查看与删除、设置区；
- 提供命令行问答与对比实验；
- 对比实验：同一批问题分别走"裸 API"与"RAG 增强"，结果导出 CSV。

## 三、运行环境

- 操作系统：Windows（Linux / macOS 同样可用，仅路径写法不同）
- Python：3.12（建议项目内 `.venv` 虚拟环境）
- 大模型：DeepSeek API（`deepseek-chat`，兼容 OpenAI SDK）
- 嵌入模型：`BAAI/bge-small-zh-v1.5`（本地 CPU 运行，经国内镜像下载）
- 向量库：Chroma
- 界面：Gradio 6.x

## 四、密钥配置（重要）

**API 密钥不写入任何项目文件**，通过系统环境变量提供：

1. 在 DeepSeek 控制台创建密钥；
2. 设置用户环境变量 `DEEPSEEK_API_KEY`（值为你的密钥）；
3. 新开终端后程序自动读取。

PowerShell 用户级设置：

```powershell
[System.Environment]::SetEnvironmentVariable("DEEPSEEK_API_KEY","你的密钥","User")
```

> 不要把密钥写进 `.env`、代码或聊天记录。`.env` 仅保存非敏感配置。

## 五、安装与运行

### 1. 创建虚拟环境并安装依赖

```powershell
# 在项目目录下
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 准备配置文件

```powershell
Copy-Item .env.example .env
```

然后按实际环境修改 `.env`（模型名、Top-K 等）。`.env` 已被 `.gitignore` 排除，不会上传。

### 3. Gradio 网页界面（推荐）

```powershell
.venv\Scripts\python.exe app.py
```

启动后在浏览器打开终端提示的本地地址（默认 `http://127.0.0.1:7860`）。

界面说明（左侧栏）：

- **📦 项目**：单选列表，点击即切换当前项目；「删除选中项目」；「新建项目」展开名称输入区；
- **📄 资源文件**：列出当前项目引用的文件，选中显示完整路径；可删除选中文件（同步清理其向量片段，原件不动）；
- **📂 导入资料**：填写一个或多个文件的绝对路径（分号或换行分隔）后点击「添加文件地址」；也可选择/拖拽文件上传（上传副本会保存到 Gradio 临时目录，长期使用建议填写真实文件地址）；
- **⚙️ 设置**：检索片段数 Top-K、库内片段数/引用文件数统计。

### 4. 命令行问答

```powershell
.venv\Scripts\python.exe main.py [项目名]
```

（省略项目名时使用项目列表中的第一个项目）

### 5. 运行对比实验（裸 API vs RAG）

```powershell
.venv\Scripts\python.exe compare.py [项目名]
```

实验前需先向该项目导入资料并完成入库；省略项目名时使用第一个项目。结果写入 `report/compare_result.csv`（15 题，含问题、裸 API 回答、RAG 回答、RAG 出处、是否检索到资料）。

## 六、目录结构

```
RAG检索增强生成/
├── .env.example      # 环境配置模板（复制为 .env 后修改）
├── .gitignore        # 排除 .venv / .env / data / 备份 等
├── config.py         # 集中配置，读取环境变量与 .env
├── loader.py         # 多格式解析（pptx/pdf/docx/txt/md）、切块与出处记录
├── embed_store.py    # 嵌入模型加载、多 collection 向量库入库与检索
├── retriever.py      # 检索封装与材料拼接
├── generator.py      # DeepSeek 调用（RAG / 裸 API 两条链路）
├── projects.py       # 项目管理：清单读写、collection 映射、文件级引用与删除
├── main.py           # 命令行问答入口
├── app.py            # Gradio 网页界面（仿豆包布局 + 多项目隔离）
├── compare.py        # 对比实验与 CSV 导出
├── questions.py      # 对比实验问题集（15 题）
├── 启动RAG问答.bat    # 一键启动脚本（Windows）
├── report/           # 对比实验结果 compare_result.csv
├── data/             # 运行生成：chroma 向量库、projects.json（不入库）
└── SECURITY.md       # 密钥安全说明
```

## 七、语料与解析说明

- 资源文件按项目以单个文件的绝对路径登记（`data/projects.json` 的 `files`），在网页界面输入文件地址或拖入上传，不再使用 `.env` 配置语料目录；
- 拖入上传的文件会被 Gradio 保存到临时目录，只适合临时试用；长期使用请通过「添加文件地址」填写真实原件路径；
- 系统不修改、不复制外部原件（上传副本除外）；删除项目或文件只清理向量库与记录；
- **支持格式与切块规则**：
  - PPTX：整页幻灯片为一个片段，回填章节与标题；
  - PDF：逐页提取文本，页内段落优先、过长（>400 字）再按字数切分，记录真实页码；
  - TXT / Markdown：段落优先、过长按字数切分，记录段落号；
  - DOCX：段落 + 表格文本，切块规则同上；
- 嵌入模型上下文有限，超长段落按约 400 字切分并保留 50 字重叠；
- 图片、图表、SmartArt 内的文字未做 OCR 抽取（已知局限）。

## 八、已知局限

- PPT 为要点式短句，片段上下文有限，检索与答案质量为基础水平；
- 未做混合检索、重排模型、查询改写等增强优化；
- 图片内文字未纳入检索范围；
- **扫描版 PDF 不支持 OCR**：整份 PDF 几乎无可提取文本时会给出提示，不生成虚假内容；
- 加密 / 损坏的 PDF 会在导入文件时被跳过并提示；
- 对话历史当前保存在内存中，刷新或重启后清空（会话持久化未实现）。

## 九、安全说明

- 仓库不含任何 API 密钥、个人语料路径与向量数据；
- `.env`、`data/`、`备份_*` 已被 `.gitignore` 排除；
- 密钥安全处置详见 `SECURITY.md`。