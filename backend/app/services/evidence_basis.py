"""预警依据领域服务：警次材料核对、领用记录、分段资格流转与方案启动办理。

业务规则（只在本服务内判定，路由层不做业务判断）：

1. 证据按「预警编号 + 隐患点编号」双字段定界；邻点即使存在同名便道，
   其分段也只能进入 ``scope_excluded``，永远不能成为本次预警的采用覆盖。
2. 只有资格状态为「已核定」的本警次分段可以作为启动依据；
   「待核」（如 EV-84 未经核定补报）与「已撤回」分段一律排除。
3. 领用记录保存领用时选定的分段快照；启动办理时重新核对当前分段资格，
   实际采用的材料与范围以不可变快照写入启动记录和方案。
4. 每个班次只能启动一份方案：同一班次已有「已启动」记录时，
   后续启动被拒绝并在该在办申请上留办理结果与原因，可回查。
5. 已启动方案的采用快照不随后续核验（撤回恢复、补报通过等）改变，
   先前记录不被新材料替换。
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from app.store import store

CN_TZ = timezone(timedelta(hours=8))

CURRENT_SHIFT = "2026-12-04 白班"
PREVIOUS_SHIFT = "2026-12-03 夜班"

STATUS_CERTIFIED = "已核定"
STATUS_PENDING = "待核"
STATUS_WITHDRAWN = "已撤回"

VERIFY_ACTIONS = {
    "撤回资格": STATUS_WITHDRAWN,
    "核验通过": STATUS_CERTIFIED,
}

# 启动未通过的办理结果码（写入在办申请，供工作台回查原因）
FAIL_BASIS = "未启动-依据核对不通过"
FAIL_NO_REQUISITION = "未启动-缺少领用记录"
FAIL_SHIFT_UNIQUE = "未启动-本班唯一方案"


def now_text() -> str:
    """场景时间统一按北京时间记录。"""
    return datetime.now(CN_TZ).strftime("%Y-%m-%d %H:%M")


def next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0) or 0) for row in rows), default=0) + 1


def next_code(
    rows: list[dict[str, Any]], field: str, prefix: str, width: int = 0
) -> str:
    best = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for row in rows:
        match = pattern.match(str(row.get(field, "")))
        if match:
            best = max(best, int(match.group(1)))
    number = best + 1
    return f"{prefix}{number:0{width}d}" if width else f"{prefix}{number}"


class EvidenceBasisService:
    # ── 只读聚合：预警依据视图 ──────────────────────────────────────────────

    def basis_view(self, warning_no: str) -> dict[str, Any] | None:
        warning = self._find_warning(warning_no)
        if warning is None:
            return None
        hp_id = str(warning.get("隐患点", ""))
        hazard = next(
            (h for h in store.rows("hazard_point") if h.get("隐患点编号") == hp_id),
            None,
        )

        segments = store.rows("evidence_segment")
        in_scope = [
            s for s in segments
            if str(s.get("预警编号", "")) == str(warning_no)
            and str(s.get("隐患点", "")) == hp_id
        ]
        road_names = {s.get("便道名称") for s in in_scope if s.get("便道名称")}
        scope_excluded = [
            s for s in segments
            if s.get("便道名称") in road_names
            and not (
                str(s.get("预警编号", "")) == str(warning_no)
                and str(s.get("隐患点", "")) == hp_id
            )
        ]

        adoptable = [s for s in in_scope if s.get("资格状态") == STATUS_CERTIFIED]
        pending = [s for s in in_scope if s.get("资格状态") == STATUS_PENDING]
        withdrawn = [s for s in in_scope if s.get("资格状态") == STATUS_WITHDRAWN]
        other = [
            s for s in in_scope
            if s.get("资格状态") not in (STATUS_CERTIFIED, STATUS_PENDING, STATUS_WITHDRAWN)
        ]
        for seg in scope_excluded:
            seg["_exclude_reason"] = (
                f"分段属于{seg.get('隐患点')}（{self._hazard_location(seg.get('隐患点'))}），"
                f"与本次预警 {warning_no} 的隐患点 {hp_id} 不同；"
                f"即便便道名称同为「{seg.get('便道名称')}」，也不能充当本次预警证据"
            )

        materials = [
            m for m in store.rows("evidence_material")
            if str(m.get("预警编号", "")) == str(warning_no)
        ]
        requisitions = sorted(
            (r for r in store.rows("evidence_requisition")
             if str(r.get("预警编号", "")) == str(warning_no)),
            key=lambda r: int(r.get("id", 0)),
        )
        logs = sorted(
            (log for log in store.rows("evidence_verification_log")
             if str(log.get("预警编号", "")) == str(warning_no)),
            key=lambda log: int(log.get("id", 0)),
        )
        launches = sorted(
            (l for l in store.rows("plan_launch_record")
             if str(l.get("预警编号", "")) == str(warning_no)),
            key=lambda l: int(l.get("id", 0)),
        )
        plans = [
            p for p in store.rows("emergency_plan")
            if str(p.get("预警编号", "")) == str(warning_no)
        ]
        shift_winner = self._shift_winner(CURRENT_SHIFT)

        return {
            "warning": warning,
            "hazard_point": hazard,
            "current_shift": CURRENT_SHIFT,
            "categories": {
                "adoptable": adoptable,
                "pending": pending,
                "withdrawn": withdrawn,
                "scope_excluded": scope_excluded,
                "other": other,
            },
            "materials": materials,
            "requisitions": requisitions,
            "verification_logs": logs,
            "launches": launches,
            "plans": plans,
            "current_shift_launch": shift_winner,
            "summary": {
                "adoptable_count": len(adoptable),
                "pending_count": len(pending),
                "withdrawn_count": len(withdrawn),
                "scope_excluded_count": len(scope_excluded),
                "requisition_count": len(requisitions),
                "launched_count": sum(1 for l in launches if l.get("结果") == "已启动"),
                "current_shift_winner": (shift_winner or {}).get("方案编号"),
            },
            "rules": [
                "仅本警次隐患点范围内、资格状态为「已核定」的分段可作为启动依据",
                "已撤回核定的路段与未经核定的补报（待核）不得作为启动依据",
                "邻点同名便道按隐患点编号定界排除，名称相同不构成证据",
                "已采用的材料与覆盖随原方案冻结，后续核验通过不能替换先前记录",
                "本班只能启动一份方案，先启动者保存实际采用记录，另一份可回查原因",
            ],
        }

    def list_basis_warnings(self) -> dict[str, Any]:
        """供工作台申请弹窗选择警次：列出有依据材料的警次及核对计数。"""
        segment_rows = store.rows("evidence_segment")
        warning_rows = store.rows("early_warning")
        warning_nos = {s.get("预警编号") for s in segment_rows if s.get("预警编号")}
        items = []
        for no in sorted(warning_nos):
            warning = self._find_warning(str(no))
            segs = [s for s in segment_rows if str(s.get("预警编号")) == str(no)]
            hp_id = warning.get("隐患点") if warning else (segs[0].get("隐患点") if segs else "")
            in_scope = [s for s in segs if str(s.get("隐患点")) == str(hp_id)]
            items.append({
                "warning_no": no,
                "warning_level": warning.get("预警等级") if warning else "",
                "status": warning.get("status") if warning else "",
                "hazard_point": hp_id,
                "impact": warning.get("影响范围") if warning else "",
                "adoptable_count": sum(1 for s in in_scope if s.get("资格状态") == STATUS_CERTIFIED),
                "pending_count": sum(1 for s in in_scope if s.get("资格状态") == STATUS_PENDING),
                "withdrawn_count": sum(1 for s in in_scope if s.get("资格状态") == STATUS_WITHDRAWN),
            })
        return {"items": items, "total": len(items)}

    def list_materials(self, warning_no: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows("evidence_material")
        if warning_no:
            rows = [m for m in rows if str(m.get("预警编号")) == str(warning_no)]
        return sorted(rows, key=lambda m: int(m.get("id", 0)))

    def list_segments(self, warning_no: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows("evidence_segment")
        if warning_no:
            rows = [s for s in rows if str(s.get("预警编号")) == str(warning_no)]
        return sorted(rows, key=lambda s: int(s.get("id", 0)))

    def current_shift(self) -> dict[str, Any]:
        winner = self._shift_winner(CURRENT_SHIFT)
        return {
            "shift": CURRENT_SHIFT,
            "server_time": now_text(),
            "winner": winner,
            "winner_plan_no": (winner or {}).get("方案编号"),
        }

    # ── 领用记录 ────────────────────────────────────────────────────────────

    def create_requisition(self, payload: dict[str, Any]) -> dict[str, Any]:
        warning_no = str(payload.get("warning_no") or "").strip()
        commander = str(payload.get("commander") or "").strip()
        if not warning_no or not commander:
            return {"ok": False, "message": "缺少预警编号或领用指挥员"}
        with store.edit_domain(
            ["evidence_requisition", "evidence_segment",
             "evidence_verification_log", "early_warning"]
        ) as tx:
            warning = self._find_warning_in(tx["early_warning"], warning_no)
            if warning is None:
                return {"ok": False, "message": f"预警 {warning_no} 不存在"}
            seg_rows = tx["evidence_segment"]
            refs = payload.get("segment_refs") or []
            segments, missing = self._resolve_segments(seg_rows, refs)
            if missing:
                return {"ok": False, "message": f"分段不存在：{'、'.join(missing)}"}
            hp_id = str(warning.get("隐患点", ""))
            out_of_scope = [
                s for s in segments
                if str(s.get("预警编号")) != warning_no or str(s.get("隐患点")) != hp_id
            ]
            if out_of_scope:
                names = "、".join(
                    f"{s.get('分段编号')}（{s.get('隐患点')}）" for s in out_of_scope
                )
                return {
                    "ok": False,
                    "message": f"领用分段超出 {warning_no}/{hp_id} 范围，不能领用：{names}",
                }

            req_rows = tx["evidence_requisition"]
            req_prefix = f"LY-{warning_no.replace('-', '')}-"
            req_no = next_code(req_rows, "领用单号", req_prefix, width=2)
            req_id = next_id(req_rows)
            snapshot = [self._segment_snapshot(s) for s in segments]
            material_nos = sorted({s.get("所属材料") for s in segments if s.get("所属材料")})
            req = {
                "id": req_id,
                "status": "未兑现", "pending": True, "abnormal": False,
                "领用单号": req_no, "预警编号": warning_no, "隐患点": hp_id,
                "申请人": commander, "所属班次": CURRENT_SHIFT,
                "来源": str(payload.get("source") or "风险仪表板-预警详情页"),
                "关联方案": str(payload.get("plan_no") or ""),
                "材料编号": material_nos,
                "拟用分段": snapshot,
                "领用时间": now_text(), "状态": "已领用", "兑现状态": "未兑现",
                "兑现时间": "", "关联启动单号": "",
                "备注说明": str(payload.get("remark") or "指挥员从预警详情页核对可用材料后领用"),
            }
            req_rows.append(req)
            self._append_log(
                tx["evidence_verification_log"], warning_no,
                action="领用登记", target=req_no, operator=commander,
                detail=f"领用材料 {'、'.join(material_nos) or '—'}，选定分段 "
                f"{'、'.join(s.get('分段编号', '') for s in segments)}；领用尚未兑现",
                before="", after="已领用",
            )
            not_certified = [s for s in segments if s.get("资格状态") != STATUS_CERTIFIED]
            message = f"应急依据领用记录 {req_no} 已生成：{commander} 领用 {len(segments)} 段覆盖"
            if not_certified:
                message += "；注意：所选分段中 " + "、".join(
                    f"{s.get('分段编号')}（{s.get('资格状态')}）" for s in not_certified
                ) + " 当前非已核定，启动办理时将被核对拦截"
            return {"ok": True, "message": message, "entry": req}

    # ── 分段资格核验（核验席） ───────────────────────────────────────────────

    def verify_segment(
        self, segment_ref: str, action: str, operator: str, reason: str | None
    ) -> dict[str, Any]:
        target_status = VERIFY_ACTIONS.get(action)
        if target_status is None:
            return {"ok": False, "message": f"核验动作「{action}」不在可执行范围"}
        operator = (operator or "核验席").strip() or "核验席"
        with store.edit_domain(
            ["evidence_segment", "evidence_verification_log"]
        ) as tx:
            seg = self._find_segment(tx["evidence_segment"], segment_ref)
            if seg is None:
                return {"ok": False, "message": f"分段 {segment_ref} 不存在"}
            before = seg.get("资格状态", "")
            if before == target_status and action == "核验通过":
                return {
                    "ok": True,
                    "message": f"分段 {seg.get('分段编号')} 已是「{target_status}」状态，无需重复核验",
                    "entry": seg,
                }
            if before == target_status and action == "撤回资格":
                return {
                    "ok": True,
                    "message": f"分段 {seg.get('分段编号')} 已是「已撤回」状态，撤回记录保留",
                    "entry": seg,
                }
            detail = (reason or "").strip() or self._default_verify_reason(action, seg)
            seg["资格状态"] = target_status
            seg["status"] = target_status
            seg["pending"] = target_status not in (STATUS_CERTIFIED,)
            seg["abnormal"] = action == "撤回资格"
            seg["核验席"] = operator
            ts = now_text()
            if action == "核验通过":
                seg["核定时间"] = ts if not seg.get("核定时间") else seg.get("核定时间")
                if seg.get("撤回时间"):
                    seg["撤回原因"] = seg.get("撤回原因", "")
            else:
                seg["撤回时间"] = ts
                seg["撤回原因"] = detail
            self._append_log(
                tx["evidence_verification_log"], str(seg.get("预警编号", "")),
                action=action, target=str(seg.get("分段编号")), operator=operator,
                detail=detail, before=before, after=target_status,
            )
            verb = "撤回资格" if action == "撤回资格" else "核验通过"
            return {
                "ok": True,
                "message": f"核验席已{verb}分段 {seg.get('分段编号')}（{seg.get('便道名称')}·"
                f"{seg.get('分段名称')}）：{before} → {target_status}",
                "entry": seg,
            }

    def create_material(self, payload: dict[str, Any]) -> dict[str, Any]:
        """登记补报材料及其分段（新分段一律「待核」）。"""
        material_no = str(payload.get("material_no") or "").strip()
        warning_no = str(payload.get("warning_no") or "").strip()
        if not material_no or not warning_no:
            return {"ok": False, "message": "缺少材料编号或预警编号"}
        with store.edit_domain(
            ["evidence_material", "evidence_segment",
             "evidence_verification_log", "early_warning"]
        ) as tx:
            if any(m.get("材料编号") == material_no for m in tx["evidence_material"]):
                return {"ok": False, "message": f"材料编号 {material_no} 已存在"}
            warning = self._find_warning_in(tx["early_warning"], warning_no)
            if warning is None:
                return {"ok": False, "message": f"预警 {warning_no} 不存在"}
            hp_id = str(payload.get("hazard_point") or warning.get("隐患点", ""))
            material_id = next_id(tx["evidence_material"])
            material = {
                "id": material_id, "status": "补报待核", "pending": True, "abnormal": False,
                "材料编号": material_no,
                "材料名称": str(payload.get("material_name") or f"{material_no} 补报材料"),
                "材料类型": str(payload.get("material_type") or "补报材料"),
                "预警编号": warning_no, "隐患点": hp_id,
                "报送人": str(payload.get("sender") or "补报单位"),
                "报送时间": now_text(), "核验状态": "补报待核",
                "备注说明": str(payload.get("remark") or "补报材料，分段待核验"),
            }
            tx["evidence_material"].append(material)
            new_segments = []
            for item in payload.get("segments") or []:
                seg_id = next_id(tx["evidence_segment"])
                seg = {
                    "id": seg_id, "status": STATUS_PENDING, "pending": True, "abnormal": False,
                    "分段编号": str(item.get("segment_no") or f"{material_no}-S{seg_id}"),
                    "所属材料": material_no, "预警编号": warning_no, "隐患点": hp_id,
                    "便道名称": str(item.get("road_name") or ""),
                    "分段名称": str(item.get("segment_name") or ""),
                    "桩号范围": str(item.get("stake") or ""),
                    "长度": str(item.get("length") or ""),
                    "资格状态": STATUS_PENDING, "核定时间": "", "核验席": "",
                    "撤回时间": "", "撤回原因": "",
                    "资格依据": "补报件，尚待核验席复核",
                    "备注说明": str(item.get("remark") or "未经核定的补报路段，不得作为启动依据"),
                }
                tx["evidence_segment"].append(seg)
                new_segments.append(seg)
            self._append_log(
                tx["evidence_verification_log"], warning_no,
                action="补报登记", target=material_no,
                operator=material["报送人"],
                detail=f"登记补报材料 {material_no}，含 {len(new_segments)} 个待核分段",
                before="", after="补报待核",
            )
            return {
                "ok": True,
                "message": f"补报材料 {material_no} 已登记，{len(new_segments)} 个分段全部待核",
                "entry": material, "segments": new_segments,
            }

    # ── 指挥员提交方案申请（乙的另一份在办申请） ─────────────────────────────

    def create_application(self, payload: dict[str, Any]) -> dict[str, Any]:
        commander = str(payload.get("commander") or "").strip()
        warning_no = str(payload.get("warning_no") or "").strip()
        if not commander or not warning_no:
            return {"ok": False, "message": "缺少申请人或预警编号"}
        with store.edit_domain(
            ["emergency_plan", "evidence_requisition", "evidence_segment",
             "evidence_verification_log", "early_warning", "hazard_point"]
        ) as tx:
            warning = self._find_warning_in(tx["early_warning"], warning_no)
            if warning is None:
                return {"ok": False, "message": f"预警 {warning_no} 不存在"}
            hp_id = str(warning.get("隐患点", ""))
            hp = next((h for h in tx["hazard_point"] if h.get("隐患点编号") == hp_id), None)
            seg_rows = tx["evidence_segment"]
            refs = payload.get("segment_refs") or []
            segments, missing = self._resolve_segments(seg_rows, refs)
            if missing:
                return {"ok": False, "message": f"分段不存在：{'、'.join(missing)}"}
            out_of_scope = [
                s for s in segments
                if str(s.get("预警编号")) != warning_no or str(s.get("隐患点")) != hp_id
            ]
            if out_of_scope:
                return {
                    "ok": False,
                    "message": "申请分段超出本次预警范围，邻点同名路段不能作为证据："
                    + "、".join(f"{s.get('分段编号')}（{s.get('隐患点')}）" for s in out_of_scope),
                }

            plans = tx["emergency_plan"]
            plan_no = str(payload.get("plan_no") or "").strip() or next_code(
                plans, "方案编号", "EP-"
            )
            if any(p.get("方案编号") == plan_no for p in plans):
                return {"ok": False, "message": f"方案编号 {plan_no} 已存在"}
            plan_id = next_id(plans)
            shift = str(payload.get("shift") or CURRENT_SHIFT)
            response_level = str(payload.get("response_level") or "III级")
            snapshot = [self._segment_snapshot(s) for s in segments]
            road_desc = "、".join(
                dict.fromkeys(f"{s.get('便道名称')}·{s.get('分段名称')}" for s in segments)
            )
            plan = {
                "id": plan_id, "status": "编制中", "pending": True, "abnormal": False,
                "方案编号": plan_no,
                "方案名称": str(payload.get("plan_name") or f"{warning_no} 应急启用申请（{commander}）"),
                "关联隐患点": hp_id,
                "适用灾种": (hp or {}).get("灾害类型", "滑坡"),
                "响应级别": response_level,
                "指挥长": commander,
                "撤离路线": road_desc or str(payload.get("evacuation_route") or "按预警影响范围组织撤离"),
                "安置点": str(payload.get("settlement") or (hp or {}).get("地理位置", "辖区应急安置点") + "应急安置点"),
                "编制日期": now_text()[:10],
                "备注说明": str(payload.get("remark") or f"{commander} 提交的在办申请，拟用分段见依据快照"),
                "scenario": "EW-782预警依据演练",
                "预警编号": warning_no, "班次": shift,
                "启动状态": "未启动", "启动时间": "",
                "申请状态": "已提交-在办", "办理结果": "", "未启动原因": "",
                "领用记录": "", "关联启动单号": "",
                "拟用分段": [s.get("id") for s in segments],
                "申请分段": [s.get("id") for s in segments],
                "申请分段快照": snapshot,
                "采用材料": [], "采用分段快照": [],
                "申请时间": now_text(),
            }
            plans.append(plan)

            # 申请同时生成一条应急依据领用记录，供工作台启动办理核对。
            req_rows = tx["evidence_requisition"]
            req_prefix = f"LY-{warning_no.replace('-', '')}-"
            req_no = next_code(req_rows, "领用单号", req_prefix, width=2)
            req = {
                "id": next_id(req_rows), "status": "已领用", "pending": True, "abnormal": False,
                "领用单号": req_no, "预警编号": warning_no, "隐患点": hp_id,
                "申请人": commander, "所属班次": shift,
                "来源": "应急方案工作台-申请提交", "关联方案": plan_no,
                "材料编号": sorted({s.get("所属材料") for s in segments if s.get("所属材料")}),
                "拟用分段": snapshot,
                "领用时间": now_text(), "状态": "已领用", "兑现状态": "未兑现",
                "兑现时间": "", "关联启动单号": "",
                "备注说明": f"随方案申请 {plan_no} 生成的依据领用记录",
            }
            req_rows.append(req)
            plan["领用记录"] = req_no

            self._append_log(
                tx["evidence_verification_log"], warning_no,
                action="方案申请提交", target=plan_no, operator=commander,
                detail=f"提交另一份方案申请 {plan_no}，拟用 "
                f"{'、'.join(s.get('分段编号', '') for s in segments)}（当前资格："
                f"{'、'.join(s.get('资格状态', '') for s in segments)}）；班次 {shift}",
                before="", after="已提交-在办",
            )
            return {
                "ok": True,
                "message": f"申请 {plan_no}（{commander}）已提交，关联领用记录 {req_no}，"
                f"拟用 {len(segments)} 段覆盖；本班尚未启动方案",
                "entry": plan, "requisition": req,
            }

    # ── 应急方案工作台：启动办理（核对领用记录 + 分段资格 + 班次唯一性） ──────

    def launch_plan(self, plan_ref: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = payload or {}
        with store.edit_domain([
            "emergency_plan", "evidence_requisition", "evidence_segment",
            "evidence_material", "plan_launch_record", "evidence_verification_log",
        ]) as tx:
            plans = tx["emergency_plan"]
            plan = self._find_plan(plans, str(plan_ref))
            if plan is None:
                return {"ok": False, "message": f"方案 {plan_ref} 不存在"}

            plan_no = str(plan.get("方案编号") or plan.get("id"))
            warning_no = str(plan.get("预警编号", ""))
            shift = str(payload.get("shift") or plan.get("班次") or CURRENT_SHIFT)
            commander = str(payload.get("commander") or plan.get("指挥长") or "")

            # 幂等：已启动方案直接回传冻结记录，不重复办理、不替换快照。
            if plan.get("启动状态") == "已启动":
                launch = self._find_launch(tx["plan_launch_record"], plan_no)
                return {
                    "ok": True,
                    "message": f"方案 {plan_no} 已于 {plan.get('启动时间')} 启动，"
                    "实际采用材料与覆盖已冻结，不重复办理",
                    "entry": plan, "launch": launch, "idempotent": True,
                }

            launches = tx["plan_launch_record"]
            logs = tx["evidence_verification_log"]

            # 1) 核对应急依据领用记录。
            req = self._find_requisition_for_plan(tx["evidence_requisition"], plan, payload)
            if req is None:
                attempt = self._record_attempt(
                    launches, plan, shift, commander, FAIL_NO_REQUISITION,
                    "未找到该方案对应的应急依据领用记录，无法核对分段资格",
                )
                self._mark_plan_outcome(
                    plan, FAIL_NO_REQUISITION, attempt["说明"], attempt["启动时间"]
                )
                self._append_log(logs, warning_no, "启动核对未通过", plan_no, commander,
                                 attempt["说明"], "在办", FAIL_NO_REQUISITION)
                return {"ok": False, "message": attempt["说明"], "entry": plan, "attempt": attempt}

            # 2) 确定本次实际采用的分段：显式选择严格核对；未显式选择时按领用/申请
            #    快照与当前资格做 reconcile，合格段采用、不合格段留痕排除。
            seg_rows = tx["evidence_segment"]
            explicit_refs = payload.get("segment_refs")
            strict = explicit_refs is not None
            if strict:
                refs = list(explicit_refs or [])
                intended_segments, missing = self._resolve_segments(seg_rows, refs)
                if missing:
                    reason = f"启动选择的分段不存在：{'、'.join(missing)}"
                    attempt = self._record_attempt(launches, plan, shift, commander,
                                                   FAIL_BASIS, reason)
                    self._mark_plan_outcome(plan, FAIL_BASIS, reason, attempt["启动时间"])
                    return {"ok": False, "message": reason, "entry": plan, "attempt": attempt}
            else:
                snapshot_items = (
                    plan.get("申请分段快照")
                    or plan.get("拟用分段")
                    or plan.get("申请分段")
                    or req.get("拟用分段")
                    or []
                )
                refs = []
                for item in snapshot_items:
                    if isinstance(item, dict):
                        refs.append(item.get("segment_id") or item.get("分段编号"))
                    else:
                        refs.append(item)
                intended_segments, missing = self._resolve_segments(seg_rows, refs)
                if missing:
                    reason = f"领用/申请快照中的分段已不存在：{'、'.join(missing)}"
                    attempt = self._record_attempt(launches, plan, shift, commander,
                                                   FAIL_BASIS, reason)
                    self._mark_plan_outcome(plan, FAIL_BASIS, reason, attempt["启动时间"])
                    return {"ok": False, "message": reason, "entry": plan, "attempt": attempt}

            checks = [self._segment_check(seg, plan) for seg in intended_segments]
            blocked = [c for c in checks if not c["usable"]]
            adopted = [c["segment"] for c in checks if c["usable"]]

            if strict and blocked:
                reasons = "；".join(c["reason"] for c in blocked)
                reason = f"分段资格核对未通过，已撤回/待核/越界路段不得作为启动依据：{reasons}"
                attempt = self._record_attempt(launches, plan, shift, commander,
                                               FAIL_BASIS, reason, blocked=blocked)
                self._mark_plan_outcome(plan, FAIL_BASIS, reason, attempt["启动时间"])
                self._append_log(logs, warning_no, "启动核对未通过", plan_no, commander,
                                 reason, "在办", FAIL_BASIS)
                return {"ok": False, "message": reason, "entry": plan, "attempt": attempt}

            excluded_snapshots = []
            for check in blocked:
                seg = check["segment"]
                snap = self._segment_snapshot(seg)
                snap["未采用原因"] = check["reason"]
                excluded_snapshots.append(snap)
            for ref in missing:
                excluded_snapshots.append({
                    "分段编号": str(ref), "未采用原因": "分段记录不存在",
                })

            if not adopted:
                reason = "领用范围内没有任何「已核定」且属于本次预警隐患点的分段，不能启动方案"
                attempt = self._record_attempt(launches, plan, shift, commander,
                                               FAIL_BASIS, reason, excluded=excluded_snapshots)
                self._mark_plan_outcome(plan, FAIL_BASIS, reason, attempt["启动时间"])
                self._append_log(logs, warning_no, "启动核对未通过", plan_no, commander,
                                 reason, "在办", FAIL_BASIS)
                return {"ok": False, "message": reason, "entry": plan, "attempt": attempt}

            # 3) 本班唯一方案闸门（写锁内判定，串行化并发启动）。
            winner = self._shift_winner_in(launches, plans, shift, exclude_plan_no=plan_no)
            if winner is not None:
                winner_no = winner.get("方案编号") or winner.get("启动单号")
                winner_cmd = winner.get("指挥员", "")
                winner_time = winner.get("启动时间", "")
                reason = (
                    f"本班（{shift}）只能派一份方案：{winner_no}（{winner_cmd}，"
                    f"{winner_time}）已先启动并冻结采用记录；本申请 {plan_no} 不再启动。"
                )
                attempt = self._record_attempt(
                    launches, plan, shift, commander, FAIL_SHIFT_UNIQUE, reason,
                    adopted=adopted, excluded=excluded_snapshots, winner=winner,
                )
                self._mark_plan_outcome(plan, FAIL_SHIFT_UNIQUE, reason, attempt["启动时间"])
                self._append_log(logs, warning_no, "启动被拒", plan_no, commander,
                                 reason, "在办", FAIL_SHIFT_UNIQUE)
                return {"ok": False, "message": reason, "entry": plan, "attempt": attempt}

            # 4) 核对通过且本班尚无启动方案：保存实际采用材料与不可变快照。
            ts = now_text()
            adopted_snapshots = []
            material_nos: list[str] = []
            for seg in adopted:
                snap = self._segment_snapshot(seg)
                snap["采用时资格状态"] = STATUS_CERTIFIED
                snap["采用时间"] = ts
                adopted_snapshots.append(snap)
                if seg.get("所属材料") and seg["所属材料"] not in material_nos:
                    material_nos.append(seg["所属材料"])
            materials = [
                {
                    "材料编号": m.get("材料编号"),
                    "材料名称": m.get("材料名称"),
                    "材料类型": m.get("材料类型"),
                    "报送人": m.get("报送人"),
                }
                for m in tx["evidence_material"]
                if m.get("材料编号") in material_nos
            ]
            launch_no = f"LAUNCH-{plan_no.replace('-', '')}"
            launch = {
                "id": next_id(launches),
                "status": "已启动", "pending": False, "abnormal": False,
                "启动单号": launch_no, "方案编号": plan_no, "方案id": plan.get("id"),
                "预警编号": warning_no, "隐患点": plan.get("关联隐患点"),
                "指挥员": commander, "班次": shift, "启动时间": ts, "结果": "已启动",
                "领用单号": req.get("领用单号"), "采用材料": material_nos,
                "采用材料明细": materials,
                "采用分段": adopted_snapshots,
                "未采用分段": excluded_snapshots,
                "本班唯一": True, "不可变快照": True,
                "说明": "启动办理核对领用记录与分段资格后保存的实际采用材料；"
                "后续核验通过或资格撤回均不替换本快照",
            }
            launches.append(launch)

            plan["启动状态"] = "已启动"
            plan["启动时间"] = ts
            plan["申请状态"] = "已启动"
            plan["办理结果"] = "已启动"
            plan["未启动原因"] = ""
            plan["最近办理时间"] = ts
            plan["status"] = "已发布"
            plan["pending"] = False
            plan["abnormal"] = False
            plan["关联启动单号"] = launch_no
            plan["领用记录"] = req.get("领用单号")
            plan["采用材料"] = material_nos
            plan["采用分段快照"] = adopted_snapshots
            if excluded_snapshots:
                plan["范围核对说明"] = (
                    "原拟范围中 "
                    + "、".join(s.get("分段编号", "") for s in excluded_snapshots)
                    + " 因资格/范围不符未纳入本次采用，详见启动记录"
                )

            req["兑现状态"] = "已兑现"
            req["状态"] = "已兑现"
            req["status"] = "已兑现"
            req["pending"] = False
            req["兑现时间"] = ts
            req["关联启动单号"] = launch_no

            self._append_log(
                logs, warning_no, "方案启动", plan_no, commander,
                f"启动 {plan_no}：核对领用单 {req.get('领用单号')}，实际采用 "
                f"{len(adopted_snapshots)} 段已核定覆盖（{'、'.join(material_nos)}）"
                + (f"；排除 {len(excluded_snapshots)} 段不符范围" if excluded_snapshots else "")
                + "；采用快照已冻结",
                "在办", "已启动",
            )
            message = (
                f"方案 {plan_no} 已在{shift}启动，为本班唯一已启动方案；"
                f"实际采用 {len(adopted_snapshots)} 段已核定覆盖"
                f"（{'、'.join(s.get('分段编号', '') for s in adopted_snapshots)}），"
                "材料与范围已随方案冻结"
            )
            if excluded_snapshots:
                message += f"；原拟 {len(excluded_snapshots)} 段因撤回/待核/越界未采用并留痕"
            return {"ok": True, "message": message, "entry": plan, "launch": launch}

    # ── 回查 ─────────────────────────────────────────────────────────────────

    def list_applications(self) -> list[dict[str, Any]]:
        return [self.application_view(p) for p in store.rows("emergency_plan")
                if p.get("scenario") == "EW-782预警依据演练"]

    def get_application(self, plan_ref: str) -> dict[str, Any] | None:
        plan = self._find_plan(store.rows("emergency_plan"), str(plan_ref))
        if plan is None or plan.get("scenario") != "EW-782预警依据演练":
            return None
        return self.application_view(plan)

    def application_view(self, plan: dict[str, Any]) -> dict[str, Any]:
        req = self._find_requisition_for_plan(
            store.rows("evidence_requisition"), plan, {}
        )
        segments = store.rows("evidence_segment")
        snapshot_items = (
            plan.get("申请分段快照")
            or [{"segment_id": sid} for sid in (plan.get("申请分段") or plan.get("拟用分段") or [])]
        )
        checks = []
        for item in snapshot_items:
            ref = item.get("segment_id") or item.get("分段编号") if isinstance(item, dict) else item
            seg = self._find_segment(segments, str(ref)) if ref is not None else None
            if seg is None:
                checks.append({"ref": ref, "found": False, "usable": False,
                               "reason": "分段记录不存在"})
            else:
                check = self._segment_check(seg, plan)
                checks.append({
                    "ref": seg.get("分段编号"), "segment_id": seg.get("id"),
                    "found": True, "usable": check["usable"], "reasons": check["reasons"],
                    "reason": check["reason"],
                    "资格状态": seg.get("资格状态"), "便道名称": seg.get("便道名称"),
                    "分段名称": seg.get("分段名称"), "隐患点": seg.get("隐患点"),
                    "所属材料": seg.get("所属材料"),
                })
        attempts = [
            l for l in store.rows("plan_launch_record")
            if str(l.get("方案编号")) == str(plan.get("方案编号"))
        ]
        attempts = sorted(attempts, key=lambda l: int(l.get("id", 0)))
        winner = self._shift_winner(str(plan.get("班次") or CURRENT_SHIFT))
        return {
            **plan,
            "requisition": req,
            "segment_checks": checks,
            "attempts": attempts,
            "latest_attempt": attempts[-1] if attempts else None,
            "shift_winner": winner,
        }

    def reset_scenario(self) -> dict[str, Any]:
        store.reset_to_seed()
        return {"ok": True, "message": "演练场景已重置为初始数据：EW-782 / EV-83 两段 / "
                                      "EV-84 待核补报 / HP-73109 同名邻点 / EP-613 上一班冻结覆盖 / "
                                      "甲领用未兑现的 EP-614"}

    # ── 内部工具 ──────────────────────────────────────────────────────────────

    def _find_warning(self, warning_no: str) -> dict[str, Any] | None:
        return self._find_warning_in(store.rows("early_warning"), warning_no)

    @staticmethod
    def _find_warning_in(rows: list[dict[str, Any]], warning_no: str) -> dict[str, Any] | None:
        return next((w for w in rows if str(w.get("预警编号", "")) == str(warning_no)), None)

    @staticmethod
    def _find_plan(rows: list[dict[str, Any]], ref: str) -> dict[str, Any] | None:
        return next(
            (p for p in rows
             if str(p.get("方案编号", "")) == str(ref) or str(p.get("id", "")) == str(ref)),
            None,
        )

    @staticmethod
    def _find_segment(rows: list[dict[str, Any]], ref: str) -> dict[str, Any] | None:
        ref_s = str(ref)
        return next(
            (s for s in rows
             if str(s.get("分段编号", "")) == ref_s or str(s.get("id", "")) == ref_s),
            None,
        )

    def _resolve_segments(
        self, rows: list[dict[str, Any]], refs: list[Any]
    ) -> tuple[list[dict[str, Any]], list[str]]:
        segments: list[dict[str, Any]] = []
        missing: list[str] = []
        for ref in refs:
            seg = self._find_segment(rows, str(ref))
            if seg is None:
                missing.append(str(ref))
            elif seg not in segments:
                segments.append(seg)
        return segments, missing

    @staticmethod
    def _find_launch(rows: list[dict[str, Any]], plan_no: str) -> dict[str, Any] | None:
        return next((l for l in rows if str(l.get("方案编号")) == str(plan_no)
                     and l.get("结果") == "已启动"), None)

    @staticmethod
    def _find_requisition_for_plan(
        req_rows: list[dict[str, Any]], plan: dict[str, Any], payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        req_no = payload.get("requisition_no") or plan.get("领用记录")
        if req_no:
            req = next((r for r in req_rows if r.get("领用单号") == req_no), None)
            if req:
                return req
        plan_no = str(plan.get("方案编号", ""))
        linked = [r for r in req_rows if str(r.get("关联方案", "")) == plan_no]
        if linked:
            return sorted(linked, key=lambda r: int(r.get("id", 0)))[-1]
        warning_no = str(plan.get("预警编号", ""))
        commander = str(plan.get("指挥长", ""))
        same = [
            r for r in req_rows
            if str(r.get("预警编号", "")) == warning_no and str(r.get("申请人", "")) == commander
        ]
        return sorted(same, key=lambda r: int(r.get("id", 0)))[-1] if same else None

    @staticmethod
    def _shift_winner(shift: str) -> dict[str, Any] | None:
        for launch in sorted(store.rows("plan_launch_record"), key=lambda l: int(l.get("id", 0))):
            if launch.get("结果") == "已启动" and launch.get("班次") == shift:
                return launch
        for plan in store.rows("emergency_plan"):
            if plan.get("启动状态") == "已启动" and plan.get("班次") == shift:
                return {
                    "方案编号": plan.get("方案编号"), "指挥员": plan.get("指挥长"),
                    "启动时间": plan.get("启动时间"), "班次": shift, "结果": "已启动",
                }
        return None

    @staticmethod
    def _shift_winner_in(
        launch_rows: list[dict[str, Any]], plan_rows: list[dict[str, Any]],
        shift: str, exclude_plan_no: str,
    ) -> dict[str, Any] | None:
        for launch in sorted(launch_rows, key=lambda l: int(l.get("id", 0))):
            if (launch.get("结果") == "已启动" and launch.get("班次") == shift
                    and str(launch.get("方案编号")) != str(exclude_plan_no)):
                return launch
        for plan in plan_rows:
            if (plan.get("启动状态") == "已启动" and plan.get("班次") == shift
                    and str(plan.get("方案编号")) != str(exclude_plan_no)):
                return {
                    "方案编号": plan.get("方案编号"), "指挥员": plan.get("指挥长"),
                    "启动时间": plan.get("启动时间"), "班次": shift, "结果": "已启动",
                }
        return None

    @staticmethod
    def _segment_check(seg: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
        label = f"{seg.get('分段编号')}（{seg.get('便道名称')}·{seg.get('分段名称')}）"
        reasons: list[str] = []
        if str(seg.get("预警编号", "")) != str(plan.get("预警编号", "")):
            reasons.append(
                f"分段 {label} 所属预警 {seg.get('预警编号')} 与方案预警 "
                f"{plan.get('预警编号')} 不一致"
            )
        if str(seg.get("隐患点", "")) != str(plan.get("关联隐患点", "")):
            reasons.append(
                f"分段 {label} 属于隐患点 {seg.get('隐患点')}，不属于本次预警隐患点 "
                f"{plan.get('关联隐患点')}（邻点同名便道不得充当证据）"
            )
        if seg.get("资格状态") != STATUS_CERTIFIED:
            reasons.append(
                f"分段 {label} 当前资格为「{seg.get('资格状态')}」，仅「已核定」可作启动依据"
            )
        return {"segment": seg, "usable": not reasons, "reasons": reasons,
                "reason": "；".join(reasons)}

    @staticmethod
    def _segment_snapshot(seg: dict[str, Any]) -> dict[str, Any]:
        return {
            "segment_id": seg.get("id"),
            "分段编号": seg.get("分段编号"),
            "所属材料": seg.get("所属材料"),
            "便道名称": seg.get("便道名称"),
            "分段名称": seg.get("分段名称"),
            "桩号范围": seg.get("桩号范围"),
            "长度": seg.get("长度"),
            "资格状态": seg.get("资格状态"),
        }

    @staticmethod
    def _hazard_location(hp_no: Any) -> str:
        hp = next(
            (h for h in store.rows("hazard_point") if h.get("隐患点编号") == hp_no), None
        )
        return str((hp or {}).get("地理位置", "其他隐患点"))

    @staticmethod
    def _default_verify_reason(action: str, seg: dict[str, Any]) -> str:
        if action == "撤回资格":
            return (
                f"经 {seg.get('所属材料')} 补报复核，{seg.get('分段编号')} "
                f"{seg.get('分段名称')} 资格不予保留，撤回核定，不得作为启动依据"
            )
        return f"核验席复核通过，{seg.get('分段编号')} 恢复/确认「已核定」资格"

    def _append_log(
        self, log_rows: list[dict[str, Any]], warning_no: str,
        action: str, target: str, operator: str, detail: str,
        before: str, after: str,
    ) -> dict[str, Any]:
        log = {
            "id": next_id(log_rows),
            "时间": now_text(), "预警编号": warning_no,
            "动作": action, "对象": target, "操作人": operator or "核验席",
            "前状态": before, "后状态": after, "说明": detail,
        }
        log_rows.append(log)
        return log

    def _record_attempt(
        self, launch_rows: list[dict[str, Any]], plan: dict[str, Any], shift: str,
        commander: str, result_code: str, reason: str, *,
        adopted: list[dict[str, Any]] | None = None,
        blocked: list[dict[str, Any]] | None = None,
        excluded: list[dict[str, Any]] | None = None,
        winner: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ts = now_text()
        plan_no = str(plan.get("方案编号") or plan.get("id"))
        plan_code = plan_no.replace("-", "")
        attempt_id = next_id(launch_rows)
        blocked_snapshots = []
        for check in blocked or []:
            seg = check["segment"]
            snap = self._segment_snapshot(seg)
            snap["未采用原因"] = check["reason"]
            blocked_snapshots.append(snap)
        attempt = {
            "id": attempt_id,
            "status": result_code, "pending": True, "abnormal": result_code != FAIL_SHIFT_UNIQUE,
            "启动单号": f"ATTEMPT-{plan_code}-{attempt_id}",
            "方案编号": plan_no, "方案id": plan.get("id"),
            "预警编号": plan.get("预警编号", ""), "隐患点": plan.get("关联隐患点"),
            "指挥员": commander or plan.get("指挥长", ""), "班次": shift,
            "启动时间": ts, "结果": result_code, "说明": reason,
            "领用单号": plan.get("领用记录", ""),
            "采用材料": [s.get("所属材料") for s in (adopted or []) if s.get("所属材料")],
            "采用分段": [self._segment_snapshot(s) for s in (adopted or [])],
            "未采用分段": excluded if excluded is not None else blocked_snapshots,
            "本班唯一": False, "不可变快照": False,
            "先启动方案": (winner or {}).get("方案编号") if winner else "",
        }
        launch_rows.append(attempt)
        return attempt

    @staticmethod
    def _mark_plan_outcome(plan: dict[str, Any], code: str, reason: str, ts: str) -> None:
        plan["启动状态"] = "未启动"
        plan["申请状态"] = "办理未通过" if code != FAIL_SHIFT_UNIQUE else "已被班次唯一方案拦截"
        plan["办理结果"] = code
        plan["未启动原因"] = reason
        plan["最近办理时间"] = ts


evidence_service = EvidenceBasisService()
