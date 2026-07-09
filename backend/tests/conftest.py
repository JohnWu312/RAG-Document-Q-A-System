"""测试公共初始化, 确保 pytest 能正确导入 app 包."""

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    # 把 backend 目录加入导入路径, 这样测试里可以直接 import app.*.
    sys.path.insert(0, str(PROJECT_ROOT))
