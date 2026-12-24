<script setup lang="ts">
// リンクの属性とアクセスキーを実際のリンクに渡す。
defineOptions({ inheritAttrs: false })
defineProps<{ to: string; accessKey?: string }>()
</script>

<template>
  <NuxtLink
    :to="to"
    v-bind="$attrs"
    :accesskey="accessKey"
    :aria-keyshortcuts="accessKey ? `Alt+${accessKey.toUpperCase()}` : undefined"
  >
    <slot /><template v-if="accessKey">（{{ accessKey.toUpperCase() }}）</template>
  </NuxtLink>
</template>
