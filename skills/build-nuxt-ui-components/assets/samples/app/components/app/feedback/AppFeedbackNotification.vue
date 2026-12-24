<script setup lang="ts">
defineProps<{
  /** 通知の文言 */
  message: string
}>()

/** 通知を出しているか。閉じるボタンで false にする */
const visible = defineModel<boolean>('visible', { required: true })
</script>

<template>
  <v-snackbar v-model="visible" class="app-notification" location="top center" :timeout="4000">
    <span class="app-message-lines" role="status">{{ message }}</span>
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
</style>
