"""疏散演练领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EvacuationDrillService(BaseModuleService):
    MODULE = "evacuation_drill"
    ENTITY = "演练记录"
    OPERATION_TERM = "制定计划"
    ACTION_HOLD = None
    LIST_FIELDS = ["演练方案", "演练区域", "参与人数", "疏散耗时", "演练评估", "负责人", "演练日期", "备注说明"]
    REQUIRED_FIELDS = ["演练方案", "演练区域", "参与人数"]
    STATUS_ORDER = ["计划中", "已通知", "已完成", "评估中", "需改进"]
    ACTION_RULES = {"制定计划": "已通知", "通知居民": "已完成", "完成演练": "评估中", "评估总结": "需改进"}
    NEGATIVE_ACTIONS = []
