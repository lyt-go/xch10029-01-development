"""专家评审领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ExpertReviewService(BaseModuleService):
    MODULE = "expert_review"
    ENTITY = "评审意见"
    OPERATION_TERM = "组织评审"
    ACTION_HOLD = None
    LIST_FIELDS = ["评审项目", "评审专家", "评审意见", "风险等级", "处理建议", "评审日期", "记录人", "备注说明"]
    REQUIRED_FIELDS = ["评审项目", "评审专家", "评审意见"]
    STATUS_ORDER = ["待评审", "评审中", "已出具", "已采纳", "有争议"]
    ACTION_RULES = {"组织评审": "评审中", "出具意见": "已出具", "采纳建议": "已采纳", "记录争议": "有争议"}
    NEGATIVE_ACTIONS = []
