<template>
  <section class="page evidence-page" data-testid="warning-evidence-view">
    <header class="page-head evidence-head">
      <div>
        <RouterLink class="btn ghost back-link" to="/risk" data-testid="back-to-risk">← 返回风险仪表板</RouterLink>
        <h2>预警依据视图 · {{ warningNo }}</h2>
        <p class="page-desc">
          从指挥员选中的警次核对可用材料，生成应急依据领用记录；
          区分本次可采用覆盖、待核区域、已撤回路段与邻点同名排除段。
        </p>
      </div>
      <div class="page-actions">
        <RouterLink class="btn" to="/emergency_plan" data-testid="goto-workbench">前往应急方案工作台</RouterLink>
        <button class="btn" type="button" data-testid="reset-scenario" @click="resetOpen = true">重置演练场景</button>
      </div>
    </header>

    <p v-if="state === 'error'" role="alert" class="error-banner">
      预警依据数据暂时无法读取。<button class="btn" type="button" @click="reload">重试</button>
    </p>
    <p v-else-if="state === 'loading'" role="status">正在核对 {{ warningNo }} 的预警依据…</p>

    <template v-if="state === 'ready' && view">
      <!-- 操作反馈 -->
      <p v-if="feedback" :class="['feedback-banner', feedback.kind]" role="alert" data-testid="evidence-feedback">
        {{ feedback.text }}
      </p>

      <!-- 警次与隐患点 -->
      <div class="evidence-warning-card" data-testid="warning-header">
        <dl class="info-grid">
          <div><dt>预警编号</dt><dd><strong>{{ view.warning['预警编号'] }}</strong></dd></div>
          <div><dt>预警等级</dt><dd><span class="badge badge-level">{{ view.warning['预警等级'] }}</span></dd></div>
          <div><dt>预警状态</dt><dd>{{ view.warning['status'] }}</dd></div>
          <div><dt>所属隐患点</dt><dd>
            {{ view.warning['隐患点'] }}
            <span v-if="view.hazard_point" class="muted">（{{ view.hazard_point['地理位置'] }}）</span>
          </dd></div>
          <div class="info-wide"><dt>影响范围</dt><dd>{{ view.warning['影响范围'] }}</dd></div>
          <div><dt>发布人 / 时间</dt><dd>{{ view.warning['发布人'] }} · {{ view.warning['发布时间'] }}</dd></div>
          <div class="info-wide"><dt>预警备注</dt><dd>{{ view.warning['备注说明'] }}</dd></div>
        </dl>
        <ul class="rule-chips" data-testid="basis-rules">
          <li v-for="rule in view.rules" :key="rule">{{ rule }}</li>
        </ul>
      </div>

      <!-- 计数卡片 -->
      <div class="stat-row evidence-stats">
        <article class="stat-card stat-adopt" data-testid="stat-adoptable">
          <span class="stat-label">本次可以采用的覆盖</span>
          <strong class="stat-value">{{ view.summary.adoptable_count }}</strong><span class="stat-unit">段已核定</span>
        </article>
        <article class="stat-card stat-pending" data-testid="stat-pending">
          <span class="stat-label">待核区域（补报）</span>
          <strong class="stat-value">{{ view.summary.pending_count }}</strong><span class="stat-unit">段未经核定</span>
        </article>
        <article class="stat-card stat-withdrawn" data-testid="stat-withdrawn">
          <span class="stat-label">已撤回核定路段</span>
          <strong class="stat-value">{{ view.summary.withdrawn_count }}</strong><span class="stat-unit">段不得采用</span>
        </article>
        <article class="stat-card stat-excluded" data-testid="stat-excluded">
          <span class="stat-label">邻点同名排除</span>
          <strong class="stat-value">{{ view.summary.scope_excluded_count }}</strong><span class="stat-unit">段范围不符</span>
        </article>
        <article class="stat-card">
          <span class="stat-label">应急依据领用记录</span>
          <strong class="stat-value">{{ view.summary.requisition_count }}</strong><span class="stat-unit">条</span>
        </article>
        <article class="stat-card stat-winner" data-testid="stat-shift-winner">
          <span class="stat-label">本班唯一已启动方案</span>
          <strong class="stat-value">{{ view.summary.current_shift_winner || '暂无' }}</strong>
          <span class="stat-unit">{{ view.current_shift }}</span>
        </article>
      </div>

      <!-- 四类分段划分 -->
      <div class="evidence-cat-grid">
        <section class="cat-panel cat-adoptable" data-testid="cat-adoptable">
          <header class="cat-head">
            <h3><span class="dot dot-ok"></span>本次可以采用的覆盖</h3>
            <span class="cat-count">{{ view.categories.adoptable.length }} 段</span>
          </header>
          <p class="cat-hint">本警次隐患点范围内、资格为「已核定」的分段，可作为启动依据。</p>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr><th>分段编号</th><th>便道 / 分段</th><th>桩号</th><th>来源材料</th><th>核定时间</th><th>核验操作</th></tr></thead>
              <tbody>
                <tr v-for="s in view.categories.adoptable" :key="s.id" :data-testid="`adoptable-${s['分段编号']}`">
                  <td><strong>{{ s['分段编号'] }}</strong></td>
                  <td>{{ s['便道名称'] }}<br><span class="muted">{{ s['分段名称'] }}（{{ s['长度'] }}）</span></td>
                  <td>{{ s['桩号范围'] }}</td>
                  <td>{{ s['所属材料'] }}</td>
                  <td>{{ s['核定时间'] }}</td>
                  <td class="row-actions">
                    <button class="link link-danger" type="button" :data-testid="`withdraw-${s['分段编号']}`"
                            @click="openVerify(s, '撤回资格')">撤回资格</button>
                  </td>
                </tr>
                <tr v-if="!view.categories.adoptable.length"><td colspan="6" class="empty-state">当前没有可采用的已核定分段</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="cat-panel cat-pending" data-testid="cat-pending">
          <header class="cat-head">
            <h3><span class="dot dot-warn"></span>待核区域 · 未经核定补报</h3>
            <span class="cat-count">{{ view.categories.pending.length }} 段</span>
          </header>
          <p class="cat-hint">EV-84 等补报分段尚待核验；未经核定不得作为启动依据，核验席可在此复核。</p>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr><th>分段编号</th><th>便道 / 分段</th><th>来源</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="s in view.categories.pending" :key="s.id" :data-testid="`pending-${s['分段编号']}`">
                  <td><strong>{{ s['分段编号'] }}</strong></td>
                  <td>{{ s['便道名称'] }}<br><span class="muted">{{ s['分段名称'] }}（{{ s['桩号范围'] }}）</span></td>
                  <td>{{ s['所属材料'] }}</td>
                  <td class="row-actions">
                    <button class="link" type="button" :data-testid="`verify-pass-${s['分段编号']}`"
                            @click="openVerify(s, '核验通过')">核验通过</button>
                  </td>
                </tr>
                <tr v-if="!view.categories.pending.length"><td colspan="4" class="empty-state">没有待核分段</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="cat-panel cat-withdrawn" data-testid="cat-withdrawn">
          <header class="cat-head">
            <h3><span class="dot dot-danger"></span>已撤回核定的路段</h3>
            <span class="cat-count">{{ view.categories.withdrawn.length }} 段</span>
          </header>
          <p class="cat-hint">核验席已撤回资格的路段不得作为启动依据；撤回原因与时间随审计流保留。</p>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr><th>分段编号</th><th>便道 / 分段</th><th>撤回原因 / 时间</th><th>操作</th></tr></thead>
              <tbody>
                <tr v-for="s in view.categories.withdrawn" :key="s.id" :data-testid="`withdrawn-${s['分段编号']}`">
                  <td><strong>{{ s['分段编号'] }}</strong></td>
                  <td>{{ s['便道名称'] }}<br><span class="muted">{{ s['分段名称'] }}</span></td>
                  <td>
                    <span class="withdraw-reason">{{ s['撤回原因'] || '—' }}</span>
                    <br><span class="muted">{{ s['撤回时间'] }} · {{ s['核验席'] }}</span>
                  </td>
                  <td class="row-actions">
                    <button class="link" type="button" :data-testid="`verify-restore-${s['分段编号']}`"
                            @click="openVerify(s, '核验通过')">复核恢复</button>
                  </td>
                </tr>
                <tr v-if="!view.categories.withdrawn.length"><td colspan="4" class="empty-state">暂无已撤回路段（可由核验席在分段上执行撤回）</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section class="cat-panel cat-excluded" data-testid="cat-excluded">
          <header class="cat-head">
            <h3><span class="dot dot-muted"></span>邻点同名便道 · 范围排除</h3>
            <span class="cat-count">{{ view.categories.scope_excluded.length }} 段</span>
          </header>
          <p class="cat-hint">按「预警编号 + 隐患点编号」定界：邻点 HP-73109 即使有同一条便道名称，也不能给本次预警充当证据。</p>
          <div class="table-scroll">
            <table class="data-table">
              <thead><tr><th>分段编号</th><th>所属隐患点</th><th>同名便道 / 分段</th><th>排除原因</th></tr></thead>
              <tbody>
                <tr v-for="s in view.categories.scope_excluded" :key="s.id" :data-testid="`excluded-${s['分段编号']}`">
                  <td><strong>{{ s['分段编号'] }}</strong></td>
                  <td><span class="badge badge-muted">{{ s['隐患点'] }}</span></td>
                  <td>{{ s['便道名称'] }}<br><span class="muted">{{ s['分段名称'] }}</span></td>
                  <td class="exclude-reason">{{ s['_exclude_reason'] }}</td>
                </tr>
                <tr v-if="!view.categories.scope_excluded.length"><td colspan="4" class="empty-state">没有跨点同名路段</td></tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <!-- 应急依据领用记录 -->
      <section class="evidence-section" data-testid="requisitions-section">
        <header class="section-head">
          <h3>应急依据领用记录</h3>
          <button class="btn primary" type="button" data-testid="open-requisition" @click="openReqModal">
            生成领用记录
          </button>
        </header>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>领用单号</th><th>申请人 / 班次</th><th>来源</th><th>关联方案</th>
                <th>选定覆盖（快照）</th><th>领用时间</th><th>兑现状态</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in view.requisitions" :key="r.id" :data-testid="`requisition-${r['领用单号']}`">
                <td><strong>{{ r['领用单号'] }}</strong></td>
                <td>{{ r['申请人'] }}<br><span class="muted">{{ r['所属班次'] }}</span></td>
                <td>{{ r['来源'] }}</td>
                <td>{{ r['关联方案'] || '—' }}</td>
                <td>
                  <span v-for="seg in r['拟用分段']" :key="String(seg['segment_id'] ?? seg['分段编号'])"
                        class="chip" :class="snapshotChipClass(seg)">
                    {{ seg['分段编号'] }}·{{ seg['分段名称'] }}
                    <em v-if="seg['领用时资格状态']">（领用{{ seg['领用时资格状态'] }}）</em>
                  </span>
                </td>
                <td>{{ r['领用时间'] }}</td>
                <td>
                  <span class="badge" :class="r['兑现状态'] === '已兑现' ? 'badge-ok' : 'badge-warn'">
                    {{ r['兑现状态'] }}
                  </span>
                  <span v-if="r['关联启动单号']" class="muted block">{{ r['关联启动单号'] }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 已采用依据冻结记录 -->
      <section class="evidence-section" data-testid="adopted-section">
        <header class="section-head">
          <h3>已采用的证据与范围（随原方案冻结）</h3>
          <p class="section-note">方案确认后重新打开本详情，仍可看到撤回事件与当时真正采用的覆盖；稍后再核通过的材料不会替换先前记录。</p>
        </header>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>启动单号 / 方案</th><th>指挥员 / 班次</th><th>启动时间</th><th>结果</th>
                <th>实际采用材料</th><th>实际采用分段覆盖（冻结快照）</th><th>未采用 / 拦截留痕</th></tr>
            </thead>
            <tbody>
              <tr v-for="l in view.launches" :key="l.id" :data-testid="`launch-${l['启动单号']}`"
                  :data-result="l['结果']">
                <td>
                  <strong>{{ l['启动单号'] }}</strong><br>
                  <RouterLink class="link" :to="`/emergency_plan`">{{ l['方案编号'] }}</RouterLink>
                </td>
                <td>{{ l['指挥员'] }}<br><span class="muted">{{ l['班次'] }}</span></td>
                <td>{{ l['启动时间'] }}</td>
                <td><span class="badge" :class="l['结果'] === '已启动' ? 'badge-ok' : 'badge-danger'">{{ l['结果'] }}</span></td>
                <td>{{ l['采用材料'].join('、') || '—' }}</td>
                <td>
                  <span v-for="seg in l['采用分段']" :key="String(seg['segment_id'] ?? seg['分段编号'])"
                        class="chip chip-ok">
                    {{ seg['分段编号'] }}·{{ seg['分段名称'] }}
                    <em>（{{ seg['采用时资格状态'] }}）</em>
                  </span>
                  <span v-if="!l['采用分段'].length" class="muted">—</span>
                </td>
                <td>
                  <span v-for="seg in l['未采用分段']" :key="String(seg['分段编号'])" class="chip chip-danger">
                    {{ seg['分段编号'] }}<em v-if="seg['未采用原因']">：{{ seg['未采用原因'] }}</em>
                  </span>
                  <span v-if="!l['未采用分段'].length" class="muted">无</span>
                  <span v-if="l['先启动方案']" class="block reason-text">先启动：{{ l['先启动方案'] }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 核验审计流 -->
      <section class="evidence-section" data-testid="logs-section">
        <header class="section-head"><h3>核验与领用审计记录</h3></header>
        <div class="table-scroll">
          <table class="data-table">
            <thead><tr><th>时间</th><th>动作</th><th>对象</th><th>操作人</th><th>状态变化</th><th>说明</th></tr></thead>
            <tbody>
              <tr v-for="log in view.verification_logs" :key="log.id" :data-testid="`log-${log.id}`">
                <td class="nowrap">{{ log['时间'] }}</td>
                <td><span class="badge" :class="logActionClass(log['动作'])">{{ log['动作'] }}</span></td>
                <td><strong>{{ log['对象'] }}</strong></td>
                <td>{{ log['操作人'] }}</td>
                <td class="nowrap">{{ log['前状态'] || '—' }} → {{ log['后状态'] || '—' }}</td>
                <td>{{ log['说明'] }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <!-- 生成领用记录弹窗 -->
    <div v-if="reqModalOpen" class="modal-backdrop" data-testid="requisition-modal" @click.self="reqModalOpen = false">
      <form class="modal modal-wide" @submit.prevent="submitRequisition">
        <h3>生成应急依据领用记录 · {{ warningNo }}</h3>
        <p class="modal-tip">核对本警次范围内的分段后领用；领用只生成记录，方案启动时才做资格闸门核对。</p>
        <label class="create-field"><span>领用指挥员</span>
          <input v-model="reqCommander" data-testid="req-commander" required />
        </label>
        <label class="create-field"><span>关联方案编号（可留空）</span>
          <input v-model="reqPlanNo" data-testid="req-plan-no" placeholder="例如 EP-614" />
        </label>
        <div class="create-field">
          <span>选用分段（仅本警次隐患点范围）</span>
          <div class="segment-picker" data-testid="req-segment-picker">
            <label v-for="s in inScopeSegments" :key="s.id" class="segment-option"
                   :data-status="s['资格状态']">
              <input type="checkbox" :value="s['分段编号']" v-model="reqChecked"
                     :data-testid="`req-seg-${s['分段编号']}`" />
              <span>
                <strong>{{ s['分段编号'] }}</strong>
                {{ s['便道名称'] }}·{{ s['分段名称'] }}
                <span class="badge" :class="segmentBadgeClass(s['资格状态'])">{{ s['资格状态'] }}</span>
              </span>
            </label>
            <p v-if="!inScopeSegments.length" class="empty-state">该警次暂无可选分段</p>
          </div>
        </div>
        <label class="create-field"><span>备注</span>
          <input v-model="reqRemark" data-testid="req-remark" placeholder="例如：原拟采用 EV-83 两段便道" />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="reqModalOpen = false">取消</button>
          <button class="btn primary" type="submit" data-testid="req-submit" :disabled="saving">
            {{ saving ? '提交中…' : '确认领用并生成记录' }}
          </button>
        </div>
      </form>
    </div>

    <!-- 核验弹窗 -->
    <div v-if="verifyTarget" class="modal-backdrop" data-testid="verify-modal" @click.self="closeVerify">
      <form class="modal" @submit.prevent="submitVerify">
        <h3>{{ verifyAction }} · {{ verifyTarget['分段编号'] }}</h3>
        <p class="modal-tip">
          {{ verifyTarget['便道名称'] }}·{{ verifyTarget['分段名称'] }}（{{ verifyTarget['桩号范围'] }}）
          当前资格：<span class="badge" :class="segmentBadgeClass(verifyTarget['资格状态'])">{{ verifyTarget['资格状态'] }}</span>
        </p>
        <label class="create-field"><span>核验席 / 操作人</span>
          <input v-model="verifyOperator" data-testid="verify-operator" required />
        </label>
        <label class="create-field"><span>核验说明 / 撤回原因</span>
          <textarea v-model="verifyReason" rows="3" data-testid="verify-reason"></textarea>
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="closeVerify">取消</button>
          <button class="btn primary" type="submit" data-testid="verify-submit" :disabled="saving">
            {{ saving ? '提交中…' : `确认${verifyAction}` }}
          </button>
        </div>
      </form>
    </div>

    <!-- 重置确认 -->
    <div v-if="resetOpen" class="modal-backdrop" data-testid="reset-modal" @click.self="resetOpen = false">
      <div class="modal">
        <h3>重置演练场景？</h3>
        <p class="modal-tip">将全部业务数据恢复为初始种子：撤回与启动竞速产生的记录都会清空，便于重新按脚本演练。</p>
        <div class="page-actions">
          <button class="btn" type="button" @click="resetOpen = false">取消</button>
          <button class="btn primary danger-btn" type="button" data-testid="reset-confirm" :disabled="saving" @click="submitReset">
            {{ saving ? '重置中…' : '确认重置' }}
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'

import {
  createRequisition,
  fetchBasis,
  resetScenario,
  verifySegment,
  type BasisView,
  type EvidenceSegment,
  type ScopeSnapshot,
} from '@/api/evidence'

const route = useRoute()
const warningNo = String(route.params.warningNo ?? 'EW-782')

const view = ref<BasisView | null>(null)
const state = ref<'loading' | 'ready' | 'error'>('loading')
const feedback = ref<{ kind: 'ok' | 'err'; text: string } | null>(null)
const saving = ref(false)

const reqModalOpen = ref(false)
const reqCommander = ref('指挥员甲')
const reqPlanNo = ref('EP-614')
const reqRemark = ref('')
const reqChecked = ref<string[]>(['EV83-01', 'EV83-02'])

const verifyTarget = ref<EvidenceSegment | null>(null)
const verifyAction = ref<'撤回资格' | '核验通过'>('核验通过')
const verifyOperator = ref('核验席')
const verifyReason = ref('')

const resetOpen = ref(false)

const inScopeSegments = computed<EvidenceSegment[]>(() => {
  if (!view.value) return []
  const c = view.value.categories
  return [...c.adoptable, ...c.pending, ...c.withdrawn, ...c.other]
})

function segmentBadgeClass(status: string): string {
  if (status === '已核定') return 'badge-ok'
  if (status === '已撤回') return 'badge-danger'
  if (status === '待核') return 'badge-warn'
  return 'badge-muted'
}

function snapshotChipClass(seg: ScopeSnapshot): string {
  const status = String(seg['领用时资格状态'] ?? seg['资格状态'] ?? '')
  return segmentBadgeClass(status)
}

function logActionClass(action: string): string {
  if (action.includes('撤回') || action.includes('拒')) return 'badge-danger'
  if (action.includes('通过') || action.includes('启动')) return 'badge-ok'
  if (action.includes('补报') || action.includes('提交')) return 'badge-warn'
  return 'badge-muted'
}

let requestNumber = 0
async function reload(): Promise<boolean> {
  const current = ++requestNumber
  state.value = 'loading'
  try {
    const payload = await fetchBasis(warningNo)
    if (current !== requestNumber) return false
    view.value = payload
    state.value = 'ready'
    return true
  } catch (error) {
    if (current === requestNumber) {
      state.value = 'error'
      feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '预警依据读取失败' }
    }
    return false
  }
}

function openReqModal() {
  reqChecked.value = inScopeSegments.value
    .filter((s) => s['所属材料'] === 'EV-83' || ['EV83-01', 'EV83-02'].includes(s['分段编号']))
    .map((s) => s['分段编号'])
  if (!reqChecked.value.length) {
    reqChecked.value = inScopeSegments.value.filter((s) => s['资格状态'] === '已核定').map((s) => s['分段编号'])
  }
  reqModalOpen.value = true
}

async function submitRequisition() {
  if (!reqCommander.value.trim()) {
    feedback.value = { kind: 'err', text: '请填写领用指挥员' }
    return
  }
  if (!reqChecked.value.length) {
    feedback.value = { kind: 'err', text: '请至少选择一个分段' }
    return
  }
  saving.value = true
  try {
    const result = await createRequisition({
      warning_no: warningNo,
      commander: reqCommander.value.trim(),
      plan_no: reqPlanNo.value.trim() || undefined,
      segment_refs: reqChecked.value,
      remark: reqRemark.value.trim() || undefined,
    })
    if (!result.ok) throw new Error(result.message)
    reqModalOpen.value = false
    reqRemark.value = ''
    const refreshed = await reload()
    if (refreshed) feedback.value = { kind: 'ok', text: result.message }
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '领用失败' }
  } finally {
    saving.value = false
  }
}

function openVerify(seg: EvidenceSegment, action: '撤回资格' | '核验通过') {
  verifyTarget.value = seg
  verifyAction.value = action
  verifyOperator.value = '核验席'
  verifyReason.value = action === '撤回资格'
    ? `EV-84 补报复核：${seg['分段编号']}（${seg['分段名称']}）资格不予保留，撤回核定，不得作为启动依据`
    : `核验席复核通过，确认 ${seg['分段编号']}（${seg['分段名称']}）具备已核定资格`
}

function closeVerify() {
  verifyTarget.value = null
}

async function submitVerify() {
  if (!verifyTarget.value) return
  saving.value = true
  try {
    const result = await verifySegment(verifyTarget.value['分段编号'], {
      action: verifyAction.value,
      operator: verifyOperator.value.trim() || '核验席',
      reason: verifyReason.value.trim(),
    })
    if (!result.ok) throw new Error(result.message)
    verifyTarget.value = null
    const refreshed = await reload()
    if (refreshed) feedback.value = { kind: 'ok', text: result.message }
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '核验失败' }
  } finally {
    saving.value = false
  }
}

async function submitReset() {
  saving.value = true
  try {
    const result = await resetScenario()
    if (!result.ok) throw new Error(result.message)
    resetOpen.value = false
    const refreshed = await reload()
    if (refreshed) feedback.value = { kind: 'ok', text: result.message }
  } catch (error) {
    feedback.value = { kind: 'err', text: error instanceof Error ? error.message : '重置失败' }
  } finally {
    saving.value = false
  }
}

onMounted(reload)
</script>
