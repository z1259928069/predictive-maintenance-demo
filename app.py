"""
FastAPI 服务入口
POST /analyze   → 运行完整维护流水线
GET  /health    → 健康检查
GET  /machines  → 查看所有设备
GET  /demo      → 用预设告警样例跑一次演示
"""

import json
import os
import sys

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()

sys.path.insert(0, os.path.dirname(__file__))
from pipeline import run_maintenance_pipeline

app = FastAPI(
    title="NIO 预测性维护 5-Agent Demo API",
    description=(
        "五段式 Agent 流水线：\n\n"
        "**异常识别 → 故障诊断（RAG + LLM）→ 维修计划 → 维护排程 → 备件检查**\n\n"
        "借鉴 microsoft/agentic-factory-hack 的智能工厂多 Agent 工作流，"
        "数据源替换为本地 JSON + Chroma，LLM 使用 .env 中配置的豆包兼容 OpenAI 接口。"
    ),
    version="2.0.0"
)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(os.path.join(os.path.dirname(__file__), "index.html"))


class Reading(BaseModel):
    metric: str
    value: float


class AnalyzeRequest(BaseModel):
    machineId: str
    readings: list[Reading]

    model_config = {
        "json_schema_extra": {
            "example": {
                "machineId": "machine-001",
                "readings": [
                    {"metric": "curing_temperature", "value": 179.2},
                    {"metric": "cycle_time",         "value": 14.5}
                ]
            }
        }
    }


@app.get("/health", summary="健康检查")
def health():
    return {
        "status": "ok",
        "service": "NIO Predictive Maintenance 5-Agent Demo",
        "llmConfigured": bool(
            os.getenv("MODELSCOPE_API_KEY")
            or os.getenv("MODELSCOPE_ACCESS_KEY")
            or os.getenv("DOUBAO_API_KEY")
        ),
        "llmProvider": "modelscope" if (os.getenv("MODELSCOPE_API_KEY") or os.getenv("MODELSCOPE_ACCESS_KEY")) else "doubao",
    }


@app.get("/machines", summary="查看所有设备")
def get_machines():
    data_path = os.path.join(os.path.dirname(__file__), "data", "machines.json")
    with open(data_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/scenarios", summary="查看内置五 Agent 演示场景")
def get_scenarios():
    data_path = os.path.join(os.path.dirname(__file__), "data", "telemetry_samples.json")
    with open(data_path, "r", encoding="utf-8") as f:
        samples = json.load(f)

    labels = {
        "machine-001": "硫化压机温度偏高",
        "machine-002": "胎面挤出机正常样例",
        "machine-003": "密炼机转速与混炼温度偏高",
        "machine-004": "成型机鼓速严重偏高",
        "machine-005": "X 射线缺陷率偏高",
    }
    return [
        {
            "id": item["machineId"],
            "label": labels.get(item["machineId"], item["machineId"]),
            "machineId": item["machineId"],
            "timestamp": item.get("timestamp"),
            "readings": item["readings"],
        }
        for item in samples
    ]


@app.post("/analyze", summary="提交遥测数据，运行五 Agent 维护流水线")
def analyze(req: AnalyzeRequest):
    """
    **完整流水线说明：**

    1. **异常识别**：规则引擎对比 thresholds.json，输出 warning/critical 告警
    2. **故障诊断**：RAG 检索 data/kb/ 知识库 + 豆包 LLM 分析根因
    3. **维修计划**：结构化输出优先级、维修动作、停机时间、所需备件
    4. **维护排程**：给出推荐维修窗口和生产影响
    5. **备件检查**：检查库存并判断是否需要采购或调拨

    对应官方 Azure Foundry + Cosmos DB 架构，本 Demo 用本地文件替代云服务。
    """
    try:
        readings = [r.model_dump() for r in req.readings]
        result = run_maintenance_pipeline(req.machineId, readings)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/workflow/run-scenario/{scenario_id}", summary="按场景 ID 运行五 Agent 工作流")
def run_scenario(scenario_id: str):
    scenarios = get_scenarios()
    selected = next((item for item in scenarios if item["id"] == scenario_id), None)
    if not selected:
        raise HTTPException(status_code=404, detail=f"Unknown scenario_id: {scenario_id}")
    return run_maintenance_pipeline(selected["machineId"], selected["readings"])


@app.post("/workflow/run", summary="提交自定义遥测，运行五 Agent 工作流")
def run_workflow(req: AnalyzeRequest):
    return analyze(req)


@app.get("/demo", summary="一键运行预设五 Agent 告警演示（machine-001 硫化温度偏高）")
def demo():
    """用内置的 machine-001 告警样例运行一次完整流水线，无需传参。"""
    result = run_maintenance_pipeline(
        machine_id="machine-001",
        readings=[
            {"metric": "curing_temperature", "value": 179.2},
            {"metric": "cycle_time",         "value": 14.5},
        ]
    )
    return result
