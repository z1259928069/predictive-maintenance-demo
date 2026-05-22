"""
维修工单 Agent
对应官方：Repair Planner Agent（challenge-2）

逻辑：接收诊断结果 → 生成结构化维修工单 JSON
"""

import json
import time
import uuid
from datetime import datetime

# 严重程度 → 优先级映射
SEVERITY_TO_PRIORITY = {
    "high":   "P1",
    "medium": "P2",
    "low":    "P3"
}

# 严重程度 → 建议停机时间（分钟）
SEVERITY_TO_DOWNTIME = {
    "high":   120,
    "medium": 60,
    "low":    30
}

# 指标 → 常见备件映射
METRIC_TO_PARTS = {
    "curing_temperature":  ["temperature_sensor", "heating_element"],
    "cycle_time":          ["timer_relay", "pneumatic_valve"],
    "pressure":            ["pressure_sensor", "hydraulic_seal"],
    "motor_temperature":   ["cooling_fan", "motor_bearing"],
    "extrusion_speed":     ["vfd_control_board", "speed_sensor"],
    "rotor_speed":         ["encoder", "vfd_control_board"],
    "mixing_temperature":  ["temperature_sensor", "cooling_water_valve"],
    "drum_speed":          ["servo_motor", "encoder"],
    "defect_rate":         ["xray_tube", "detector_panel"]
}


def run(anomaly_result: dict, diagnosis_result: dict) -> dict:
    """
    主入口：生成维修工单

    参数:
        anomaly_result:   来自 anomaly_agent.run() 的输出
        diagnosis_result: 来自 diagnosis_agent.run() 的输出

    返回:
        标准维修工单 JSON
    """
    t0 = time.time()

    machine_id = anomaly_result.get("machineId", "unknown")
    alerts     = anomaly_result.get("alerts", [])
    severity   = diagnosis_result.get("estimatedSeverity", "medium")
    priority   = SEVERITY_TO_PRIORITY.get(severity, "P2")
    downtime   = SEVERITY_TO_DOWNTIME.get(severity, 60)

    # 涉及指标
    affected_metrics = [a["metric"] for a in alerts]

    # 推断所需备件（去重保序）
    parts = []
    for metric in affected_metrics:
        parts.extend(METRIC_TO_PARTS.get(metric, []))
    parts = list(dict.fromkeys(parts))

    # 工单编号
    now = datetime.now()
    work_order_id = f"WO-{now.strftime('%Y%m%d')}-{str(uuid.uuid4())[:6].upper()}"

    root_causes    = diagnosis_result.get("rootCauses", [])
    suspected_fault = root_causes[0] if root_causes else f"{', '.join(affected_metrics)} 异常"
    actions        = diagnosis_result.get("recommendedChecks", [])
    if not actions:
        actions = ["检查相关传感器", "联系设备厂商", "查阅维修手册"]

    duration_ms = int((time.time() - t0) * 1000)

    work_order = {
        "workOrderId":   work_order_id,
        "createdAt":     now.isoformat(),
        "machineId":     machine_id,
        "machineName":   anomaly_result.get("machineName", ""),
        "location":      anomaly_result.get("location", ""),
        "priority":      priority,
        "status":        "OPEN",
        "alertSummary": {
            "overallStatus":  anomaly_result.get("status"),
            "alertCount":     len(alerts),
            "affectedMetrics": affected_metrics
        },
        "suspectedFault":         suspected_fault,
        "diagnosisSummary":       diagnosis_result.get("summary", ""),
        "actions":                actions,
        "suggestedDowntimeMinutes": downtime,
        "parts":                  parts,
        "kbReferences":           diagnosis_result.get("kbSources", []),
        "agentDurationMs":        duration_ms
    }

    print(f"[WorkorderAgent] 工单生成: {work_order_id}，"
          f"优先级={priority}，停机={downtime}min，耗时={duration_ms}ms")
    return work_order


if __name__ == "__main__":
    mock_anomaly = {
        "machineId": "machine-001",
        "machineName": "硫化压机 #1",
        "machineType": "tire_curing_press",
        "location": "车间A-1",
        "status": "warning",
        "alerts": [{"metric": "curing_temperature", "value": 179.2,
                    "unit": "°C", "severity": "warning", "description": "..."}]
    }
    mock_diagnosis = {
        "rootCauses": ["温控传感器漂移"],
        "recommendedChecks": ["检查热电偶", "用手持仪比对", "更换传感器"],
        "estimatedSeverity": "medium",
        "confidence": "high",
        "summary": "硫化温度偏高，疑似传感器漂移",
        "kbSources": ["curing_temperature_excessive.md / 可能原因"]
    }
    result = run(mock_anomaly, mock_diagnosis)
    print(json.dumps(result, ensure_ascii=False, indent=2))
