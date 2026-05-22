# NIO 预测性维护 Demo

对应官方 [agentic-factory-hack](https://github.com/microsoft/agentic-factory-hack) 前 3 个 Agent，
将 Azure Foundry + Cosmos DB 替换为**本地 JSON + Chroma 向量库 + 豆包 LLM**，可完全离线（RAG部分）本地运行。

## 架构对照

```
遥测数据 → [异常检测 Agent] → [故障诊断 Agent(RAG+LLM)] → [维修工单 Agent]
                ↓                        ↓                        ↓
          thresholds.json          data/kb/*.md              工单 JSON
          machines.json            Chroma 向量库
```

| 官方文件 | 本 Demo 对应 |
|---|---|
| anomaly_classification_agent.py | agents/anomaly_agent.py |
| fault_diagnosis_agent.py | agents/diagnosis_agent.py |
| Repair Planner Agent | agents/workorder_agent.py |
| Cosmos DB | data/*.json（本地） |
| Azure AI Search | rag/store.py（Chroma） |

## 快速启动

### 1. 安装依赖（Anaconda Prompt）

```bash
cd C:\Users\zhiwe\Documents\研究生\实习和就业\Project\nio_demo_claude
pip install -r requirements.txt
```

### 2. 配置 .env

打开 `.env` 文件，填入火山引擎豆包的 API Key 和接入点名称：
- 进入 https://console.volcengine.com/ark
- 左侧「模型推理」→「我的推理接入点」
- 复制 API Key 和接入点名称（形如 ep-20240xxx-xxxxx）

### 3. 按顺序测试

```bash
# Step 1：纯规则测试（不需要 API Key）
python agents/anomaly_agent.py

# Step 2：RAG 建库测试
python rag/store.py

# Step 3：完整流水线测试（需要 API Key）
python pipeline.py

# Step 4：启动 API 服务
uvicorn app:app --reload --port 8000
```

### 4. 访问演示

- Swagger 文档（面试演示）：http://localhost:8000/docs
- 一键演示接口：http://localhost:8000/demo
- 设备列表：http://localhost:8000/machines

## 目录结构

```
nio_demo_claude/
├── .env                          # API Key 配置
├── requirements.txt
├── pipeline.py                   # 串行编排入口
├── app.py                        # FastAPI 服务
├── agents/
│   ├── anomaly_agent.py          # 异常检测（规则引擎）
│   ├── diagnosis_agent.py        # 故障诊断（RAG + LLM）
│   └── workorder_agent.py        # 维修工单生成
├── rag/
│   └── store.py                  # Chroma 向量库
└── data/
    ├── machines.json             # 5台设备信息
    ├── thresholds.json           # 告警阈值规则
    ├── telemetry_samples.json    # 遥测样例数据
    └── kb/                       # 故障知识库（Markdown）
        ├── curing_temperature_excessive.md
        ├── rotor_speed_excessive.md
        └── mixing_temperature_excessive.md
```

## 面试话术

> "官方完整版依赖 Azure Foundry + Cosmos DB。我本地复现了架构对齐的轻量 Demo，
> 用本地 JSON 替代 Cosmos、用 Chroma 替代 Azure AI Search、用豆包 API 替代 Azure OpenAI，
> 验证了**告警→诊断→工单**的三段式 Agent 闭环，后续可对接 MES/CMMS 系统。"
