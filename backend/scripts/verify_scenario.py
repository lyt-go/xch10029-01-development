#!/usr/bin/env python3
"""EW-782 预警依据场景的端到端核对脚本（纯标准库，黑盒 HTTP）。

用法：
    python3 scripts/verify_scenario.py [BASE_URL]

脚本会先调用 /api/evidence-basis/reset 恢复种子，然后按任务书的编排
跑两条竞速顺序，并校验：
  1. 依据视图四类划分（可采用 / 待核 / 已撤回 / 邻点同名排除）；
  2. 甲的领用记录保留 EV-83 两段原始选择且未兑现；
  3. 核验席撤回 EV83-01 后仅 EV83-02 可采用，EV-84 补报始终待核；
  4. 邻点 HP-73109 同名段 EV85-01 不能进入本次申请/启动；
  5. 乙用仍有效段提交 EP-615；
  6. 本班唯一启动闸门：先启动者保存实际采用快照，另一份留下可回查的原因；
  7. 稍后核验通过不替换已启动方案（EP-613 上一班两段覆盖与本班快照均冻结）；
  8. 通用资源路由与风险仪表板仍正常。
结束时再次 reset，把库恢复到初始演练状态。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")

PASS = 0
FAIL = 0
FAILURES: list[str] = []


def call(method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
    url = f"{BASE}{path}"
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                  headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except Exception:
            return exc.code, {"ok": False, "message": f"HTTP {exc.code}"}


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name} :: {detail}")
        print(f"  ❌ {name} -- {detail}")


def refs(rows: list[dict], key: str = "分段编号") -> set[str]:
    return {str(r.get(key)) for r in rows}


def reset() -> None:
    status, body = call("POST", "/api/evidence-basis/reset", {})
    assert status == 200 and body.get("ok"), f"reset failed: {status} {body}"
    print(f"↺ 场景已重置：{body.get('message')}")


def basis(warning: str = "EW-782") -> dict:
    status, body = call("GET", f"/api/evidence-basis/warnings/{warning}/basis")
    assert status == 200, f"basis failed: {status} {body}"
    return body


def verify_segment(ref: str, action: str, reason: str) -> dict:
    status, body = call("POST", f"/api/evidence-basis/segments/{ref}/verify",
                        {"action": action, "operator": "核验席", "reason": reason})
    assert status == 200, f"verify {ref} failed: {status} {body}"
    return body


def submit_application(commander: str, segment_refs: list[str], **extra) -> dict:
    status, body = call("POST", "/api/evidence-basis/applications",
                       {"commander": commander, "warning_no": "EW-782",
                        "segment_refs": segment_refs, **extra})
    assert status == 200, f"application failed: {status} {body}"
    return body


def launch(plan_no: str, payload: dict | None = None) -> dict:
    status, body = call("POST", f"/api/evidence-basis/plans/{plan_no}/launch", payload or {})
    assert status == 200, f"launch {plan_no} http failed: {status} {body}"
    return body


def application(plan_no: str) -> dict:
    status, body = call("GET", f"/api/evidence-basis/applications/{plan_no}")
    assert status == 200, f"get application {plan_no} failed: {status} {body}"
    return body


def story_opening() -> dict:
    """重置后校验初始叙事状态。"""
    print("\n── 初始状态：甲已领用未兑现，EV-83 两段在证，EV-84 待核，邻点同名 ──")
    reset()
    b = basis()
    check("预警 EW-782 属于 HP-73108", b["warning"]["隐患点"] == "HP-73108",
          str(b["warning"].get("隐患点")))
    cat = b["categories"]
    check("本次可采用覆盖 = EV83-01+EV83-02 两段",
          refs(cat["adoptable"]) == {"EV83-01", "EV83-02"}, str(refs(cat["adoptable"])))
    check("待核区域 = EV-84 两个补报段",
          refs(cat["pending"]) == {"EV84-01", "EV84-02"}, str(refs(cat["pending"])))
    check("初始无已撤回路段", refs(cat["withdrawn"]) == set(), str(refs(cat["withdrawn"])))
    excl = cat["scope_excluded"]
    check("邻点同名段 EV85-01 被排除", refs(excl) == {"EV85-01"}, str(refs(excl)))
    check("排除段属于邻点 HP-73109 且同名",
          excl and excl[0]["隐患点"] == "HP-73109"
          and excl[0]["便道名称"] == "红岩沟临时便道",
          json.dumps(excl, ensure_ascii=False)[:300])
    req_a = next((r for r in b["requisitions"] if r["领用单号"] == "LY-EW782-01"), None)
    check("甲的领用记录 LY-EW782-01 存在且未兑现",
          req_a is not None and req_a["申请人"] == "指挥员甲"
          and req_a["兑现状态"] == "未兑现" and req_a["关联方案"] == "EP-614",
          json.dumps(req_a, ensure_ascii=False)[:300])
    check("甲领用快照保留 EV-83 两段原始选择",
          req_a and refs(req_a["拟用分段"]) == {"EV83-01", "EV83-02"},
          json.dumps(req_a and req_a["拟用分段"], ensure_ascii=False))
    ep613 = next((l for l in b["launches"] if l["方案编号"] == "EP-613"), None)
    check("上一班 EP-613 已冻结两段覆盖",
          ep613 and ep613["结果"] == "已启动"
          and refs(ep613["采用分段"]) == {"EV83-01", "EV83-02"}
          and all(s["采用时资格状态"] == "已核定" for s in ep613["采用分段"]),
          json.dumps(ep613 and ep613["采用分段"], ensure_ascii=False)[:300])
    check("本班初始无已启动方案", b["current_shift_launch"] is None,
          str(b["current_shift_launch"]))

    print("\n── 越界防护：邻点 HP-73109 同名段不能提交为 EW-782 申请 ──")
    r = submit_application("指挥员乙", ["EV85-01"], plan_name="邻点同名便道试探")
    check("邻点段申请被拒绝且说明范围原因",
          r.get("ok") is False and "范围" in r.get("message", "") and "HP-73109" in r["message"],
          str(r))
    return b


def story_withdraw_and_b() -> None:
    print("\n── EV-84 补报后核验席撤回 EV83-01 资格，EV83-02 仍已证 ──")
    r = verify_segment("EV83-01", "撤回资格",
                       "EV-84 补报复核发现上段通行条件不满足，撤回该段便道资格")
    check("撤回动作成功", r.get("ok") is True and r["entry"]["资格状态"] == "已撤回", str(r))
    r2 = verify_segment("EV83-01", "撤回资格", "重复撤回")
    check("重复撤回幂等保留", r2.get("ok") is True, str(r2))
    b = basis()
    check("视图已撤回分类含 EV83-01", refs(b["categories"]["withdrawn"]) == {"EV83-01"},
          str(refs(b["categories"]["withdrawn"])))
    check("撤回后可采用仅剩 EV83-02（另一段已证）",
          refs(b["categories"]["adoptable"]) == {"EV83-02"},
          str(refs(b["categories"]["adoptable"])))
    check("EV-84 补报段仍为待核、不得采用",
          refs(b["categories"]["pending"]) == {"EV84-01", "EV84-02"}, "")
    wlog = [l for l in b["verification_logs"] if l["动作"] == "撤回资格"]
    check("核验审计流保留撤回事件与原因",
          len(wlog) == 1 and wlog[0]["对象"] == "EV83-01" and "EV-84" in wlog[0]["说明"],
          json.dumps(wlog, ensure_ascii=False))

    print("\n── 指挥员乙先提交另一份申请，使用仍有证据的同一段 EV83-02 ──")
    r = submit_application("指挥员乙", ["EV83-02"],
                          plan_name="红岩沟下段便道启用申请（指挥员乙）")
    check("乙申请提交成功", r.get("ok") is True, str(r))
    check("乙的方案编号自动为 EP-615", r.get("entry", {}).get("方案编号") == "EP-615",
          str(r.get("entry")))
    app_b = application("EP-615")
    check("EP-615 关联领用记录且分段核对可用",
          app_b.get("requisition") is not None
          and len(app_b["segment_checks"]) == 1
          and app_b["segment_checks"][0]["usable"] is True
          and app_b["segment_checks"][0]["ref"] == "EV83-02",
          json.dumps(app_b.get("segment_checks"), ensure_ascii=False))


def race_a_first() -> None:
    print("\n── 竞速顺序一：恢复甲，EP-614 先启动（默认按当前资格 reconcile） ──")
    r = launch("EP-614", {})
    check("EP-614 启动成功", r.get("ok") is True, str(r))
    check("EP-614 实际只采用仍有效的 EV83-02（撤回段被排除留痕）",
          r.get("launch") and refs(r["launch"]["采用分段"]) == {"EV83-02"}
          and len(r["launch"]["未采用分段"]) == 1
          and r["launch"]["未采用分段"][0]["分段编号"] == "EV83-01",
          json.dumps(r.get("launch", {}).get("采用分段"), ensure_ascii=False))
    check("EP-614 方案记录为已启动并冻结快照",
          r.get("entry", {}).get("启动状态") == "已启动"
          and refs(r["entry"].get("采用分段快照", [])) == {"EV83-02"},
          str(r.get("entry")))
    b = basis()
    req_a = next(r for r in b["requisitions"] if r["领用单号"] == "LY-EW782-01")
    check("甲的领用单随 EP-614 兑现", req_a["兑现状态"] == "已兑现"
          and req_a["关联启动单号"] == "LAUNCH-EP614", str(req_a))
    check("本班唯一启动方案 = EP-614", b["summary"]["current_shift_winner"] == "EP-614",
          str(b["summary"]))

    print("\n── 乙的 EP-615 随后启动被班次唯一闸门拦截，原因可回查 ──")
    r = launch("EP-615", {"segment_refs": ["EV83-02"]})
    check("EP-615 启动被拒", r.get("ok") is False, str(r))
    check("拒绝原因为本班唯一方案且点名 EP-614",
          "本班" in r.get("message", "") and "EP-614" in r.get("message", "")
          and "只能派一份方案" in r["message"], r.get("message", ""))
    app_b = application("EP-615")
    check("EP-615 办理结果留痕为班次唯一拦截",
          app_b["办理结果"] == "未启动-本班唯一方案"
          and "EP-614" in app_b["未启动原因"]
          and app_b["latest_attempt"]["结果"] == "未启动-本班唯一方案",
          json.dumps({k: app_b.get(k) for k in ("办理结果", "未启动原因")}, ensure_ascii=False))

    print("\n── 稍后核验通过也不能替换先前记录 ──")
    verify_segment("EV83-01", "核验通过", "复核补充材料后恢复上段资格")
    verify_segment("EV84-01", "核验通过", "EV-84 补报段复核通过")
    app_a = application("EP-614")
    check("EP-614 冻结快照仍只有启动时实际采用的 EV83-02",
          refs(app_a.get("采用分段快照", [])) == {"EV83-02"},
          json.dumps(app_a.get("采用分段快照"), ensure_ascii=False))
    ep613 = application("EP-613")
    check("上一班 EP-613 原覆盖仍是两段（EV83-01 撤回/恢复均不改写）",
          refs(ep613.get("采用分段快照", [])) == {"EV83-01", "EV83-02"},
          json.dumps(ep613.get("采用分段快照"), ensure_ascii=False))


def race_b_first_and_reopen() -> None:
    print("\n── 竞速顺序二（重置后）：乙先启动，甲先撞资格闸门再撞班次闸门 ──")
    story_opening()
    story_withdraw_and_b()

    print("\n── 甲带原始两段（含已撤回 EV83-01）显式启动 → 资格闸门拦截 ──")
    r = launch("EP-614", {"segment_refs": ["EV83-01", "EV83-02"]})
    check("含撤回段的启动被拒绝", r.get("ok") is False, str(r))
    check("拦截原因点名撤回资格与 EV83-01",
          "撤回" in r.get("message", "") and "EV83-01" in r["message"], r.get("message", ""))
    app_a = application("EP-614")
    check("EP-614 留下依据核对不通过的办理结果",
          app_a["办理结果"] == "未启动-依据核对不通过", str(app_a.get("办理结果")))

    print("\n── 乙用有效段显式启动 EP-615 → 本班先启动成功 ──")
    r = launch("EP-615", {"segment_refs": ["EV83-02"]})
    check("EP-615 启动成功", r.get("ok") is True, str(r))
    check("EP-615 实际采用 EV83-02 并冻结",
          refs(r.get("launch", {}).get("采用分段", [])) == {"EV83-02"}, str(r.get("launch")))
    check("本班唯一 = EP-615",
          call("GET", "/api/evidence-basis/shift/current")[1].get("winner_plan_no") == "EP-615",
          "")

    print("\n── 甲改为只用仍有效段恢复启动 → 班次唯一闸门拦截，两次结果均可回查 ──")
    r = launch("EP-614", {"segment_refs": ["EV83-02"]})
    check("EP-614 第二次启动被班次闸门拒绝", r.get("ok") is False
          and r.get("attempt", {}).get("结果") == "未启动-本班唯一方案", str(r))
    app_a = application("EP-614")
    results = [a["结果"] for a in app_a["attempts"]]
    check("EP-614 可回查两次办理：资格不通过 + 班次唯一拦截",
          "未启动-依据核对不通过" in results and "未启动-本班唯一方案" in results,
          str(results))
    check("EP-614 最终原因点名先启动的 EP-615",
          "EP-615" in app_a["未启动原因"], app_a.get("未启动原因", ""))

    print("\n── 方案确认后重新打开 EW-782 详情：撤回与当时采用的覆盖都在 ──")
    b = basis()
    check("当前视图仍显示 EV83-01 已撤回",
          refs(b["categories"]["withdrawn"]) == {"EV83-01"}, str(refs(b["categories"]["withdrawn"])))
    check("撤回审计事件仍可查",
          any(l["动作"] == "撤回资格" and l["对象"] == "EV83-01" for l in b["verification_logs"]),
          "")
    frozen_two = [l for l in b["launches"] if l["方案编号"] == "EP-613"]
    check("详情中可见上一班当时真正采用的两段覆盖 EP-613",
          frozen_two and refs(frozen_two[0]["采用分段"]) == {"EV83-01", "EV83-02"},
          json.dumps(frozen_two, ensure_ascii=False)[:400])
    ep615_launch = [l for l in b["launches"] if l["方案编号"] == "EP-615"]
    check("详情中可见本班先启动 EP-615 的实际采用段 EV83-02",
          ep615_launch and ep615_launch[0]["结果"] == "已启动"
          and refs(ep615_launch[0]["采用分段"]) == {"EV83-02"}, "")
    req_a = next(r for r in b["requisitions"] if r["领用单号"] == "LY-EW782-01")
    check("甲原领用的两段范围作为记录保留",
          refs(req_a["拟用分段"]) == {"EV83-01", "EV83-02"}, "")
    check("邻点 HP-73109 同名段始终被排除",
          refs(b["categories"]["scope_excluded"]) == {"EV85-01"}, "")

    print("\n── 通用平台路由未受影响 ──")
    st, plans = call("GET", "/api/emergency_plan?size=200")
    plan_nos = {p.get("方案编号") for p in plans.get("items", [])}
    check("应急方案通用列表含 EP-614/EP-615 与方案编号字段",
          st == 200 and {"EP-614", "EP-615"} <= plan_nos, str(plan_nos))
    st, dash = call("GET", "/api/dashboard/risk")
    wnos = {w.get("预警编号") for w in dash.get("active_warning_details", [])}
    check("风险仪表板聚合仍含 EW-782", st == 200 and "EW-782" in wnos, str(wnos))
    st, apps = call("GET", "/api/evidence-basis/applications")
    check("申请列表返回 EP-613/614/615",
          st == 200 and {"EP-613", "EP-614", "EP-615"} <= {a["方案编号"] for a in apps["items"]},
          str([a["方案编号"] for a in apps["items"]]))


def main() -> int:
    print(f"目标后端：{BASE}")
    try:
        story_opening()
        story_withdraw_and_b()
        race_a_first()
        race_b_first_and_reopen()
    except AssertionError as exc:
        print(f"\n💥 脚本中断：{exc}")
        reset()
        return 2
    finally:
        reset()
    print(f"\n{'='*60}\n核对结果：{PASS} 通过，{FAIL} 失败")
    if FAIL:
        print("失败项：")
        for item in FAILURES:
            print(" -", item)
        return 1
    print("全部场景规则核对通过 ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
