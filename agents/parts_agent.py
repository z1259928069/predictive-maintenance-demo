"""
备件检查 Agent

检查维修计划所需备件库存，并给出采购/调拨建议。
对应 agentic-factory-hack 中 Parts Ordering Agent 的轻量本地实现。
"""

import json
import os
import time


DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")


def _load_inventory() -> dict:
    path = os.path.join(DATA_DIR, "parts_inventory.json")
    with open(path, "r", encoding="utf-8") as f:
        rows = json.load(f)
    return {item["partId"]: item for item in rows}


def run(work_order: dict) -> dict:
    t0 = time.time()
    inventory = _load_inventory()
    required_parts = work_order.get("parts", [])

    checks = []
    shortages = []
    for part in required_parts:
        item = inventory.get(part, {
            "partId": part,
            "name": part,
            "stock": 0,
            "reorderPoint": 1,
            "leadTimeDays": 7,
            "supplier": "待确认供应商",
        })
        available = int(item.get("stock", 0))
        status = "available" if available > 0 else "shortage"
        if available <= 0:
            shortages.append(part)
        checks.append({
            "partId": part,
            "name": item.get("name", part),
            "stock": available,
            "reorderPoint": item.get("reorderPoint", 1),
            "leadTimeDays": item.get("leadTimeDays", 7),
            "supplier": item.get("supplier", ""),
            "status": status,
        })

    purchase_order_required = bool(shortages)
    if purchase_order_required:
        recommendation = f"存在 {len(shortages)} 个备件缺口，建议立即采购或跨线调拨。"
    elif required_parts:
        recommendation = "所需备件库存满足本次维修，建议预留并锁定库存。"
    else:
        recommendation = "未识别到专用备件需求，仅需通用检查工具。"

    result = {
        "machineId": work_order.get("machineId"),
        "workOrderId": work_order.get("workOrderId"),
        "requiredParts": required_parts,
        "checks": checks,
        "shortages": shortages,
        "purchaseOrderRequired": purchase_order_required,
        "recommendation": recommendation,
        "agentDurationMs": int((time.time() - t0) * 1000),
    }

    print(
        f"[PartsAgent] 备件检查完成: required={len(required_parts)}，"
        f"shortages={len(shortages)}"
    )
    return result
