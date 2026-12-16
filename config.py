"""集中配置：从 .env 读取环境变量，统一路径与参数。"""
from pathlib import Path
import os

# ===== 必须在导入任何模块前设置环境变量 =====
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from dotenv import load_dotenv

# 项目根目录（本文件所在目录）
BASE_DIR = Path(__file__).resolve().parent

# 加载 .env（仅非敏感配置；密钥由系统环境变量提供，不写入 .env）
load_dotenv(BASE_DIR / ".env")

# ===== 大模型 =====
# 密钥只从系统环境变量 DEEPSEEK_API_KEY 读取，代码与 .env 中均不保存明文
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

# ===== 嵌入模型 =====
EMBED_MODEL = os.getenv("EMBED_MODEL", "BAAI/bge-small-zh-v1.5")

# ===== 向量库 =====
CHROMA_DIR = (BASE_DIR / os.getenv("CHROMA_DIR", "./data/chroma")).resolve()

# ===== 检索参数 =====
TOP_K = int(os.getenv("TOP_K", "3"))

# ===== 语料目录（只读引用）=====
_raw_dirs = os.getenv("DOC_DIRS", "")
DOC_DIRS = [Path(p.strip()) for p in _raw_dirs.split(";") if p.strip()]

# 确保向量库目录存在
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
