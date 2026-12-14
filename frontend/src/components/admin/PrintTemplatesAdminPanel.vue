<template>
  <a-card class="settings-card" :bordered="false">
    <div class="flex flex-wrap justify-between gap-2 mb-3">
      <p class="text-sm text-gray-500 m-0">{{ t('print.admin_desc') }}</p>
      <a-button type="primary" @click="openEdit()">{{ t('print.new_template') }}</a-button>
    </div>

    <a-table :data="rows" :loading="loading" row-key="id" :pagination="false">
      <template #columns>
        <a-table-column :title="t('print.col_code')" data-index="code" :width="160" />
        <a-table-column :title="t('print.col_name')" data-index="name" />
        <a-table-column :title="t('print.col_category')" data-index="category" :width="100" />
        <a-table-column :title="t('print.col_status')" :width="88">
          <template #cell="{ record }">
            <a-tag :color="record.is_active ? 'green' : 'gray'">
              {{ record.is_active ? t('print.enabled') : t('print.disabled') }}
            </a-tag>
          </template>
        </a-table-column>
        <a-table-column :title="t('print.col_type')" :width="88">
          <template #cell="{ record }">
            <a-tag v-if="record.is_builtin" color="arcoblue">{{ t('print.builtin') }}</a-tag>
            <span v-else>{{ t('print.custom') }}</span>
          </template>
        </a-table-column>
        <a-table-column :title="t('print.col_actions')" :width="220">
          <template #cell="{ record }">
            <a-space>
              <a-button size="mini" @click="openEdit(record)">{{ t('common.edit') }}</a-button>
              <a-button size="mini" @click="openClone(record)">{{ t('print.clone') }}</a-button>
              <a-popconfirm
                v-if="!record.is_builtin"
                :content="t('print.delete_confirm')"
                @ok="removeRow(record.id)"
              >
                <a-button size="mini" status="danger">{{ t('common.delete') }}</a-button>
              </a-popconfirm>
            </a-space>
          </template>
        </a-table-column>
      </template>
    </a-table>

    <a-modal
      v-model:visible="modalVisible"
      :title="edit.id ? t('print.edit_title', { name: edit.name }) : t('print.create_title')"
      :width="1080"
      :ok-text="t('common.save')"
      :ok-loading="saving"
      unmount-on-close
      @ok="save"
    >
      <a-tabs v-model:active-key="editTab">
        <a-tab-pane key="basic" :title="t('print.tab_basic')">
          <a-form :model="edit" layout="vertical">
            <a-row :gutter="12">
              <a-col :span="8">
                <a-form-item field="code" :label="t('print.field_code')" required>
                  <a-input v-model="edit.code" :disabled="!!edit.id && edit.is_builtin" placeholder="debit_note_imc" />
                </a-form-item>
              </a-col>
              <a-col :span="8">
                <a-form-item field="name" :label="t('print.field_name')" required>
                  <a-input v-model="edit.name" />
                </a-form-item>
              </a-col>
              <a-col :span="8">
                <a-form-item field="is_active" :label="t('print.enabled')">
                  <a-switch v-model="edit.is_active" />
                </a-form-item>
              </a-col>
            </a-row>
            <a-form-item field="description" :label="t('print.description')">
              <a-input v-model="edit.description" />
            </a-form-item>
            <a-row :gutter="12">
              <a-col :span="8">
                <a-form-item field="schema.page.size" :label="t('print.field_page_size')">
                  <a-select v-model="edit.schema.page!.size">
                    <a-option value="A4">A4</a-option>
                    <a-option value="A3">A3</a-option>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col :span="8">
                <a-form-item field="schema.page.orientation" :label="t('print.field_orientation')">
                  <a-select v-model="edit.schema.page!.orientation">
                    <a-option value="portrait">{{ t('print.orientation_portrait') }}</a-option>
                    <a-option value="landscape">{{ t('print.orientation_landscape') }}</a-option>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col :span="8">
                <a-form-item field="schema.page.marginMm" :label="t('print.field_margin')">
                  <a-input-number v-model="edit.schema.page!.marginMm" :min="5" :max="30" />
                </a-form-item>
              </a-col>
            </a-row>
          </a-form>
        </a-tab-pane>

        <a-tab-pane key="assets" :title="t('print.tab_assets')">
          <a-row :gutter="16">
            <a-col :span="12">
              <a-form-item field="schema.assets.logo.url" :label="t('print.field_logo_url')">
                <a-input v-model="edit.schema.assets!.logo!.url" :placeholder="t('print.logo_url_ph')" />
              </a-form-item>
              <a-form-item field="schema.assets.logo.widthMm" :label="t('print.field_logo_width')">
                <a-input-number v-model="edit.schema.assets!.logo!.widthMm" :min="10" :max="80" />
              </a-form-item>
              <input ref="logoInput" type="file" accept="image/*" class="hidden" @change="onLogoFile" />
              <a-button size="small" :loading="logoUploading" @click="logoInput?.click()">{{ t('print.upload_logo') }}</a-button>
            </a-col>
            <a-col :span="12">
              <a-form-item field="schema.assets.seal.url" :label="t('print.field_seal_url')">
                <a-input v-model="edit.schema.assets!.seal!.url" placeholder="uploads/attachments/seal.png" />
              </a-form-item>
              <a-form-item field="schema.assets.seal.widthMm" :label="t('print.field_seal_width')">
                <a-input-number v-model="edit.schema.assets!.seal!.widthMm" :min="10" :max="80" />
              </a-form-item>
              <input ref="sealInput" type="file" accept="image/*" class="hidden" @change="onSealFile" />
              <a-button size="small" :loading="sealUploading" @click="sealInput?.click()">{{ t('print.upload_seal') }}</a-button>
            </a-col>
          </a-row>
        </a-tab-pane>

        <a-tab-pane key="content" :title="t('print.tab_content')">
          <a-collapse :default-active-key="['company', 'table', 'bank', 'email']">
            <a-collapse-item key="company" :header="t('print.block_company')">
              <a-textarea
                v-model="blocks.company_info.content"
                :auto-size="{ minRows: 4, maxRows: 8 }"
                :placeholder="t('print.company_content_ph')"
              />
            </a-collapse-item>
            <a-collapse-item key="table" :header="t('print.block_particulars')">
              <a-row :gutter="12" class="mb-2">
                <a-col :span="8">
                  <a-input v-model="blocks.particulars_table.title" :placeholder="t('print.particulars_title_ph')" />
                </a-col>
                <a-col :span="8">
                  <a-input v-model="blocks.particulars_table.currencyLabel" placeholder="USD ($)" />
                </a-col>
                <a-col :span="8">
                  <a-input v-model="blocks.particulars_table.fieldKey" :placeholder="t('print.particulars_field_key_ph')" />
                </a-col>
              </a-row>
              <div v-for="(col, ci) in blocks.particulars_table.columns || []" :key="ci" class="col-row">
                <a-input v-model="col.header" :placeholder="t('print.column_header_ph')" style="width: 140px" />
                <a-input v-model="col.key" :placeholder="t('print.column_key_ph')" style="width: 120px" />
                <a-input v-model="col.width" placeholder="42%" style="width: 80px" />
                <a-button size="mini" status="danger" @click="removeColumn(ci)">{{ t('common.delete') }}</a-button>
              </div>
              <a-button size="mini" class="mt-2" @click="addColumn">{{ t('print.add_column') }}</a-button>
            </a-collapse-item>
            <a-collapse-item key="bank" :header="t('print.block_payment')">
              <p class="hint">{{ t('print.payment_hint') }}</p>
              <div v-for="(item, i) in blocks.payment_advice.left || []" :key="`bl-${i}`" class="kv-row">
                <a-input v-model="item.label" :placeholder="t('print.kv_label_ph')" style="width: 120px" />
                <a-input v-model="item.value" :placeholder="t('print.kv_value_ph')" />
                <a-button size="mini" status="danger" @click="removeKv('left', i)">{{ t('common.delete') }}</a-button>
              </div>
              <a-button size="mini" @click="addKv('left')">{{ t('print.add_left_row') }}</a-button>
              <a-divider />
              <div v-for="(item, i) in blocks.payment_advice.right || []" :key="`br-${i}`" class="kv-row">
                <a-input v-model="item.label" :placeholder="t('print.kv_label_ph')" style="width: 120px" />
                <a-input v-model="item.fieldKey" :placeholder="t('print.kv_field_key_ph')" />
                <a-button size="mini" status="danger" @click="removeKv('right', i)">{{ t('common.delete') }}</a-button>
              </div>
              <a-button size="mini" @click="addKv('right')">{{ t('print.add_right_row') }}</a-button>
            </a-collapse-item>
            <a-collapse-item key="sign" :header="t('print.block_sign')">
              <div v-for="(line, i) in blocks.seal_sign.lines || []" :key="i" class="kv-row">
                <a-input v-model="blocks.seal_sign.lines![i]" />
              </div>
              <a-button size="mini" @click="blocks.seal_sign.lines!.push('')">{{ t('print.add_sign_line') }}</a-button>
            </a-collapse-item>
          </a-collapse>
        </a-tab-pane>

        <a-tab-pane key="email" :title="t('print.tab_email')">
          <a-radio-group v-model="emailLang" type="button" class="mb-3">
            <a-radio value="en">English</a-radio>
            <a-radio value="zh">中文</a-radio>
          </a-radio-group>
          <a-form :model="edit" layout="vertical">
            <a-form-item :field="`schema.emailTemplates.${emailLang}.subject`" :label="t('print.email_subject')">
              <a-input v-model="currentEmail.subject" placeholder="Debit Note {{debit_note_no}}" />
            </a-form-item>
            <a-form-item :field="`schema.emailTemplates.${emailLang}.greeting`" :label="t('print.email_greeting')">
              <a-input v-model="currentEmail.greeting" placeholder="Dear {{recipient_name}}," />
            </a-form-item>
            <a-form-item :field="`schema.emailTemplates.${emailLang}.body`" :label="t('print.email_body')">
              <a-textarea v-model="currentEmail.body" :auto-size="{ minRows: 6, maxRows: 12 }" />
            </a-form-item>
            <a-alert type="info">
              {{ t('print.email_placeholder_prefix') }}{{placeholderHint}}
            </a-alert>
          </a-form>
        </a-tab-pane>

        <a-tab-pane key="preview" :title="t('print.tab_preview')">
          <div class="preview-frame">
            <ConfigurablePrintSheet
              v-if="edit.schema"
              :template-schema="edit.schema"
              :model-value="sampleData"
            />
          </div>
        </a-tab-pane>
      </a-tabs>
    </a-modal>

    <a-modal v-model:visible="cloneVisible" :title="t('print.clone_title')" @ok="doClone">
      <a-form :model="cloneForm" layout="vertical">
        <a-form-item field="code" :label="t('print.clone_new_code')" required>
          <a-input v-model="cloneForm.code" />
        </a-form-item>
        <a-form-item field="name" :label="t('print.clone_new_name')" required>
          <a-input v-model="cloneForm.name" />
        </a-form-item>
      </a-form>
    </a-modal>
  </a-card>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { api, type ApiResponse } from '@/api/client'
import ConfigurablePrintSheet from '@/components/print/ConfigurablePrintSheet.vue'
import type { PrintDetailColumn, PrintFieldItem, PrintTemplateRow, PrintTemplateSchema } from '@/types/printTemplate'
import { DEFAULT_PRINT_TEMPLATE_SCHEMA } from '@/types/printTemplate'

const { t } = useI18n()

const loading = ref(false)
const saving = ref(false)
const rows = ref<PrintTemplateRow[]>([])
const modalVisible = ref(false)
const editTab = ref('basic')
const logoInput = ref<HTMLInputElement | null>(null)
const sealInput = ref<HTMLInputElement | null>(null)
const logoUploading = ref(false)
const sealUploading = ref(false)
const sampleData = ref<Record<string, unknown>>({})
const emailLang = ref('en')
const cloneVisible = ref(false)
const cloneSourceId = ref(0)
const cloneForm = reactive({ code: '', name: '' })

const edit = reactive({
  id: 0,
  code: '',
  name: '',
  description: '',
  category: 'invoice',
  is_builtin: false,
  is_active: true,
  schema: DEFAULT_PRINT_TEMPLATE_SCHEMA() as PrintTemplateSchema,
})

const placeholderHint = '{{debit_note_no}} {{re_subject}} {{issue_date}} {{total_amount}} {{currency}} {{recipient_name}} {{company_name}}'

const blocks = computed(() => {
  const b = edit.schema.blocks || {}
  if (!b.company_info) b.company_info = { type: 'richtext', content: '', align: 'right' }
  if (!b.particulars_table) {
    b.particulars_table = {
      type: 'detail_table',
      fieldKey: 'particulars',
      title: 'PARTICULARS',
      currencyLabel: 'USD ($)',
      columns: [],
      showTotal: true,
      totalLabel: 'Total',
      totalFieldKey: 'total_amount',
    }
  }
  if (!b.payment_advice) b.payment_advice = { type: 'kv_section', showDivider: true, left: [], right: [] }
  if (!b.seal_sign) b.seal_sign = { type: 'signature', showSeal: true, lines: [] }
  if (!edit.schema.assets) edit.schema.assets = { logo: {}, seal: {} }
  if (!edit.schema.assets.logo) edit.schema.assets.logo = {}
  if (!edit.schema.assets.seal) edit.schema.assets.seal = {}
  if (!edit.schema.page) edit.schema.page = { size: 'A4', orientation: 'portrait', marginMm: 10 }
  if (!edit.schema.emailTemplates) edit.schema.emailTemplates = { en: {}, zh: {} }
  edit.schema.blocks = b
  return b
})

const currentEmail = computed({
  get() {
    if (!edit.schema.emailTemplates) edit.schema.emailTemplates = {}
    if (!edit.schema.emailTemplates[emailLang.value]) {
      edit.schema.emailTemplates[emailLang.value] = { subject: '', greeting: '', body: '' }
    }
    return edit.schema.emailTemplates[emailLang.value]!
  },
  set(v) {
    if (!edit.schema.emailTemplates) edit.schema.emailTemplates = {}
    edit.schema.emailTemplates[emailLang.value] = v
  },
})

async function load() {
  loading.value = true
  try {
    const res = await api.get<ApiResponse<PrintTemplateRow[]>>('/admin/print-templates')
    if (res.data.ok) rows.value = res.data.data
  } finally {
    loading.value = false
  }
}

async function loadSample() {
  const res = await api.get<ApiResponse<Record<string, unknown>>>('/print-templates/sample-data')
  if (res.data.ok) sampleData.value = res.data.data
}

function resetEdit() {
  edit.id = 0
  edit.code = ''
  edit.name = ''
  edit.description = ''
  edit.category = 'custom'
  edit.is_builtin = false
  edit.is_active = true
  edit.schema = DEFAULT_PRINT_TEMPLATE_SCHEMA()
}

async function openEdit(row?: PrintTemplateRow) {
  resetEdit()
  editTab.value = 'basic'
  if (row?.id) {
    const res = await api.get<ApiResponse<PrintTemplateRow>>(`/admin/print-templates/${row.id}`)
    if (!res.data.ok) return
    const d = res.data.data
    edit.id = d.id
    edit.code = d.code
    edit.name = d.name
    edit.description = d.description || ''
    edit.category = d.category || 'custom'
    edit.is_builtin = !!d.is_builtin
    edit.is_active = d.is_active !== false
    edit.schema = JSON.parse(JSON.stringify(d.schema || DEFAULT_PRINT_TEMPLATE_SCHEMA()))
  }
  modalVisible.value = true
}

function openClone(row: PrintTemplateRow) {
  cloneSourceId.value = row.id
  cloneForm.code = `${row.code}_copy`
  cloneForm.name = t('print.copy_name', { name: row.name })
  cloneVisible.value = true
}

async function doClone() {
  await api.post(`/admin/print-templates/${cloneSourceId.value}/clone`, {
    code: cloneForm.code.trim(),
    name: cloneForm.name.trim(),
  })
  Message.success(t('print.template_cloned'))
  cloneVisible.value = false
  await load()
}

async function save() {
  saving.value = true
  try {
    const payload = {
      code: edit.code.trim(),
      name: edit.name.trim(),
      description: edit.description,
      category: edit.category,
      is_active: edit.is_active,
      schema: edit.schema,
    }
    if (edit.id) {
      await api.put(`/admin/print-templates/${edit.id}`, payload)
    } else {
      await api.post('/admin/print-templates', payload)
    }
    Message.success(t('print.template_saved'))
    modalVisible.value = false
    await load()
  } catch (e) {
    Message.error(e instanceof Error ? e.message : t('common.save_failed'))
  } finally {
    saving.value = false
  }
}

async function removeRow(id: number) {
  await api.delete(`/admin/print-templates/${id}`)
  Message.success(t('print.template_deleted'))
  await load()
}

function addColumn() {
  const cols = blocks.value.particulars_table.columns || []
  cols.push({ key: '', header: '', width: '20%' } as PrintDetailColumn)
  blocks.value.particulars_table.columns = cols
}

function removeColumn(i: number) {
  blocks.value.particulars_table.columns?.splice(i, 1)
}

function addKv(side: 'left' | 'right') {
  const list = side === 'left' ? blocks.value.payment_advice.left : blocks.value.payment_advice.right
  if (!list) {
    if (side === 'left') blocks.value.payment_advice.left = []
    else blocks.value.payment_advice.right = []
  }
  ;(side === 'left' ? blocks.value.payment_advice.left : blocks.value.payment_advice.right)!.push({
    label: '',
    value: '',
  } as PrintFieldItem)
}

function removeKv(side: 'left' | 'right', i: number) {
  if (side === 'left') blocks.value.payment_advice.left?.splice(i, 1)
  else blocks.value.payment_advice.right?.splice(i, 1)
}

async function uploadImage(file: File, target: 'logo' | 'seal') {
  const fd = new FormData()
  fd.append('file', file)
  const loadingRef = target === 'logo' ? logoUploading : sealUploading
  loadingRef.value = true
  try {
    const res = await api.post<ApiResponse<{ path?: string; url?: string }>>('/uploads/attachments', fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    if (res.data.ok) {
      const path = res.data.data.path || res.data.data.url || ''
      if (target === 'logo') edit.schema.assets!.logo!.url = path
      else edit.schema.assets!.seal!.url = path
      Message.success(t('print.upload_success'))
    }
  } catch (e) {
    Message.error(e instanceof Error ? e.message : t('common.upload_failed'))
  } finally {
    loadingRef.value = false
  }
}

function onLogoFile(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) void uploadImage(f, 'logo')
  ;(e.target as HTMLInputElement).value = ''
}

function onSealFile(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) void uploadImage(f, 'seal')
  ;(e.target as HTMLInputElement).value = ''
}

watch(modalVisible, (v) => {
  if (v && !Object.keys(sampleData.value).length) void loadSample()
})

onMounted(() => {
  void load()
  void loadSample()
})
</script>

<style scoped>
.hidden {
  display: none;
}
.col-row,
.kv-row {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-8);
  margin-bottom: var(--app-space-8);
  align-items: center;
}
.preview-frame {
  border: 1px solid var(--border);
  background: var(--surface-muted);
  padding: var(--app-space-12);
  max-height: 70vh;
  overflow: auto;
}
.hint {
  font-size: var(--app-font-xs);
  color: var(--text-secondary);
  margin-bottom: var(--app-space-8);
}
</style>
