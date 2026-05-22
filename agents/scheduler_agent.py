"""
维护排程 Agent

根据异常等级、设备位置和维修计划生成建议维修窗口。
对应 agentic-factory-hack 中 Maintenance Scheduler 的轻量本地实现。
"""

import time
from datetime import datetime, timedelta


STATUS_DELAY_MINUTES = {
    "critical": 20,
    "warning": 180,
    "normal": 720,
}


def run(anomaly_result: dict, work_order: dict) -> dict:
    t0 = time.time()

    status = anomaly_result.get("status", "normal")
    priority = work_order.get("priority", "P3")
    downtime_minutes = int(work_order.get("suggestedDowntimeMinutes", 30))
    delay = STATUS_DELAY_MINUTES.get(status, 360)

    start = datetime.now() + timedelta(minutes=delay)
    end = start + timedelta(minutes=downtime_minutes)

    if status == "critical":
        production_impact = "high"
        dispatch_policy = "当前生产周期结束后立即停机，优先派发高级维修工程师。"
    elif status == "warning":
        production_impact = "medium"
        dispatch_policy = "安排在最近一个换班或低负载窗口，维修前持续监控趋势。"
    else:
        production_impact = "low"
        dispatch_policy = "合并到下一次计划性点检窗口。"

    schedule = {
        "scheduleId": f"SCH-{start.strftime('%Y%m%d%H%M')}-{priority}",
        "machineId": anomaly_result.get("machineId"),
        "priority": priority,
        "recommendedStart": start.isoformat(timespec="minutes"),
        "recommendedEnd": end.isoformat(timespec="minutes"),
        "durationMinutes": downtime_minutes,
        "productionImpact": production_impact,
        "dispatchPolicy": dispatch_policy,
        "agentDurationMs": int((time.time() - t0) * 1000),
    }

    print(
        f"[SchedulerAgent] 排程生成: {schedule['scheduleId']}，"
        f"影响={production_impact}，窗口={schedule['recommendedStart']}"
    )
    return schedule
