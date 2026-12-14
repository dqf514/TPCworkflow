<template>
  <div class="page-shell instance-detail">
    <a-spin :loading="loading" class="w-full">
      <template v-if="inst">
        <div class="instance-detail-grid">
          <main class="instance-detail-main">
            <div class="app-card instance-detail-card">
              <InstanceContextHeader
                :title="inst.definition_name || t('page.instance_detail')"
                :meta="contextMeta"
                :status-label="instanceStatusLabel"
              />
              <FormRenderer
                v-if="formSchema"
                :schema="formSchema"
                :model-value="formValues"
                :company-id="inst.company_id"
                :holiday-user-id="inst.initiator_id"
                readonly
                :device="formDevice"
              />
              <a-empty v-else :description="t('workflow.no_form_data')" />
            </div>
          </main>

          <aside class="instance-detail-rail">
            <div class="rail-actions">
              <!-- 重新提交：口径与 MyInstancesView 行操作一致，仅本人发起的非草稿实例显示 -->
              <a-button v-if="canResubmit" type="primary" @click="goResubmit">
                {{ t('workflow.resubmit') }}
              </a-button>
              <a-button
                long
                type="outline"
                :loading="printPreviewLoading"
                @click="openPrintPreview"
              >
                {{ t('print.print_btn') }}
              </a-button>
            </div>

            <WorkflowProgressPanel
              v-if="flowProgress?.process_graph?.nodes?.length || inst.timeline?.length"
              class="instance-detail-progress"
              :status="inst.status"
              :status-label="instanceStatusLabel"
              :process-graph="flowProgress?.process_graph"
              :form-schema="formSchema || undefined"
              :form-data="formValues"
              :current-node-ids="flowProgress?.current_node_ids"
              :completed-node-ids="flowProgress?.completed_node_ids"
              :step-started-at="flowProgress?.step_started_at"
              :timeline="inst.timeline"
            />
          </aside>
        </div>
      </template>

      <!-- 加载失败态：给出原因与重试 / 返回入口，避免整页空白 -->
      <div v-else-if="loadFailed" class="instance-detail-error app-card" role="alert">
        <icon-exclamation-circle class="instance-detail-error-icon" />
        <h3 class="instance-detail-error-title">{{ t('common.load_failed') }}</h3>
        <p v-if="errorMessage" class="instance-detail-error-reason">{{ errorMessage }}</p>
        <div class="instance-detail-error-actions">
          <a-button type="primary" size="small" :loading="loading" @click="loadInstance">
            {{ t('common.retry') }}
          </a-button>
          <router-link class="instance-detail-error-back" :to="{ name: 'my-instances' }">
            {{ t('menu.my_instances') }}
          </router-link>
        </div>
      </div>
    </a-spin>

    <WorkflowPrintPreviewOverlay ref="printPreviewRef" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import { IconExclamationCircle } from '@arco-design/web-vue/es/icon'
import { api, type ApiResponse } from '@/api/client'
import InstanceContextHeader from '@/components/instance/InstanceContextHeader.vue'
import FormRenderer from '@/components/form/FormRenderer.vue'
import type { ProcessGraph } from '@/utils/workflowFlowGraph'
import WorkflowPrintPreviewOverlay from '@/components/print/WorkflowPrintPreviewOverlay.vue'
import WorkflowProgressPanel from '@/components/workflow/WorkflowProgressPanel.vue'
import { formatInstanceStatus } from '@/composables/useWorkflowLabels'
import { setPageHeaderTitle } from '@/composables/usePageHeader'
import type { FormSchema } from '@/types/form'
import type { PrintTemplateSchema } from '@/types/printTemplate'
import { DEFAULT_FORM_SCHEMA } from '@/types/form'
import { useAuthStore } from '@/stores/auth'
import { useWorkflowBadgesStore } from '@/stores/workflowBadges'
import { useBreakpoint } from '@/composables/useBreakpoint'

interface TimelineRow {
  id: number
  action: string
  comment?: string
  created_at?: string | null
  actor_name?: string
  node_id?: string
  node_name?: string
  signature_path?: string
  signature_data?: string
}

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const badges = useWorkflowBadgesStore()
const { isMobile } = useBreakpoint()
const formDevice = computed(() => (isMobile.value ? 'mobile' : 'desktop'))
const loading = ref(true)
// 加载失败状态：为 true 时渲染错误卡片而非空白页
const loadFailed = ref(false)
const errorMessage = ref('')
const printPreviewLoading = ref(false)
const printPreviewRef = ref<InstanceType<typeof WorkflowPrintPreviewOverlay> | null>(null)

const inst = ref<{
  id: number
  status: string
  current_node_label?: string | null
  definition_id?: number
  definition_name?: string
  form_schema?: FormSchema
  variables?: { form?: Record<string, unknown> }
  initiator_name?: string
  initiator_id?: number
  company_name?: string
  department_name?: string
  apply_department_path?: string
  started_at?: string | null
  company_id?: number
  display_no?: string
  public_uuid?: string
  timeline: TimelineRow[]
  flow_progress?: {
    process_graph?: ProcessGraph
    current_node_ids?: string[]
    completed_node_ids?: string[]
    step_started_at?: string | null
  }
  print_template_schema?: PrintTemplateSchema
  print_config?: { templateMode?: string; templateCode?: string }
} | null>(null)

watch(
  inst,
  (value) => {
    if (value) setPageHeaderTitle(value.definition_name || t('page.instance_detail'))
  },
  { immediate: true },
)
onBeforeUnmount(() => setPageHeaderTitle(''))

const flowProgress = computed(() => inst.value?.flow_progress)

const formSchema = computed(() => {
  const s = inst.value?.form_schema
  if (s && (s as FormSchema).sections) return s as FormSchema
  return null
})

const formValues = computed(() => inst.value?.variables?.form || {})

const instanceStatusLabel = computed(() =>
  formatInstanceStatus(inst.value?.status, t, inst.value?.current_node_label),
)

// 重新提交入口：口径与 MyInstancesView 一致——本人发起的非草稿实例可再次提交
// （草稿走「继续编辑」；后端 /instances/<ref>/resubmit 同样只允许发起人本人）
const canResubmit = computed(() => {
  const i = inst.value
  if (!i || i.status === 'draft') return false
  return !!auth.user && i.initiator_id === auth.user.id
})

function goResubmit() {
  const i = inst.value
  if (!i?.public_uuid || i.definition_id == null) return
  // 路由与 MyInstancesView 的行操作保持一致
  router.push({
    name: 'apply-start',
    query: {
      from: i.public_uuid,
      def: String(i.definition_id),
      title: i.definition_name || '',
    },
  })
}

const contextMeta = computed(() => ({
  id: inst.value?.id || 0,
  displayNo: inst.value?.display_no || String(inst.value?.id || ''),
  status: inst.value?.status || '',
  definitionName: inst.value?.definition_name,
  initiatorName: inst.value?.initiator_name || '',
  companyName: inst.value?.company_name || '',
  departmentName: inst.value?.department_name || '',
  departmentPath: inst.value?.apply_department_path || inst.value?.department_name || '',
  startedAt: inst.value?.started_at,
}))

async function openPrintPreview() {
  if (!formSchema.value || !inst.value) return
  printPreviewLoading.value = true
  try {
    await printPreviewRef.value?.open({
      formSchema: formSchema.value,
      formValues: formValues.value,
      definitionName: inst.value.definition_name,
      companyId: inst.value.company_id,
      excludeInstanceUuid: inst.value.public_uuid || String(route.params.uuid || ''),
      printTemplateSchema: inst.value.print_template_schema || null,
      timeline: inst.value.timeline,
      processGraph: flowProgress.value?.process_graph,
      meta: {
        ...contextMeta.value,
        printedAt: new Date().toISOString(),
        printerName: auth.user?.display_name || auth.user?.username || '',
      },
    })
  } finally {
    printPreviewLoading.value = false
  }
}

async function loadInstance() {
  loading.value = true
  loadFailed.value = false
  errorMessage.value = ''
  try {
    const res = await api.get<ApiResponse<Record<string, unknown>>>(
      `/workflow/instances/${route.params.uuid}`,
    )
    if (res.data.ok) {
      inst.value = res.data.data as typeof inst.value
      const fs = res.data.data.form_schema as FormSchema
      if (!fs?.sections) inst.value!.form_schema = DEFAULT_FORM_SCHEMA()
      void badges.refresh()
    } else {
      // 接口返回 ok=false 时同样进入错误态，避免整页空白
      loadFailed.value = true
      errorMessage.value = res.data.message || ''
      inst.value = null
    }
  } catch (e) {
    loadFailed.value = true
    errorMessage.value = e instanceof Error ? e.message : ''
    inst.value = null
  } finally {
    loading.value = false
  }
}

onMounted(loadInstance)
</script>

<style scoped>
.instance-detail {
  padding-bottom: 2rem;
}

.instance-detail-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-16);
  align-items: start;
}

@media (min-width: 1200px) {
  .instance-detail-grid {
    grid-template-columns: minmax(0, 1fr) 348px;
  }

  .instance-detail-rail {
    position: sticky;
    top: 0;
  }
}

.instance-detail-main {
  min-width: 0;
}

.instance-detail-card {
  padding: var(--app-space-18) var(--app-space-20) var(--app-space-20);
}

.instance-detail-rail {
  display: flex;
  flex-direction: column;
  gap: var(--app-space-12);
  min-width: 0;
}

.rail-actions {
  display: flex;
  justify-content: flex-end;
}

.rail-actions :deep(.arco-btn) {
  width: 100%;
}

@media (max-width: 767px) {
  .instance-detail-card {
    padding: var(--app-space-14);
  }
}

/* 单列布局（<1200px）：展开 aside，让进度面板与操作按钮成为网格直接子项，
   再用 order 把审批进度提到表单之上、操作按钮放到表单之后，
   手机用户无需滚过整张表单即可看到「卡在哪一步」 */
@media (max-width: 1199px) {
  .instance-detail-rail {
    display: contents;
  }

  .instance-detail-progress {
    order: -1;
    min-width: 0;
  }

  .rail-actions {
    order: 1;
  }
}

/* 加载失败错误卡片：与 DashboardView 的 dash-error 风格统一（danger 色 + 居中） */
.instance-detail-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--app-space-8);
  padding: var(--app-space-24) var(--app-space-16);
  text-align: center;
}

.instance-detail-error-icon {
  font-size: var(--app-font-xl);
  color: var(--danger);
}

.instance-detail-error-title {
  margin: 0;
  font-size: var(--app-font-md);
  font-weight: 600;
  color: var(--text);
}

.instance-detail-error-reason {
  margin: 0;
  font-size: var(--app-font-sm);
  color: var(--text-secondary);
  word-break: break-word;
}

.instance-detail-error-actions {
  display: flex;
  align-items: center;
  gap: var(--app-space-12);
  margin-top: var(--app-space-4);
}

.instance-detail-error-back {
  font-size: var(--app-font-sm);
  color: var(--text-tertiary);
  text-decoration: none;
  transition: color var(--dur-fast) var(--ease-out);
}

.instance-detail-error-back:hover {
  color: var(--brand-text);
}
</style>
