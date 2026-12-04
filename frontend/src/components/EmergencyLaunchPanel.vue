<template>
  <section class="launch-panel" data-testid="emergency-launch-panel">
    <header class="launch-head">
      <div>
        <h3>应急方案启动办理 · 依据核对</h3>
        <p class="page-desc">
          启动前核对应急依据领用记录与分段资格；系统保存实际采用的材料，
          并保证本班唯一已启动方案，另一份在办申请可回查办理原因。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" data-testid="launch-refresh" @click="manualRefresh">刷新核对</button>
        <button class="btn primary" type="button" data-testid="open-apply" @click="openApply">提交在办申请</button>
      </div>
    </header>

    <div class="shift-bar" data-testid="shift-bar">
      <span class="shift-name">当前班次：<strong>{{ shift?.shift ?? '—' }}</strong></span>
      <span class="shift-time">核对时间 {{ shift?.server_time ?? '—' }}</span>
      <span v-if="shift?.winner_plan_no" class="shift-winner" data-testid="shift-winner">
        本班已启动唯一方案：<strong>{{ shift.winner_plan_no }}</strong>
        （{{ shift.winner?.['指挥员'] }} · {{ shift.winner?.['启动时间'] }}）
      </span>
      <span v-else class="shift-empty" data-testid="shift-empty">本班尚未启动任何方案</span>
    </div>

    <p v-if="feedback" :class="['feedback-banner', feedback.kind]" role="alert" data-testid="launch-feedback">
      {{ feedback.text }}
    </p>

    <p v-if="loading" role="status">正在核对应急依据领用记录…</p>

    <div class="table-scroll">
      <table class="data-table launch-table">
        <thead>
          <tr>
            <th>方案编号 / 名称</th><th>指挥员 / 班次</th><th>预警</th>
            <th>申请分段资格核对</th><th>领用记录</th><th>启动状态 / 办理结果</th><th>办理</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="app in apps" :key="String(app.id)" :data-testid="`application-${app['方案编号']}`"
              :data-status="app['启动状态'] ?? ''">
            <td>
              <strong>{{ app['方案编号'] }}</strong><br>
              <span class="muted">{{ app['方案名称'] }}</span>
            </td>
            <td>{{ app['指挥长'] }}<br><span class="muted">{{ app['班次'] }}</span></td>
            <td>{{ app['预警编号'] }}</td>
            <td>
              <span v-for="check in app.segment_checks" :key="check.ref" class="chip"
                    :class="check.usable ? 'chip-ok' : 'chip-danger'"
                    :data-testid="`check-${app['方案编号']}-${check.ref}`">
                {{ check.ref }}
                <em v-if="check.found">{{ check['资格状态'] }}</em>
                <em v-else>缺失</em>
              </span>
              <span v-if="!app.segment_checks.length" class="muted">无分段快照</span>
            </td>
            <td>{{ app.requisition?.['领用单号'] ?? app['领用记录'] ?? '—' }}</td>
            <td>
              <span class="badge" :class="outcomeClass(app)">{{ app['办理结果'] || app['申请状态'] || '在办' }}</span>
              <span v-if="app['未启动原因']" class="reason-text block" :data-testid="`reason-${app['方案编号']}`">
                {{ app['未启动原因'] }}
              </span>
              <span v-if="app['启动时间']" class="muted block">{{ app['启动时间'] }}</span>
            </td>
            <td class="row-actions">
              <button v-if="app['启动状态'] !== '已启动'" class="btn primary small" type="button"
                      :data-testid="`launch-btn-${app['方案编号']}`" @click="openLaunch(app)">启动办理</button>
              <button class="link" type="button" :data-testid="`detail-btn-${app['方案编号']}`"
                      @click="openDetail(app)">回查原因 / 记录</button>
            </td>
          </tr>
          <tr v-if="!apps.length && !loading">
            <td colspan="7" class="empty-state">暂无演练方案申请，可从预警依据视图领用材料后提交</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 提交申请弹窗 -->
    <div v-if="applyOpen" class="modal-backdrop" data-testid="apply-modal" @click.self="applyOpen = false">
      <form class="modal modal-wide" @submit.prevent="submitApply">
        <h3>提交另一份方案申请</h3>
        <label class="create-field"><span>申请人（指挥员）</span>
          <input v-model="applyCommander" data-testid="apply-commander" placeholder="例如：指挥员乙" required />
        </label>
        <label class="create-field"><span>选择警次</span>
          <select v-model="applyWarning" data-testid="apply-warning" @change="loadApplySegments">
            <option v-for="w in warningOptions" :key="w.warning_no" :value="w.warning_no">
              {{ w.warning_no }}（{{ w.hazard_point }} · 可采用 {{ w.adoptable_count }} / 待核 {{ w.pending_count }} / 撤回 {{ w.withdrawn_count }}）
            </option>
          </select>
        </label>
        <label class="create-field"><span>方案名称（可留空自动生成）</span>
          <input v-model="applyPlanName" data-testid="apply-plan-name" />
        </label>
        <div class="create-field">
          <span>申请采用的分段（越界 / 撤回 / 待核分段不可选）</span>
          <div class="segment-picker" data-testid="apply-segment-picker">
            <label v-for="s in applySegments" :key="s.id" class="segment-option" :data-status="s['资格状态']">
              <input type="checkbox" :value="s['分段编号']" v-model="applyRefs"
                     :disabled="s['资格状态'] !== '已核定'"
                     :data-testid="`apply-seg-${s['分段编号']}`" />
              <span>
                <strong>{{ s['分段编号'] }}</strong>
                {{ s['便道名称'] }}·{{ s['分段名称'] }}
                <span class="badge" :class="segmentBadgeClass(s['资格状态'])">{{ s['资格状态'] }}</span>
                <em v-if="s['隐患点'] !== applyHazard" class="danger-text">属 {{ s['隐患点'] }}（越界）</em>
              </span>
            </label>
            <p v-if="!applySegments.length" class="empty-state">该警次没有分段数据</p>
          </div>
        </div>
        <div class="page-actions">
          <button class="btn" type="button" @click="applyOpen = false">取消</button>
          <button class="btn primary" type="submit" data-testid="apply-submit" :disabled="saving">
            {{ saving ? '提交中…' : '提交申请并生成领用记录' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 启动办理弹窗 -->
    <div v-if="launchTarget" class="modal-backdrop" data-testid="launch-modal" @click.self="launchTarget = null">
      <div class="modal modal-wide">
        <h3>启动办理 · {{ launchTarget['方案编号'] }}（{{ launchTarget['指挥长'] }}）</h3>
        <p class="modal-tip">
          系统已核对领用单 <strong>{{ launchTarget.requisition?.['领用单号'] ?? launchTarget['领用记录'] ?? '—' }}</strong>
          与分段当前资格。仅「已核定」且属于 {{ launchTarget['预警编号'] }} / {{ launchTarget['关联隐患点'] }} 的分段可启动。
        </p>
        <div class="launch-check-list" data-testid="launch-check-list">
          <label v-for="check in launchTarget.segment_checks" :key="check.ref" class="segment-option"
                 :data-usable="check.usable">
            <input type="checkbox" :value="check.ref" v-model="launchRefs" :disabled="!check.usable"
                   :data-testid="`launch-check-${check.ref}`" />
            <span>
              <strong>{{ check.ref }}</strong>
              <span class="badge" :class="check.usable ? 'badge-ok' : 'badge-danger'">
                {{ check.found ? check['资格状态'] : '缺失' }}
              </span>
              <span v-if="check.reason" class="danger-text block">{{ check.reason }}</span>
            </span>
          </label>
          <p v-if="!launchTarget.segment_checks.length" class="empty-state">该申请没有分段快照，无法核对</p>
        </div>
        <p v-if="shift?.winner_plan_no && shift.winner_plan_no !== launchTarget['方案编号']"
           class="reason-box" data-testid="launch-shift-warning">
          本班已有先启动方案 {{ shift.winner_plan_no }}；本申请启动将被班次唯一闸门拦截并记录原因。
        </p>
        <div class="page-actions">
          <button class="btn" type="button" @click="launchTarget = null">取消</button>
          <button class="btn" type="button" data-testid="launch-auto" :disabled="saving"
                  @click="confirmLaunch(false)">
            按领用快照自动核对启动
          </button>
          <button class="btn primary" type="button" data-testid="launch-confirm" :disabled="saving || !launchRefs.length"
                  @click="confirmLaunch(true)">
            {{ saving ? '办理中…' : `按勾选 ${launchRefs.length} 段启动` }}
          </button>
        </div>
      </div>
    </div>

    <!-- 回查详情弹窗 -->
    <div v-if="detailTarget" class="modal-backdrop" data-testid="detail-modal" @click.self="detailTarget = null">
      <div class="modal modal-wide">
        <h3>申请回查 · {{ detailTarget['方案编号'] }}</h3>
        <dl class="info-grid detail-grid">
          <div><dt>方案名称</dt><dd>{{ detailTarget['方案名称'] }}</dd></div>
          <div><dt>申请人 / 班次</dt><dd>{{ detailTarget['指挥长'] }} · {{ detailTarget['班次'] }}</dd></div>
          <div><dt>预警 / 隐患点</dt><dd>{{ detailTarget['预警编号'] }} / {{ detailTarget['关联隐患点'] }}</dd></div>
          <div><dt>领用单号</dt><dd>{{ detailTarget.requisition?.['领用单号'] ?? '—' }}</dd></div>
          <div><dt>办理结果</dt><dd>
            <span class="badge" :class="outcomeClass(detailTarget)">{{ detailTarget['办理结果'] || detailTarget['申请状态'] }}</span>
          </dd></div>
          <div class="info-wide"><dt>原因 / 说明</dt><dd class="reason-text">{{ detailTarget['未启动原因'] || '—' }}</dd></div>
          <div v-if="detailTarget['启动时间']"><dt>启动时间</dt><dd>{{ detailTarget['启动时间'] }}</dd></div>
        </dl>

        <h4>分段资格核对</h4>
        <table class="data-table">
          <thead><tr><th>分段</th><th>当前资格</th><th>是否可采用</th><th>核对说明</th></tr></thead>
          <tbody>
            <tr v-for="check in detailTarget.segment_checks" :key="check.ref">
              <td><strong>{{ check.ref }}</strong><br><span class="muted">{{ check['分段名称'] }}</span></td>
              <td>{{ check.found ? check['资格状态'] : '不存在' }}</td>
              <td><span class="badge" :class="check.usable ? 'badge-ok' : 'badge-danger'">{{ check.usable ? '可采用' : '不可采用' }}</span></td>
              <td>{{ check.reason || '核对通过' }}</td>
            </tr>
          </tbody>
        </table>

        <h4>历次启动办理记录</h4>
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr><th>时间</th><th>结果</th><th>说明 / 原因</th><th>先启动方案</th></tr></thead>
            <tbody>
              <tr v-for="attempt in detailTarget.attempts" :key="attempt.id" :data-testid="`attempt-${attempt.id}`">
                <td class="nowrap">{{ attempt['启动时间'] }}</td>
                <td><span class="badge" :class="attempt['结果'] === '已启动' ? 'badge-ok' : 'badge-danger'">{{ attempt['结果'] }}</span></td>
                <td>{{ attempt['说明'] || '—' }}</td>
                <td>{{ attempt['先启动方案'] || '—' }}</td>
              </tr>
              <tr v-if="!detailTarget.attempts.length"><td colspan="4" class="empty-state">尚未发起启动办理</td></tr>
            </tbody>
          </table>
        </div>
        <div class="page-actions">
          <button class="btn primary" type="button" @click="detailTarget = null">关闭</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  createApplication,
  fetchApplication,
  fetchApplications,
  fetchBasis,
  fetchBasisWarnings,
  fetchCurrentShift,
  launchPlan,
  type ApplicationView,
  type BasisWarningOption,
  type CurrentShift,
  type EvidenceSegment,
} from '@/api/evidence'

const apps = ref<ApplicationView[]>([])
const shift = ref<CurrentShift | null>(null)
const loading = ref(false)
const saving = ref(false)
const feedback = ref<{ kind: 'ok' | 'err'; text: string } | null>(null)

const emit = defineEmits<{ (e: 'changed'): void }>()

const applyOpen = ref(false)
const applyCommander = ref('')
const applyWarning = ref('EW-782')
const applyPlanName = ref('')
const applyRefs = ref<string[]>([])
const warningOptions = ref<BasisWarningOption[]>([])
const applySegments = ref<EvidenceSegment[]>([])
const applyHazard = ref('HP-73108')

const launchTarget = ref<ApplicationView | null>(null)
const launchRefs = ref<string[]>([])

const detailTarget = ref<ApplicationView | null>(null)

function segmentBadgeClass(status: string): string {
  if (status === '已核定') return 'badge-ok'
  if (status === '已撤回') return 'badge-danger'
  if (status === '待核') return 'badge-warn'
  return 'badge-muted'
}

function outcomeClass(app: ApplicationView): string {
  if (app['启动状态'] === '已启动' || app['办理结果'] === '已启动') return 'badge-ok'
  if (String(app['办理结果'] ?? '').startsWith('未启动')) return 'badge-danger'
  return 'badge-warn'
}

async function reload() {
  loading.value = true
  try {
    const [appPayload, shiftPayload] = await Promise.all([
      fetchApplications(),
      fetchCurrentShift(),
    ])
    apps.value = appPayload.items
    shift.value = shiftPayload
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '核对数据读取失败' }
  } finally {
    loading.value = false
  }
}

function manualRefresh() {
  feedback.value = null
  void reload()
}

async function loadWarningOptions() {
  try {
    const payload = await fetchBasisWarnings()
    warningOptions.value = payload.items
    if (!warningOptions.value.some((w) => w.warning_no === applyWarning.value)) {
      applyWarning.value = warningOptions.value[0]?.warning_no ?? 'EW-782'
    }
    await loadApplySegments()
  } catch {
    warningOptions.value = []
  }
}

async function loadApplySegments() {
  try {
    const basis = await fetchBasis(applyWarning.value)
    applyHazard.value = String(basis.warning['隐患点'] ?? '')
    applySegments.value = [
      ...basis.categories.adoptable,
      ...basis.categories.pending,
      ...basis.categories.withdrawn,
      ...basis.categories.other,
    ]
    applyRefs.value = basis.categories.adoptable.map((s) => s['分段编号'])
  } catch {
    applySegments.value = []
  }
}

async function openApply() {
  applyCommander.value = ''
  applyPlanName.value = ''
  applyRefs.value = []
  applyOpen.value = true
  await loadWarningOptions()
}

async function submitApply() {
  if (!applyCommander.value.trim()) {
    feedback.value = { kind: 'err', text: '请填写申请人（指挥员）' }
    return
  }
  if (!applyRefs.value.length) {
    feedback.value = { kind: 'err', text: '请至少选择一个已核定分段' }
    return
  }
  saving.value = true
  try {
    const result = await createApplication({
      commander: applyCommander.value.trim(),
      warning_no: applyWarning.value,
      plan_name: applyPlanName.value.trim() || undefined,
      segment_refs: applyRefs.value,
    })
    if (!result.ok) throw new Error(result.message)
    applyOpen.value = false
    await reload()
    feedback.value = { kind: 'ok', text: result.message }
    emit('changed')
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '申请提交失败' }
  } finally {
    saving.value = false
  }
}

function openLaunch(app: ApplicationView) {
  launchTarget.value = app
  launchRefs.value = app.segment_checks.filter((c) => c.usable && c.ref).map((c) => c.ref)
}

async function confirmLaunch(strict: boolean) {
  if (!launchTarget.value) return
  const planNo = String(launchTarget.value['方案编号'])
  saving.value = true
  try {
    const result = await launchPlan(planNo, strict ? { segment_refs: launchRefs.value } : {})
    if (!result.ok) {
      // 业务拦截：刷新该行详情，让原因即时可见；弹窗保留以便调整。
      feedback.value = { kind: 'err', text: result.message }
      const fresh = await fetchApplication(planNo).catch(() => null)
      if (fresh) {
        const idx = apps.value.findIndex((a) => a['方案编号'] === planNo)
        if (idx >= 0) apps.value[idx] = fresh
        if (detailTarget.value?.['方案编号'] === planNo) detailTarget.value = fresh
      }
      await reload()
      if (fresh) launchTarget.value = fresh
      return
    }
    launchTarget.value = null
    await reload()
    feedback.value = { kind: 'ok', text: result.message }
    emit('changed')
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '启动办理失败' }
  } finally {
    saving.value = false
  }
}

async function openDetail(app: ApplicationView) {
  try {
    detailTarget.value = await fetchApplication(String(app['方案编号']))
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '记录回查失败' }
  }
}

onMounted(reload)
</script>
