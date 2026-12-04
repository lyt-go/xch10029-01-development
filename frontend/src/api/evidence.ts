/** 预警依据视图 / 应急方案启动办理的接口封装。 */
import { fetchJson, request } from './client'

export interface EvidenceSegment {
  id: number
  分段编号: string
  所属材料: string
  预警编号: string
  隐患点: string
  便道名称: string
  分段名称: string
  桩号范围: string
  长度: string
  资格状态: string
  核定时间: string
  核验席: string
  撤回时间: string
  撤回原因: string
  资格依据: string
  备注说明: string
  _exclude_reason?: string
  [key: string]: unknown
}

export interface ScopeSnapshot {
  segment_id?: number
  分段编号?: string
  所属材料?: string
  便道名称?: string
  分段名称?: string
  桩号范围?: string
  长度?: string
  资格状态?: string
  领用时资格状态?: string
  采用时资格状态?: string
  采用时间?: string
  未采用原因?: string
  [key: string]: unknown
}

export interface Requisition {
  id: number
  领用单号: string
  预警编号: string
  隐患点: string
  申请人: string
  所属班次: string
  来源: string
  关联方案: string
  材料编号: string[]
  拟用分段: ScopeSnapshot[]
  领用时间: string
  状态: string
  兑现状态: string
  兑现时间: string
  关联启动单号: string
  备注说明: string
  [key: string]: unknown
}

export interface VerificationLog {
  id: number
  时间: string
  预警编号: string
  动作: string
  对象: string
  操作人: string
  前状态: string
  后状态: string
  说明: string
}

export interface LaunchRecord {
  id: number
  启动单号: string
  方案编号: string
  方案id?: number
  预警编号: string
  隐患点: string
  指挥员: string
  班次: string
  启动时间: string
  结果: string
  说明?: string
  领用单号: string
  采用材料: string[]
  采用分段: ScopeSnapshot[]
  未采用分段: ScopeSnapshot[]
  本班唯一?: boolean
  不可变快照?: boolean
  先启动方案?: string
}

export interface PlanRow {
  id: number
  status: string
  方案编号?: string
  方案名称?: string
  关联隐患点?: string
  指挥长?: string
  预警编号?: string
  班次?: string
  启动状态?: string
  启动时间?: string
  申请状态?: string
  办理结果?: string
  未启动原因?: string
  领用记录?: string
  申请分段?: number[]
  拟用分段?: number[]
  申请分段快照?: ScopeSnapshot[]
  采用分段快照?: ScopeSnapshot[]
  范围核对说明?: string
  [key: string]: unknown
}

export interface BasisView {
  warning: Record<string, string | number | boolean | null>
  hazard_point: Record<string, string | number | boolean | null> | null
  current_shift: string
  categories: {
    adoptable: EvidenceSegment[]
    pending: EvidenceSegment[]
    withdrawn: EvidenceSegment[]
    scope_excluded: EvidenceSegment[]
    other: EvidenceSegment[]
  }
  materials: Array<Record<string, unknown>>
  requisitions: Requisition[]
  verification_logs: VerificationLog[]
  launches: LaunchRecord[]
  plans: PlanRow[]
  current_shift_launch: LaunchRecord | null
  summary: {
    adoptable_count: number
    pending_count: number
    withdrawn_count: number
    scope_excluded_count: number
    requisition_count: number
    launched_count: number
    current_shift_winner: string | null
  }
  rules: string[]
}

export interface BasisWarningOption {
  warning_no: string
  warning_level: string
  status: string
  hazard_point: string
  impact: string
  adoptable_count: number
  pending_count: number
  withdrawn_count: number
}

export interface SegmentCheck {
  ref: string
  segment_id?: number
  found: boolean
  usable: boolean
  reasons?: string[]
  reason?: string
  资格状态?: string
  便道名称?: string
  分段名称?: string
  隐患点?: string
  所属材料?: string
}

export interface ApplicationView extends PlanRow {
  requisition: Requisition | null
  segment_checks: SegmentCheck[]
  attempts: LaunchRecord[]
  latest_attempt: LaunchRecord | null
  shift_winner: LaunchRecord | null
}

export interface ActionResponse {
  ok: boolean
  message: string
  entry?: Record<string, unknown>
  launch?: LaunchRecord
  attempt?: LaunchRecord
  requisition?: Requisition
  idempotent?: boolean
}

export interface CurrentShift {
  shift: string
  server_time: string
  winner: LaunchRecord | null
  winner_plan_no: string | null
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await request(path, { method: 'POST', body: JSON.stringify(body ?? {}) })
  const data = (await response.json().catch(() => ({}))) as T & { detail?: string }
  if (!response.ok) {
    throw new Error(data?.detail || `接口返回 ${response.status}`)
  }
  return data
}

export function fetchBasis(warningNo: string): Promise<BasisView> {
  return fetchJson<BasisView>(
    `/api/evidence-basis/warnings/${encodeURIComponent(warningNo)}/basis`,
  )
}

export function fetchBasisWarnings(): Promise<{ items: BasisWarningOption[]; total: number }> {
  return fetchJson(`/api/evidence-basis/warnings`)
}

export function fetchCurrentShift(): Promise<CurrentShift> {
  return fetchJson<CurrentShift>('/api/evidence-basis/shift/current')
}

export function createRequisition(body: {
  warning_no: string
  commander: string
  plan_no?: string
  segment_refs: Array<string | number>
  remark?: string
}): Promise<ActionResponse> {
  return postJson<ActionResponse>('/api/evidence-basis/requisitions', body)
}

export function verifySegment(
  segmentRef: string,
  body: { action: string; operator: string; reason?: string },
): Promise<ActionResponse> {
  return postJson<ActionResponse>(
    `/api/evidence-basis/segments/${encodeURIComponent(segmentRef)}/verify`,
    body,
  )
}

export function createApplication(body: {
  commander: string
  warning_no: string
  plan_name?: string
  plan_no?: string
  segment_refs: Array<string | number>
  remark?: string
}): Promise<ActionResponse> {
  return postJson<ActionResponse>('/api/evidence-basis/applications', body)
}

export function fetchApplications(): Promise<{ items: ApplicationView[]; total: number }> {
  return fetchJson(`/api/evidence-basis/applications`)
}

export function fetchApplication(planRef: string): Promise<ApplicationView> {
  return fetchJson<ApplicationView>(
    `/api/evidence-basis/applications/${encodeURIComponent(planRef)}`,
  )
}

export function launchPlan(
  planRef: string,
  body: {
    commander?: string
    shift?: string
    requisition_no?: string
    segment_refs?: Array<string | number>
    remark?: string
  } = {},
): Promise<ActionResponse> {
  return postJson<ActionResponse>(
    `/api/evidence-basis/plans/${encodeURIComponent(planRef)}/launch`,
    body,
  )
}

export function resetScenario(): Promise<ActionResponse> {
  return postJson<ActionResponse>('/api/evidence-basis/reset', {})
}
