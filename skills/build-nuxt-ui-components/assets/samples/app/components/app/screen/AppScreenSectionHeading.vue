<script setup lang="ts">
// 配置先に合わせて見出し階層を指定する。
withDefaults(defineProps<{ id: string; title: string; level?: 2 | 3 }>(), { level: 2 })
</script>

<template>
  <div class="app-section-heading">
    <component
      :is="`h${level}`"
      :id="id"
      :class="level === 2 ? 'app-text-section-title' : 'app-text-subsection-title'"
      >{{ title }}</component
    >
  </div>
</template>

<style scoped>
/* AppScreenSectionHeading：背景付き見出しと区切り線を表示する。 */
.app-section-heading {
  display: flex;
  align-items: end;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.app-section-heading > * {
  margin: 0;
  padding: 4px 12px;
  min-width: 110px;
  background-color: rgba(var(--v-border-color), 0.08);
}
</style>
