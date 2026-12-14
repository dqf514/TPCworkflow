<template>
  <a-space wrap size="mini" @click.stop>
    <a-button size="mini" @click="emit('view', record)">{{ t('workflow.tasks_view') }}</a-button>
    <a-tooltip
      v-if="approveBlocked"
      :content="approveBlockedHint"
      position="top"
      mini
    >
      <span class="task-row-actions-disabled-wrap">
        <a-button type="primary" size="mini" disabled>
          {{ record.is_handler ? t('workflow.handle_done') : t('workflow.approve') }}
        </a-button>
      </span>
    </a-tooltip>
    <a-popconfirm
      v-else-if="record.can_quick_approve && !skipRowConfirm"
      @ok="emit('approve', record)"
    >
      <template #content>
        <div class="quick-approve-confirm">
          <div>{{ t('workflow.quick_approve_confirm') }}</div>
          <a-checkbox
            class="quick-approve-skip"
            :model-value="skipRowConfirm"
            @change="onSkipRowConfirmChange"
          >
            {{ t('workflow.quick_approve_skip_confirm') }}
          </a-checkbox>
        </div>
      </template>
      <a-button
        type="primary"
        size="mini"
        :loading="actingId === record.task_id"
      >
        {{ record.is_handler ? t('workflow.handle_done') : t('workflow.approve') }}
      </a-button>
    </a-popconfirm>
    <a-button
      v-else-if="record.can_quick_approve"
      type="primary"
      size="mini"
      :loading="actingId === record.task_id"
      @click="emit('approve', record)"
    >
      {{ record.is_handler ? t('workflow.handle_done') : t('workflow.approve') }}
    </a-button>
    <a-button
      v-else
      type="primary"
      size="mini"
      :loading="actingId === record.task_id"
      @click="emit('approve', record)"
    >
      {{ record.is_handler ? t('workflow.handle_done') : t('workflow.approve') }}
    </a-button>
    <a-button
      v-if="record.can_reject"
      size="mini"
      status="danger"
      :loading="actingId === record.task_id"
      @click="emit('reject', record)"
    >
      {{ t('workflow.reject') }}
    </a-button>
  </a-space>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { WorkflowTaskListRow } from '@/types/workflowTaskList'

const props = defineProps<{
  record: WorkflowTaskListRow
  actingId?: number | null
}>()

const emit = defineEmits<{
  approve: [WorkflowTaskListRow]
  reject: [WorkflowTaskListRow]
  view: [WorkflowTaskListRow]
}>()

const { t } = useI18n()

/**
 * 行级快速同意的「本次会话内不再询问」：
 * 勾选后本会话内后续行级同意不再弹 popconfirm（批量 modal 的二次确认不受影响）。
 * 勾选只记住偏好，当前这条仍需点确定，避免误触直接放行。
 */
const SKIP_CONFIRM_STORAGE_KEY = 'wf-skip-row-approve'
const skipRowConfirm = ref(
  typeof sessionStorage !== 'undefined'
  && sessionStorage.getItem(SKIP_CONFIRM_STORAGE_KEY) === '1',
)

function onSkipRowConfirmChange(checked: boolean | string | number) {
  skipRowConfirm.value = checked === true || checked === 'true'
  try {
    if (skipRowConfirm.value) sessionStorage.setItem(SKIP_CONFIRM_STORAGE_KEY, '1')
    else sessionStorage.removeItem(SKIP_CONFIRM_STORAGE_KEY)
  } catch {
    // sessionStorage 不可用（隐私模式等）时仅本次会话内存生效，不报错
  }
}

const approveBlocked = computed(
  () => (props.record.field_requirement_errors?.length ?? 0) > 0,
)

const approveBlockedHint = computed(() => {
  const errs = props.record.field_requirement_errors
  if (errs?.length) return errs.join('；')
  return t('workflow.approve_blocked_field_requirements')
})
</script>

<style scoped>
.task-row-actions-disabled-wrap {
  display: inline-block;
}

.quick-approve-skip {
  margin-top: var(--app-space-6);
  font-size: var(--app-font-xs);
}
</style>
