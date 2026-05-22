"""
串行编排入口
对应官方：challenge-4 多 Agent 编排

流程：遥测输入 → 异常检测 → 故障诊断(RAG+LLM) → 维修工单
"""

import json
import sys
import os
import time

sys.path.insert(0, os.path.dirname(__file__))

from agents import anomaly_agent, diagnosis_agent, workorder_agent, scheduler_agent, parts_agent


def _step(agent: str, role: str, status: str, summary: str, output: dict) -> dict:
    return {
        "agent": agent,
        "role": role,
        "status": status,
        "summary": summary,
        "output": output,
    }


def run_maintenance_pipeline(machine_id: str, readings: list) -> dict:
    """
    完整预测性维护流水线

    参数:
        machine_id: 设备ID，如 "machine-001"
        readings: [{"metric": str, "value": float}, ...]

    返回:
        包含各 Agent 输出的完整结果字典
    """
    t_total = time.time()
    print(f"\n{'='*60}")
    print(f"[Pipeline] 开始处理设备 {machine_id} 的遥测数据")
    print(f"{'='*60}")

    # ── Step 1: 异常检测 Agent ──────────────────────────────
    print("\n[Step 1/5] 异常检测 Agent 运行中...")
    alert = anomaly_agent.run(machine_id, readings)

    if alert.get("status") == "normal" or not alert.get("alerts"):
        total_ms = int((time.time() - t_total) * 1000)
        print(f"\n[Pipeline] 设备正常，无需后续处理，总耗时={total_ms}ms")
        steps = [
            _step(
                "anomaly_detection",
                "识别遥测异常并判定 warning/critical 等级",
                "completed",
                "所有指标正常，未触发后续维修流程",
                alert,
            ),
            _step("fault_diagnosis", "基于 RAG + LLM 诊断故障根因", "skipped", "无异常，跳过诊断", {}),
            _step("repair_planner", "生成维修计划和工单范围", "skipped", "无异常，跳过维修计划", {}),
            _step("maintenance_scheduler", "规划维修窗口和生产影响", "skipped", "无异常，跳过排程", {}),
            _step("parts_checker", "检查备件库存和采购需求", "skipped", "无异常，跳过备件检查", {}),
        ]
        return {
            "machineId":      machine_id,
            "pipelineStatus": "normal",
            "message":        "所有指标正常，无需维修",
            "alert":          alert,
            "agentSteps":     steps,
            "totalDurationMs": total_ms
        }

    print(f"  → 发现 {len(alert['alerts'])} 个告警，整体状态: {alert['status']}")

    # ── Step 2: 故障诊断 Agent（RAG + LLM）─────────────────
    print("\n[Step 2/5] 故障诊断 Agent 运行中（RAG + LLM）...")
    diagnosis = diagnosis_agent.run(alert)
    print(f"  → 诊断摘要: {diagnosis.get('summary', 'N/A')}")

    # ── Step 3: 维修工单 Agent ──────────────────────────────
    print("\n[Step 3/5] 维修计划 Agent 运行中...")
    work_order = workorder_agent.run(alert, diagnosis)
    print(f"  → 工单ID: {work_order['workOrderId']}，优先级: {work_order['priority']}")

    # —— Step 4: 维护排程 Agent ————————————————————————————————
    print("\n[Step 4/5] 维护排程 Agent 运行中...")
    schedule = scheduler_agent.run(alert, work_order)
    print(f"  → 排程ID: {schedule['scheduleId']}，影响: {schedule['productionImpact']}")

    # —— Step 5: 备件检查 Agent ————————————————————————————————
    print("\n[Step 5/5] 备件检查 Agent 运行中...")
    parts_check = parts_agent.run(work_order)
    print(f"  → 缺口备件: {len(parts_check['shortages'])} 个")

    total_ms = int((time.time() - t_total) * 1000)
    print(f"\n[Pipeline] 完成！总耗时={total_ms}ms")
    print(f"{'='*60}\n")

    steps = [
        _step(
            "anomaly_detection",
            "识别遥测异常并判定 warning/critical 等级",
            "completed",
            f"发现 {len(alert.get('alerts', []))} 个告警，整体状态 {alert.get('status')}",
            alert,
        ),
        _step(
            "fault_diagnosis",
            "基于 RAG + LLM 诊断故障根因",
            "completed",
            diagnosis.get("summary", ""),
            diagnosis,
        ),
        _step(
            "repair_planner",
            "生成维修计划、维修动作和工单范围",
            "completed",
            work_order.get("diagnosisSummary", ""),
            work_order,
        ),
        _step(
            "maintenance_scheduler",
            "规划维修窗口、停机时长和生产影响",
            "completed",
            schedule.get("dispatchPolicy", ""),
            schedule,
        ),
        _step(
            "parts_checker",
            "检查备件库存并判断是否需要采购",
            "completed",
            parts_check.get("recommendation", ""),
            parts_check,
        ),
    ]

    return {
        "machineId":      machine_id,
        "pipelineStatus": alert["status"],
        "alert":          alert,
        "diagnosis":      diagnosis,
        "workOrder":      work_order,
        "schedule":       schedule,
        "partsCheck":     parts_check,
        "agentSteps":     steps,
        "totalDurationMs": total_ms
    }


if __name__ == "__main__":
    result = run_maintenance_pipeline(
        machine_id="machine-001",
        readings=[
            {"metric": "curing_temperature", "value": 179.2},
            {"metric": "cycle_time",         "value": 14.5},
            {"metric": "pressure",           "value": 17.8}
        ]
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
