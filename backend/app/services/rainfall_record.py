"""降雨记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RainfallRecordService(BaseModuleService):
    MODULE = "rainfall_record"
    ENTITY = "降雨数据"
    OPERATION_TERM = "录入数据"
    ACTION_HOLD = None
    LIST_FIELDS = ["监测站点", "小时雨量", "日累计雨量", "降雨强度", "触发阈值", "记录人", "记录日期", "备注说明"]
    REQUIRED_FIELDS = ["监测站点", "小时雨量", "日累计雨量"]
    STATUS_ORDER = ["已记录", "正常降雨", "暴雨预警", "特大暴雨"]
    ACTION_RULES = {"录入数据": "正常降雨", "暴雨警报": "暴雨预警", "特大警报": "特大暴雨", "解除警报": "已记录"}
    NEGATIVE_ACTIONS = []
