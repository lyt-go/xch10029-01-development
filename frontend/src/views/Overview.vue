<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>运营概览</h2>
        <p class="page-desc">汇总各业务模块的关键指标，先看总量再看异常。</p>
      </div>
    </header>
    <p v-if="state === 'error'" role="alert">概览暂时无法读取。 <button class="btn" @click="reload">重试</button></p>
    <p v-else-if="state === 'loading'" role="status">正在读取概览…</p>
    <div v-if="state === 'ready'" class="stat-row">
      <article v-for="card in cards" :key="card.label" class="stat-card">
        <span class="stat-label">{{ card.label }}</span>
        <strong class="stat-value">{{ card.value }}</strong>
      </article>
    </div>
    <div v-if="state === 'ready'" class="table-scroll"><table class="data-table">
      <thead>
        <tr><th>业务模块</th><th>记录总数</th><th>待处理</th><th>异常量</th></tr>
      </thead>
      <tbody>
        <tr v-for="row in moduleRows" :key="row.name">
          <td>{{ moduleLabels[row.name] ?? row.name }}</td>
          <td>{{ row.created }}</td>
          <td>{{ row.pending }}</td>
          <td>{{ row.abnormal }}</td>
        </tr>
      </tbody>
    </table></div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { fetchJson } from '@/api/client'

type Overview = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

const cards = ref<Overview['cards']>([])
const moduleRows = ref<Overview['modules']>([])

const moduleLabels: Record<string, string> = {
  hazard_point: '隐患点登记',
  monitor_device: '监测设备',
  displacement_data: '位移监测',
  rainfall_record: '降雨记录',
  patrol_route: '巡查路线',
  site_inspect: '现场检查',
  emergency_plan: '应急方案',
  evacuation_drill: '疏散演练',
  early_warning: '预警发布',
  relocate_record: '避让搬迁',
  geology_survey: '地质调查',
  expert_review: '专家评审',
  engineering_treat: '工程治理',
  fund_allocate: '资金拨付',
  drone_survey: '无人机巡查',
  satellite_insar: '卫星InSAR',
  public_education: '科普宣传',
  duty_schedule: '值班安排',
  evidence_material: '应急依据材料',
  evidence_segment: '便道分段资格',
  evidence_requisition: '应急依据领用记录',
  evidence_verification_log: '依据核验审计记录',
  plan_launch_record: '方案启动办理记录',
}

const state = ref<'loading' | 'ready' | 'error'>('loading')
async function reload() {
  state.value = 'loading'
  try {
    const payload = await fetchJson<Overview>('/api/overview')
    cards.value = payload.cards
    moduleRows.value = payload.modules
    state.value = 'ready'
  } catch {
    state.value = 'error'
  }
}
onMounted(reload)
</script>
