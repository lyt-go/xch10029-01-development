"""避让搬迁领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RelocateRecordService(BaseModuleService):
    MODULE = "relocate_record"
    ENTITY = "搬迁档案"
    OPERATION_TERM = "登记搬迁"
    ACTION_HOLD = None
    LIST_FIELDS = ["隐患点", "受威胁户数", "受威胁人数", "搬迁进度", "安置地点", "负责人", "登记日期", "备注说明"]
    REQUIRED_FIELDS = ["隐患点", "受威胁户数", "受威胁人数"]
    STATUS_ORDER = ["待搬迁", "搬迁中", "已搬迁", "返回居住", "已安置"]
    ACTION_RULES = {"登记搬迁": "搬迁中", "更新进度": "已搬迁", "完成搬迁": "返回居住", "安置确认": "已安置"}
    NEGATIVE_ACTIONS = []
