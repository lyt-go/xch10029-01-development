"""资金拨付领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class FundAllocateService(BaseModuleService):
    MODULE = "fund_allocate"
    ENTITY = "资金台账"
    OPERATION_TERM = "提交申请"
    ACTION_HOLD = None
    LIST_FIELDS = ["项目名称", "资金来源", "申请金额", "批准金额", "到账金额", "经办人", "登记日期", "备注说明"]
    REQUIRED_FIELDS = ["项目名称", "资金来源", "申请金额"]
    STATUS_ORDER = ["待申请", "已申请", "已批准", "已拨付", "已使用"]
    ACTION_RULES = {"提交申请": "已申请", "批准拨付": "已批准", "到账登记": "已拨付", "使用登记": "已使用"}
    NEGATIVE_ACTIONS = []
