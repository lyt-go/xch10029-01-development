"""预警发布领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class EarlyWarningService(BaseModuleService):
    MODULE = "early_warning"
    ENTITY = "预警信息"
    OPERATION_TERM = "分析研判"
    ACTION_HOLD = None
    LIST_FIELDS = ["预警编号", "隐患点", "预警等级", "影响范围", "发布范围", "发布人", "发布时间", "备注说明"]
    REQUIRED_FIELDS = ["预警编号", "隐患点", "预警等级"]
    STATUS_ORDER = ["待研判", "已研判", "已发布", "已解除"]
    ACTION_RULES = {"分析研判": "已研判", "确认发布": "已发布", "解除预警": "已解除", "升级预警": "待研判"}
    NEGATIVE_ACTIONS = []
