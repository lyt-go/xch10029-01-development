"""卫星InSAR领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SatelliteInsarService(BaseModuleService):
    MODULE = "satellite_insar"
    ENTITY = "形变分析"
    OPERATION_TERM = "下载数据"
    ACTION_HOLD = None
    LIST_FIELDS = ["分析区域", "数据源", "形变速率", "形变范围", "精度评估", "分析人", "分析日期", "备注说明"]
    REQUIRED_FIELDS = ["分析区域", "数据源", "形变速率"]
    STATUS_ORDER = ["待分析", "分析中", "已完成", "需复核"]
    ACTION_RULES = {"下载数据": "分析中", "开始分析": "已完成", "完成分析": "需复核", "复核确认": "待分析"}
    NEGATIVE_ACTIONS = []
