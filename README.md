# AI 项目协作助手

AI 项目协作助手（AI Project Copilot）是一个基于 LangGraph 的 Web 版 Multi-Agent 项目管理助手。用户输入一段软件项目需求后，系统会模拟一个 5 Agent 项目团队，自动完成需求探索、任务拆解、技术方案、代码草案、审查反馈和验证报告生成。

## 核心能力

- 5 Agent 协作：Supervisor、Explorer、Developer、Reviewer、Executor。
- LangGraph 编排：使用状态图组织多 Agent 工作流，支持审查不通过后的自动修正循环。
- LangChain 模型调用：通过 OpenAI 兼容接口接入 DeepSeek、OpenAI 或其他兼容模型。
- 动态 Prompt：不同 Agent 使用不同提示词，分别处理需求分析、方案生成、质量审查和报告总结。
- PostgreSQL 持久化：保存会话、运行记录、Agent 输出产物和完整审计日志。
- Web 控制台：支持创建会话、删除会话、输入需求、查看 Agent 时间线、查看任务拆解、代码草案、审查意见和最终报告。
- 安全边界：默认只生成方案、代码草案和测试建议，不直接修改本地代码，也不执行危险命令。

## 功能预览

开发一个面向高校实验室的设备预约与使用管理系统，支持学生在线预约实验设备、教师审核预约申请、管理员维护设备信息、记录设备使用日志，并自动生成设备使用率统计报告。系统需要支持角色权限控制、预约冲突检测、消息通知、历史记录查询和异常使用反馈。

### 需求探索

![需求探索](docs/images/demo-explore.png)

### 代码草案

![代码草案](docs/images/demo-code.png)

### 审查意见

![审查意见](docs/images/demo-review.png)

### 验证报告

![验证报告](docs/images/demo-report.png)

## 技术栈

### 后端

- Python 3.11+
- FastAPI
- LangChain `>=1.3.0`
- LangGraph `>=1.2.6`
- Pydantic v2
- PostgreSQL
- psycopg 3
- Uvicorn

### 前端

- React 19
- Vite 6
- TypeScript
- lucide-react

### 模型接口

默认使用 OpenAI 兼容接口，`.env.example` 中已经按 DeepSeek 配置：

```env
OPENAI_BASE_URL=https://api.deepseek.com/v1
LLM_MODEL=deepseek-v4-pro
```

API Key 需要自行填写到本地 `.env` 文件中

## 项目结构

```text
.
├── project_agent/
│   ├── agents/                 # 5 个 Agent 的实现
│   ├── api/                    # FastAPI 接口
│   ├── storage/                # 审计日志存储
│   ├── config.py               # 环境变量配置
│   ├── graph.py                # LangGraph 工作流编排
│   ├── model_factory.py        # LLM / Mock LLM 创建
│   ├── state.py                # 工作流状态模型
│   └── store.py                # 会话与运行记录持久化
├── frontend/
│   ├── src/
│   │   ├── App.tsx             # Web 主界面
│   │   ├── api.ts              # 前端请求封装
│   │   ├── styles.css          # 页面样式
│   │   └── types.ts            # 前端类型定义
│   └── package.json
├── scripts/
│   └── init_audit_db.sql       # PostgreSQL 建表脚本
├── tests/                      # 后端单元测试
├── docs/
│   ├── images/                 # README 截图
│   └── PROJECT_DEEP_DIVE.md    # 项目详细讲解文档
├── .env.example
├── pyproject.toml
└── README.md
```

## 工作流程

```text
用户输入需求
   ↓
Supervisor Agent：理解需求、拆解任务、确定执行计划
   ↓
Explorer Agent：分析功能点、边界条件、风险和上下文
   ↓
Developer Agent：生成技术方案、接口设计、数据模型和代码草案
   ↓
Reviewer Agent：审查正确性、安全性、边界条件和可测试性
   ↓
如果审查不通过：返回 Developer Agent 修正
如果审查通过：进入 Executor Agent
   ↓
Executor Agent：生成验证计划和最终 Markdown 报告
   ↓
前端展示任务拆解、需求探索、代码草案、审查意见和验证报告
```

## API 列表

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/` | 根路径 |
| `GET` | `/api/health` | 健康检查 |
| `POST` | `/api/sessions` | 创建会话 |
| `GET` | `/api/sessions` | 查询会话列表 |
| `GET` | `/api/sessions/{session_id}` | 查询指定会话 |
| `DELETE` | `/api/sessions/{session_id}` | 删除会话及关联运行记录 |
| `POST` | `/api/sessions/{session_id}/runs` | 提交需求并启动 Agent 工作流 |
| `GET` | `/api/runs/{run_id}` | 查询运行状态和 Agent 输出 |
| `GET` | `/api/artifacts/{run_id}` | 查询最终产物 |
| `GET` | `/api/sessions/{session_id}/checkpoints` | 查询会话持久化状态 |
| `GET` | `/api/audit-logs` | 查询 Agent 审计日志 |
