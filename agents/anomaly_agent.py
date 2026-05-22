"""
异常检测 Agent
对应官方：challenge-1/agents/anomaly_classification_agent.py

逻辑：读取设备信息 → 查阈值 → 规则判断 → 输出告警结构
数据源：本地 JSON（官方用 Cosmos DB）
"""

import json
import os
import time

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def _load_json(filename: str):
    with open(os.path.join(DATA_DIR, filename), "r", encoding="utf-8") as f:
        return json.load(f)


def get_machine_info(machine_id: str):
    """模拟官方 get_machine_data 工具"""
    machines = _load_json("machines.json")
    for m in machines:
        if m["machineId"] == machine_id:
            return m
    return None


def get_thresholds(machine_type: str):
    """模拟官方 get_thresholds 工具"""
    thresholds = _load_json("thresholds.json")
    return [t for t in thresholds if t["machineType"] == machine_type]


def _classify_severity(value: float, threshold: dict) -> str:
    """
    规则判断严重程度
    返回: "normal" | "warning" | "critical"
    """
    if "criticalThreshold" in threshold and value > threshold["criticalThreshold"]:
        return "critical"
    if "warningThreshold" in threshold and value > threshold["warningThreshold"]:
        return "warning"
    if "normalMin" in threshold and value < threshold["normalMin"]:
        return "warning"
    return "normal"


def run(machine_id: str, readings: list) -> dict:
    """
    主入口：异常检测

    参数:
        machine_id: 设备ID，如 "machine-001"
        readings: [{"metric": str, "value": float}, ...]

    返回:
        {
            "machineId": str,
            "machineName": str,
            "machineType": str,
            "status": "normal" | "warning" | "critical",
            "alerts": [...],
            "agentDurationMs": int
        }
    """
    t0 = time.time()

    # 1. 获取设备信息
    machine = get_machine_info(machine_id)
    if not machine:
        return {"error": f"未找到设备 {machine_id}"}

    machine_type = machine["machineType"]

    # 2. 获取阈值规则
    thresholds = get_thresholds(machine_type)
    threshold_map = {t["metric"]: t for t in thresholds}

    # 3. 逐指标规则判断
    alerts = []
    overall_status = "normal"

    for reading in readings:
        metric = reading["metric"]
        value = reading["value"]

        if metric not in threshold_map:
            continue

        threshold = threshold_map[metric]
        severity = _classify_severity(value, threshold)

        if severity != "normal":
            unit = threshold.get("unit", "")
            warning_val = threshold.get("warningThreshold", "N/A")
            alerts.append({
                "metric": metric,
                "value": value,
                "unit": unit,
                "severity": severity,
                "description": (
                    f"{metric} = {value}{unit}，"
                    f"超过{'警告' if severity == 'warning' else '严重'}阈值 {warning_val}{unit}"
                )
            })

            if severity == "critical" or overall_status == "critical":
                overall_status = "critical"
            elif severity == "warning":
                overall_status = "warning"

    duration_ms = int((time.time() - t0) * 1000)

    result = {
        "machineId": machine_id,
        "machineName": machine["name"],
        "machineType": machine_type,
        "location": machine["location"],
        "status": overall_status,
        "alerts": alerts,
        "agentDurationMs": duration_ms
    }

    print(f"[AnomalyAgent] {machine_id} → status={overall_status}, "
          f"alerts={len(alerts)}, 耗时={duration_ms}ms")
    return result


if __name__ == "__main__":
    result = run(
        machine_id="machine-001",
        readings=[
            {"metric": "curing_temperature", "value": 179.2},
            {"metric": "cycle_time", "value": 14.5},
            {"metric": "pressure", "value": 17.8}
        ]
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
