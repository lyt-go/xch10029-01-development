"""现场检查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SiteInspectService(BaseModuleService):
    MODULE = "site_inspect"
    ENTITY = "检查记录"
    OPERATION_TERM = "开始检查"
    ACTION_HOLD = None
    LIST_FIELDS = ["检查隐患点", "检查项目", "检查结果", "变形迹象", "裂缝描述", "检查人", "检查日期", "备注说明"]
    REQUIRED_FIELDS = ["检查隐患点", "检查项目", "检查结果"]
    STATUS_ORDER = ["待检查", "检查中", "情况稳定", "情况恶化", "需应急"]
    ACTION_RULES = {"开始检查": "检查中", "记录稳定": "情况稳定", "标记恶化": "情况恶化", "启动应急": "需应急"}
    NEGATIVE_ACTIONS = []
