"""应急方案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EmergencyPlanService(BaseModuleService):
    MODULE = "emergency_plan"
    ENTITY = "应急预案"
    OPERATION_TERM = "提交审批"
    ACTION_HOLD = None
    LIST_FIELDS = ["方案编号", "方案名称", "适用灾种", "响应级别", "指挥长", "撤离路线", "安置点", "编制日期", "备注说明"]
    REQUIRED_FIELDS = ["方案名称", "适用灾种", "响应级别"]
    STATUS_ORDER = ["编制中", "已审批", "演练中", "已发布", "已废止"]
    ACTION_RULES = {"提交审批": "已审批", "审批通过": "演练中", "组织演练": "已发布", "废止方案": "已废止"}
    NEGATIVE_ACTIONS = []
