"""值班安排领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DutyScheduleService(BaseModuleService):
    MODULE = "duty_schedule"
    ENTITY = "值班记录"
    OPERATION_TERM = "安排值班"
    ACTION_HOLD = None
    LIST_FIELDS = ["值班人员", "值班时段", "值班区域", "风险状况", "异常情况", "交班人", "值班日期", "备注说明"]
    REQUIRED_FIELDS = ["值班人员", "值班时段", "值班区域"]
    STATUS_ORDER = ["已排班", "值班中", "已交班", "异常交接"]
    ACTION_RULES = {"安排值班": "值班中", "开始值班": "已交班", "正常交班": "异常交接", "异常交班": "已排班"}
    NEGATIVE_ACTIONS = []
