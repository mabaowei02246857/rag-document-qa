# 基于 RAG 的智能文档问答系统（需求工程课程资料）

## 一、项目简介

本系统是一个检索增强生成（Retrieval-Augmented Generation, RAG）应用：以《软件需求分析》课程 9 个章节的 PPT 为语料，先将文档切分、向量化存入本地向量库；用户提问时检索最相关的片段，拼入提示词后调用大模型（DeepSeek）生成有据可依的答案，并附引用出处。

系统不训练模型，聚焦"文档处理 → 检索 → 增强生成"的完整 RAG 流程。

## 二、功能

- 解析课程 PPTX，按幻灯片抽取文本并记录章节、页码出处；
- 本地中文嵌入模型向量化，Chroma 本地持久化存储；
- 相似度召回 Top-K 相关片段；
- 大模型依据资料作答，资料不足时明确说明、不编造；
- 提供命令行问答与 Gradio 网页两种交互方式；
- 对比实验：同一批问题分别走"裸 API"与"RAG 增强"，结果导出 CSV。

## 三、运行环境

- 操作系统：Windows
- Python：3.12（项目内 `.venv` 虚拟环境）
- 大模型：DeepSeek API（`deepseek-chat`，兼容 OpenAI SDK）
- 嵌入模型：`BAAI/bge-small-zh-v1.5`（本地 CPU 运行，经国内镜像下载）
- 向量库：Chroma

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

### 1. 安装依赖（已在 `.venv` 中完成）

```powershell
# 在项目目录下
.venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

### 2. 建立向量库（解析 PPT → 嵌入 → 入库）

```powershell
.venv\Scripts\python.exe build_index.py
```

### 3. 命令行问答

```powershell
.venv\Scripts\python.exe main.py
```

### 4. Gradio 网页界面

```powershell
.venv\Scripts\python.exe app.py
```

启动后在浏览器打开终端提示的本地地址。

### 5. 运行对比实验（裸 API vs RAG）

```powershell
.venv\Scripts\python.exe compare.py
```

结果写入 `report/compare_result.csv`。

## 六、目录结构

```
RAG检索增强生成/
├── .env              # 非敏感配置（路径、模型名、Top-K、语料目录），不含密钥
├── .gitignore        # 排除 .venv / .env / data 等
├── config.py         # 集中配置，读取环境变量与 .env
├── loader.py         # PPTX 解析、文本成块、标题回填与出处记录
├── embed_store.py    # 嵌入模型加载、向量库入库与检索
├── retriever.py      # 检索封装与材料拼接
├── generator.py      # DeepSeek 调用（RAG / 裸 API 两条链路）
├── build_index.py    # 离线建库入口
├── main.py           # 命令行问答入口
├── app.py            # Gradio 网页界面
├── compare.py        # 对比实验与 CSV 导出
├── questions.py      # 对比实验问题集（15 题）
├── data/             # Chroma 本地向量库（运行生成）
├── docs/             # 预留文档目录
└── SECURITY.md       # 密钥安全说明
```

## 七、语料说明

- 语料为外部目录只读引用的 9 个课程 PPTX，路径配置在 `.env` 的 `DOC_DIRS`；
- 系统不修改原 PPT 文件；
- 图片、图表、SmartArt 内的文字未做 OCR 抽取（已知局限）。

## 八、已知局限

- PPT 为要点式短句，片段上下文有限，检索与答案质量为基础水平；
- 未做混合检索、重排模型等增强优化；
- 图片内文字未纳入检索范围。
