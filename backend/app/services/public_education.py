"""科普宣传领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PublicEducationService(BaseModuleService):
    MODULE = "public_education"
    ENTITY = "宣传活动"
    OPERATION_TERM = "策划方案"
    ACTION_HOLD = None
    LIST_FIELDS = ["活动主题", "宣传形式", "受众群体", "参与人数", "覆盖区域", "负责人", "活动日期", "备注说明"]
    REQUIRED_FIELDS = ["活动主题", "宣传形式", "受众群体"]
    STATUS_ORDER = ["策划中", "筹备中", "已开展", "已总结", "已取消"]
    ACTION_RULES = {"策划方案": "筹备中", "筹备物资": "已开展", "开展活动": "已总结", "总结归档": "已取消"}
    NEGATIVE_ACTIONS = []
