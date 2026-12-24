<script setup lang="ts">
// 処理中の帯。
// 画面の一部で処理していることを、細い帯で示す。
// 操作は止めない（止めるときは AppFeedbackLoading を使う）。
// 共通の動作がまだないため、v-progress-linear へ値を渡すだけの最小の形にしている（フロントエンド実装方針.md「6.2. Vuetifyの部品をラップする部品の作り方」）

defineProps<{
  /**
   * 処理しているか。
   * 処理していないときは、帯を出さない。
   */
  active: boolean
}>()
</script>

<template>
  <v-progress-linear v-if="active" indeterminate color="primary" />
</template>
