"""测试环境固定使用 Mock LLM。

项目运行时可以通过 .env 使用 DeepSeek；单元测试需要稳定、快速、离线可重复，
因此在导入应用模块前把 USE_MOCK_LLM 强制设为 true。
"""

from __future__ import annotations

import os


os.environ["USE_MOCK_LLM"] = "true"
os.environ["OPENAI_API_KEY"] = ""
