"""隐患点登记领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HazardPointService(BaseModuleService):
    MODULE = "hazard_point"
    ENTITY = "隐患点"
    OPERATION_TERM = "确认登记"
    ACTION_HOLD = None
    LIST_FIELDS = ["隐患点编号", "灾害类型", "地理位置", "威胁对象", "风险等级", "登记人", "登记日期", "备注说明"]
    REQUIRED_FIELDS = ["隐患点编号", "灾害类型", "地理位置"]
    STATUS_ORDER = ["待登记", "已登记", "监测中", "已消除", "已注销"]
    ACTION_RULES = {"确认登记": "已登记", "开始监测": "监测中", "标记消除": "已消除", "申请注销": "已注销"}
    NEGATIVE_ACTIONS = []
