"""无人机巡查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DroneSurveyService(BaseModuleService):
    MODULE = "drone_survey"
    ENTITY = "航拍任务"
    OPERATION_TERM = "制定任务"
    ACTION_HOLD = None
    LIST_FIELDS = ["任务区域", "飞行路线", "拍摄分辨率", "数据大小", "覆盖面积", "操作员", "飞行日期", "备注说明"]
    REQUIRED_FIELDS = ["任务区域", "飞行路线", "拍摄分辨率"]
    STATUS_ORDER = ["待执行", "飞行中", "已完成", "数据处理", "异常中断"]
    ACTION_RULES = {"制定任务": "飞行中", "开始飞行": "已完成", "完成飞行": "数据处理", "处理数据": "异常中断"}
    NEGATIVE_ACTIONS = []
