"""地质调查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GeologySurveyService(BaseModuleService):
    MODULE = "geology_survey"
    ENTITY = "调查报告"
    OPERATION_TERM = "开始调查"
    ACTION_HOLD = None
    LIST_FIELDS = ["调查区域", "地层岩性", "构造特征", "水文条件", "稳定性评价", "调查人", "调查日期", "备注说明"]
    REQUIRED_FIELDS = ["调查区域", "地层岩性", "构造特征"]
    STATUS_ORDER = ["待调查", "调查中", "已报告", "需补充"]
    ACTION_RULES = {"开始调查": "调查中", "提交报告": "已报告", "复核通过": "需补充", "退回补充": "待调查"}
    NEGATIVE_ACTIONS = []
