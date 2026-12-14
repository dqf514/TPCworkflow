<template>
  <a-modal
    v-model:visible="visible"
    :title="t('finance.export_modal_title')"
    :ok-loading="submitting"
    :ok-text="t('finance.export_voucher_btn')"
    :cancel-text="t('common.cancel')"
    :width="560"
    unmount-on-close
    @before-ok="handleSubmit"
    @cancel="handleCancel"
  >
    <p class="finance-export-desc">
      {{ t('finance.export_modal_desc') }}
    </p>

    <a-form layout="vertical" :model="form">
      <a-form-item field="profileId" :label="t('finance.export_profile_label')" required>
        <a-select
          v-model="form.profileId"
          :options="profileOpts"
          :placeholder="t('finance.export_profile_ph')"
          @change="onProfileChange"
        />
      </a-form-item>

      <template v-if="activeProfile">
        <p v-if="activeProfile.description" class="profile-hint">{{ activeProfile.description }}</p>
        <a-form-item
          v-for="field in activeProfile.options"
          :key="field.key"
          :field="`options.${field.key}`"
          :label="field.label"
          :required="field.required && field.type !== 'switch'"
        >
          <a-switch
            v-if="field.type === 'switch'"
            v-model="form.options[field.key]"
          />
          <a-input
            v-else
            v-model="form.options[field.key]"
            :placeholder="field.placeholder || ''"
            allow-clear
          />
          <div v-if="field.hint" class="field-hint">{{ field.hint }}</div>
        </a-form-item>
      </template>
    </a-form>
  </a-modal>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Message } from '@arco-design/web-vue'
import { api, type ApiResponse } from '@/api/client'
import { downloadBlob, parseContentDispositionFilename } from '@/utils/downloadBlob'
import { formatDateTime } from '@/utils/dateTime'

const { t } = useI18n()

export interface FinanceExportOptionField {
  key: string
  label: string
  type: 'text' | 'switch'
  required?: boolean
  default?: string | boolean
  placeholder?: string
  hint?: string
}

export interface FinanceExportProfile {
  id: string
  name: string
  description?: string
  options: FinanceExportOptionField[]
  source?: string
}

const props = defineProps<{
  sectorId?: number
  instanceIds?: number[]
}>()

const visible = defineModel<boolean>('visible', { default: false })

const profiles = ref<FinanceExportProfile[]>([])
const submitting = ref(false)
const form = reactive({
  profileId: '',
  options: {} as Record<string, string | boolean>,
})

const profileOpts = computed(() =>
  profiles.value.map((p) => ({
    label: p.source === 'custom' ? t('finance.profile_custom', { name: p.name }) : p.name,
    value: p.id,
  })),
)

const activeProfile = computed(() =>
  profiles.value.find((p) => p.id === form.profileId),
)

function resetOptions(profile: FinanceExportProfile | undefined) {
  form.options = {}
  if (!profile) return
  for (const field of profile.options || []) {
    if (field.type === 'switch') {
      form.options[field.key] = Boolean(field.default)
    } else {
      form.options[field.key] = String(field.default ?? '')
    }
  }
}

function onProfileChange(id: string) {
  resetOptions(profiles.value.find((p) => p.id === id))
}

async function loadProfiles() {
  const params = props.sectorId ? { sector_id: props.sectorId } : undefined
  const res = (await api.get('/workflow/finance-export/profiles', { params })) as {
    data: ApiResponse<(FinanceExportProfile & { source?: string })[]>
  }
  if (res.data.ok) {
    profiles.value = res.data.data
    if (!form.profileId && profiles.value.length) {
      form.profileId = profiles.value[0].id
      resetOptions(profiles.value[0])
    }
  }
}

watch(visible, (v) => {
  if (v) void loadProfiles()
})

async function handleSubmit() {
  if (!props.sectorId) {
    Message.warning(t('finance.select_sector_ph'))
    return false
  }
  if (!props.instanceIds?.length) {
    Message.warning(t('finance.select_flows_ph'))
    return false
  }
  if (!form.profileId) {
    Message.warning(t('finance.select_profile_ph'))
    return false
  }
  const profile = activeProfile.value
  if (profile) {
    for (const field of profile.options) {
      if (!field.required || field.type === 'switch') continue
      const val = form.options[field.key]
      if (val == null || String(val).trim() === '') {
        Message.warning(t('finance.fill_field_required', { label: field.label }))
        return false
      }
    }
  }

  submitting.value = true
  try {
    const res = await api.post(
      '/workflow/finance-export/export',
      {
        sector_id: props.sectorId,
        instance_ids: props.instanceIds,
        profile_id: form.profileId,
        options: form.options,
      },
      { responseType: 'blob', timeout: 120000 },
    )
    const blob = res.data as Blob
    const contentType = String(res.headers['content-type'] || '')
    if (contentType.includes('application/json')) {
      const text = await blob.text()
      let msg = t('finance.export_failed')
      try {
        const body = JSON.parse(text) as { message?: string }
        if (body.message) msg = body.message
      } catch {
        if (text) msg = text
      }
      Message.error(msg)
      return false
    }
    const profileName = profile?.name || form.profileId
    const fallback = `${t('finance.export_file_prefix')}_${profileName}_${formatDateTime(new Date().toISOString()).replace(/[:\s]/g, '')}.xlsx`
    const fname = parseContentDispositionFilename(res.headers['content-disposition']) || fallback
    downloadBlob(blob, fname)
    Message.success(t('finance.export_success'))
    visible.value = false
    return true
  } catch (err) {
    Message.error(err instanceof Error ? err.message : t('finance.export_failed'))
    return false
  } finally {
    submitting.value = false
  }
}

function handleCancel() {
  visible.value = false
}
</script>

<style scoped>
.finance-export-desc {
  margin: 0 0 var(--app-space-12);
  font-size: var(--app-font-sm);
  color: var(--text-secondary);
  line-height: 1.5;
}

.profile-hint {
  margin: calc(var(--app-space-4) * -1) 0 var(--app-space-12);
  font-size: var(--app-font-xs);
  color: var(--text-tertiary);
}

.field-hint {
  margin-top: var(--app-space-4);
  font-size: var(--app-font-xs);
  color: var(--text-tertiary);
}
</style>
