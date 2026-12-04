"""预警依据视图与应急方案启动办理接口。

这些跨模块场景端点统一挂在 ``/api/evidence-basis`` 下，
且必须在通用资源路由 ``/api/{module}`` 之前注册（见 app.routers.__init__）。
业务规则全部位于 app.services.evidence_basis。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.evidence_basis import evidence_service

router = APIRouter(prefix="/api/evidence-basis", tags=["预警依据"])


class RequisitionPayload(BaseModel):
    warning_no: str
    commander: str
    plan_no: str | None = None
    segment_refs: list[str | int] = Field(default_factory=list)
    remark: str | None = None
    source: str | None = None


class VerifyPayload(BaseModel):
    action: str
    operator: str = "核验席"
    reason: str | None = None


class MaterialPayload(BaseModel):
    material_no: str
    warning_no: str
    material_name: str | None = None
    material_type: str = "补报材料"
    hazard_point: str | None = None
    sender: str | None = None
    remark: str | None = None
    segments: list[dict[str, Any]] = Field(default_factory=list)


class ApplicationPayload(BaseModel):
    commander: str
    warning_no: str
    plan_name: str | None = None
    plan_no: str | None = None
    segment_refs: list[str | int] = Field(default_factory=list)
    shift: str | None = None
    response_level: str | None = None
    settlement: str | None = None
    remark: str | None = None


class LaunchPayload(BaseModel):
    commander: str | None = None
    shift: str | None = None
    requisition_no: str | None = None
    segment_refs: list[str | int] | None = None
    remark: str | None = None


@router.get("/warnings")
def basis_warnings() -> dict[str, Any]:
    """列出有依据材料的警次及四类分段计数。"""
    return evidence_service.list_basis_warnings()


@router.get("/warnings/{warning_no}/basis")
def warning_basis(warning_no: str) -> dict[str, Any]:
    """预警依据视图主聚合：可采用覆盖 / 待核 / 已撤回 / 邻点排除 / 领用与冻结记录。"""
    view = evidence_service.basis_view(warning_no)
    if view is None:
        raise HTTPException(status_code=404, detail=f"预警 {warning_no} 不存在")
    return view


@router.get("/materials")
def list_materials(warning_no: str | None = None) -> dict[str, Any]:
    items = evidence_service.list_materials(warning_no)
    return {"items": items, "total": len(items)}


@router.get("/segments")
def list_segments(warning_no: str | None = None) -> dict[str, Any]:
    items = evidence_service.list_segments(warning_no)
    return {"items": items, "total": len(items)}


@router.get("/shift/current")
def current_shift() -> dict[str, Any]:
    """当前班次与本班唯一已启动方案。"""
    return evidence_service.current_shift()


@router.post("/requisitions")
def create_requisition(payload: RequisitionPayload) -> dict[str, Any]:
    """从预警详情页核对材料并生成应急依据领用记录。"""
    return evidence_service.create_requisition(payload.model_dump())


@router.post("/segments/{segment_ref}/verify")
def verify_segment(segment_ref: str, payload: VerifyPayload) -> dict[str, Any]:
    """核验席对分段执行「撤回资格」或「核验通过」，全程留痕。"""
    return evidence_service.verify_segment(
        segment_ref, payload.action.strip(), payload.operator, payload.reason
    )


@router.post("/materials")
def create_material(payload: MaterialPayload) -> dict[str, Any]:
    """登记 EV-84 式补报材料，其分段一律进入待核。"""
    return evidence_service.create_material(payload.model_dump())


@router.post("/applications")
def create_application(payload: ApplicationPayload) -> dict[str, Any]:
    """指挥员提交另一份方案申请（同时生成依据领用记录）。"""
    return evidence_service.create_application(payload.model_dump())


@router.get("/applications")
def list_applications() -> dict[str, Any]:
    """应急方案工作台：演练场景的全部在办/已办申请及核对结果。"""
    items = evidence_service.list_applications()
    return {"items": items, "total": len(items)}


@router.get("/applications/{plan_ref}")
def get_application(plan_ref: str) -> dict[str, Any]:
    """回查单份申请：领用记录、分段资格核对、历次启动办理结果与原因。"""
    view = evidence_service.get_application(plan_ref)
    if view is None:
        raise HTTPException(status_code=404, detail=f"方案申请 {plan_ref} 不存在")
    return view


@router.post("/plans/{plan_ref}/launch")
def launch_plan(plan_ref: str, payload: LaunchPayload | None = None) -> dict[str, Any]:
    """应急方案工作台启动办理：核对领用记录与分段资格，执行本班唯一方案闸门。"""
    return evidence_service.launch_plan(plan_ref, (payload or LaunchPayload()).model_dump())


@router.post("/reset")
def reset_scenario() -> dict[str, Any]:
    """把全部数据恢复为种子初始状态，供演练脚本/评审重播场景。"""
    return evidence_service.reset_scenario()
