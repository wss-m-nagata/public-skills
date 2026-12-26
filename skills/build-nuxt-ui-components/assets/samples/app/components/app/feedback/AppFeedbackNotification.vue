<script setup lang="ts">
import type { NotificationKind } from '~/types/app/notification'

withDefaults(
  defineProps<{
    /** 通知の文言。 */
    message: string
    /** 色、アイコン、見出しに使う通知の種別。 */
    kind?: NotificationKind
  }>(),
  { kind: 'info' },
)

const icons: Record<NotificationKind, string> = {
  success: 'mdi-check-circle-outline',
  error: 'mdi-alert-circle',
  info: 'mdi-information-outline',
  warning: 'mdi-alert-outline',
}

const { t } = useI18n()
const labels = computed(() => ({
  success: t('notice.kinds.success'),
  error: t('notice.kinds.error'),
  info: t('notice.kinds.info'),
  warning: t('notice.kinds.warning'),
}))

/** 通知を出しているか。閉じるボタンで false にする */
const visible = defineModel<boolean>('visible', { required: true })
</script>

<template>
  <v-snackbar
    v-model="visible"
    class="app-notification"
    :class="{ 'app-notification--error': kind === 'error' }"
    location="top center"
    :color="kind === 'error' ? 'surface' : kind"
    :timeout="8000"
  >
    <div class="app-notification__content">
      <v-icon :icon="icons[kind]" :color="kind === 'error' ? 'error' : undefined" aria-hidden="true" />
      <div>
        <strong>{{ labels[kind] }}</strong>
        <div class="app-message-lines">{{ message }}</div>
      </div>
    </div>
    <template #actions>
      <v-btn icon="mdi-close" :aria-label="$t('notice.close')" @click="visible = false" />
    </template>
  </v-snackbar>
</template>

<style scoped>
/* サイドナビの幅にかかわらず、画面の左右中央に通知を表示する。 */
.app-notification {
  padding-inline: 0;
}
/* エラーの種別色を枠線に使い、文字と背景のコントラストを保つ。 */
.app-notification--error :deep(.v-snackbar__wrapper) {
  border: 1px solid rgb(var(--v-theme-error));
}
.app-notification__content {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
</style>
