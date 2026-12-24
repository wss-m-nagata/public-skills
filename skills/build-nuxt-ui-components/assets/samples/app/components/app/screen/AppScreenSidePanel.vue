<script setup lang="ts">
// パネル本文と操作ボタンは画面から受け取る。
defineProps<{ title: string }>()
</script>

<template>
  <v-card class="app-side-panel">
    <v-card-title class="app-side-panel__title"
      ><h2 class="app-text-section-title">{{ title }}</h2></v-card-title
    >
    <v-card-text class="app-side-panel__content"><slot /></v-card-text>
    <v-card-actions class="app-side-panel__actions"><slot name="actions" /></v-card-actions>
  </v-card>
</template>

<style scoped>
/* AppScreenSidePanel：本文をスクロールし、見出しと操作を固定する。 */
.app-side-panel {
  height: 100%;
  display: flex;
  flex-direction: column;
}
.app-side-panel__title {
  padding-block: 10px;
}

/* パネル内の各領域の左右の基準線をそろえる。 */
.app-side-panel__title,
.app-side-panel__content,
.app-side-panel__actions {
  padding-inline: var(--app-content-padding-inline);
}
.app-side-panel__title h2 {
  margin: 0;
}
.app-side-panel__content {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
}
.app-side-panel__actions {
  flex: none;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  padding-block: 12px;
  gap: 8px;
  background: rgb(var(--v-theme-surface));
}
</style>
