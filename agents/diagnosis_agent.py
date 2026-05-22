"""
故障诊断 Agent（RAG + LLM）
对应官方：challenge-1/agents/fault_diagnosis_agent.py

逻辑：接收告警 → RAG 检索知识库 → 调用 ModelScope/豆包 LLM → 输出诊断结果
"""

import json
import os
import sys
import time

from anthropic import Anthropic
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# 确保能 import rag 包
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from rag.store import search as rag_search

MODELSCOPE_API_KEY = os.getenv("MODELSCOPE_API_KEY") or os.getenv("MODELSCOPE_ACCESS_KEY")
MODELSCOPE_BASE_URL = os.getenv("MODELSCOPE_BASE_URL", "https://api-inference.modelscope.cn")
MODELSCOPE_MODEL = os.getenv("MODELSCOPE_MODEL", "deepseek-ai/DeepSeek-V4-Flash")

DOUBAO_API_KEY = os.getenv("DOUBAO_API_KEY")
DOUBAO_BASE_URL = os.getenv("DOUBAO_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3")
DOUBAO_MODEL = os.getenv("DOUBAO_MODEL", "doubao-pro-4k")


def _build_prompt(machine_info: dict, alerts: list, kb_chunks: list) -> str:
    alerts_text = "\n".join([
        f"- {a['metric']}: {a['value']}{a.get('unit', '')} （{a['severity']}级告警）"
        for a in alerts
    ])
    kb_text = "\n\n---\n\n".join([
        f"【知识来源：{c['source']} / {c['section']}】\n{c['content']}"
        for c in kb_chunks
    ])
    return f"""你是一名工厂设备维修专家，正在分析以下设备的异常告警：

设备信息：
- 设备ID：{machine_info['machineId']}
- 设备名称：{machine_info['machineName']}
- 设备类型：{machine_info['machineType']}
- 位置：{machine_info['location']}

当前告警：
{alerts_text}

以下是从维修知识库中检索到的相关资料：
{kb_text}

请根据以上信息，以 JSON 格式输出故障诊断结果，格式如下：
{{
  "rootCauses": ["最可能的原因1", "可能的原因2"],
  "recommendedChecks": ["排查步骤1", "排查步骤2", "排查步骤3"],
  "estimatedSeverity": "low|medium|high",
  "confidence": "low|medium|high",
  "summary": "一句话诊断摘要（中文，不超过50字）"
}}

只返回 JSON，不要有其他解释文字。"""


def _clean_json_text(raw: str) -> str:
    raw = raw.strip()
    return raw.replace("```json", "").replace("```", "").strip()


def _call_modelscope(prompt: str) -> str:
    client = Anthropic(
        base_url=MODELSCOPE_BASE_URL,
        api_key=MODELSCOPE_API_KEY,
    )
    response = client.messages.create(
        model=MODELSCOPE_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,
        temperature=0.2,
    )
    return "".join(
        block.text
        for block in response.content
        if getattr(block, "type", None) == "text"
    )


def _call_doubao(prompt: str) -> str:
    client = OpenAI(
        api_key=DOUBAO_API_KEY,
        base_url=DOUBAO_BASE_URL,
    )
    response = client.chat.completions.create(
        model=DOUBAO_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=800,
    )
    return response.choices[0].message.content or ""


def _call_llm(prompt: str) -> tuple[str, str]:
    if MODELSCOPE_API_KEY:
        return _call_modelscope(prompt), "modelscope"
    if DOUBAO_API_KEY:
        return _call_doubao(prompt), "doubao"
    raise RuntimeError("未配置 MODELSCOPE_API_KEY 或 DOUBAO_API_KEY")


def run(anomaly_result: dict) -> dict:
    """
    主入口：故障诊断

    参数:
        anomaly_result: 来自 anomaly_agent.run() 的输出

    返回:
        {
            "machineId": str,
            "rootCauses": [...],
            "recommendedChecks": [...],
            "estimatedSeverity": str,
            "confidence": str,
            "summary": str,
            "kbSources": [...],
            "agentDurationMs": int
        }
    """
    t0 = time.time()

    alerts = anomaly_result.get("alerts", [])
    if not alerts:
        return {
            "machineId": anomaly_result.get("machineId"),
            "summary": "无异常，无需诊断",
            "rootCauses": [],
            "recommendedChecks": [],
            "agentDurationMs": 0
        }

    # 1. 构建 RAG 检索 query
    query_parts = [anomaly_result.get("machineType", "")]
    for a in alerts:
        query_parts.append(f"{a['metric']} {a['severity']}")
    query = " ".join(query_parts)

    # 2. 检索知识库
    kb_chunks = rag_search(query, top_k=3)
    print(f"[DiagnosisAgent] RAG 检索到 {len(kb_chunks)} 个知识片段")

    # 3. 调用 LLM。优先使用 ModelScope Anthropic 兼容接口，未配置时回退到豆包 OpenAI 兼容接口。
    prompt = _build_prompt(anomaly_result, alerts, kb_chunks)

    try:
        raw, provider = _call_llm(prompt)
        diagnosis = json.loads(_clean_json_text(raw))
        diagnosis["llmProvider"] = provider
        diagnosis["llmModel"] = MODELSCOPE_MODEL if provider == "modelscope" else DOUBAO_MODEL

    except json.JSONDecodeError:
        diagnosis = {
            "rootCauses": ["LLM 返回格式异常，需人工确认"],
            "recommendedChecks": ["检查设备告警日志", "联系维修工程师"],
            "estimatedSeverity": "medium",
            "confidence": "low",
            "summary": f"设备 {anomaly_result.get('machineId')} 存在 {len(alerts)} 个异常指标",
            "llmProvider": "format_error"
        }
    except Exception as e:
        print(f"[DiagnosisAgent] LLM 调用失败: {e}")
        diagnosis = {
            "rootCauses": [f"LLM 不可用，基于规则判断：{alerts[0]['metric']} 超限"],
            "recommendedChecks": ["立即停机检查", "查阅设备手册", "联系厂商"],
            "estimatedSeverity": "medium",
            "confidence": "low",
            "summary": f"设备 {anomaly_result.get('machineId')} 存在异常，建议人工介入",
            "llmProvider": "fallback"
        }

    duration_ms = int((time.time() - t0) * 1000)

    result = {
        "machineId": anomaly_result.get("machineId"),
        **diagnosis,
        "kbSources": [f"{c['source']} / {c['section']}" for c in kb_chunks],
        "agentDurationMs": duration_ms
    }

    print(f"[DiagnosisAgent] 诊断完成，耗时={duration_ms}ms，置信度={diagnosis.get('confidence')}")
    return result


if __name__ == "__main__":
    mock_anomaly = {
        "machineId": "machine-001",
        "machineName": "硫化压机 #1",
        "machineType": "tire_curing_press",
        "location": "车间A-1",
        "status": "warning",
        "alerts": [
            {
                "metric": "curing_temperature",
                "value": 179.2,
                "unit": "°C",
                "severity": "warning",
                "description": "curing_temperature = 179.2°C，超过警告阈值 178°C"
            }
        ]
    }
    result = run(mock_anomaly)
    print(json.dumps(result, ensure_ascii=False, indent=2))
