"""巡查路线领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PatrolRouteService(BaseModuleService):
    MODULE = "patrol_route"
    ENTITY = "巡查方案"
    OPERATION_TERM = "发布方案"
    ACTION_HOLD = None
    LIST_FIELDS = ["路线名称", "途经隐患点", "巡查周期", "巡查内容", "负责人", "最近巡查", "下次巡查", "备注说明"]
    REQUIRED_FIELDS = ["路线名称", "途经隐患点", "巡查周期"]
    STATUS_ORDER = ["待执行", "已执行", "正常", "发现异常", "需加密"]
    ACTION_RULES = {"发布方案": "已执行", "记录正常": "正常", "标记异常": "发现异常", "加密巡查": "需加密"}
    NEGATIVE_ACTIONS = []
