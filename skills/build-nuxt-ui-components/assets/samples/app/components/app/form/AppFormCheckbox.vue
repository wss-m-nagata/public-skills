<script setup lang="ts">
// チェックボックス（1つだけ）。
// する・しないを切り替える。
// 複数の中から選ぶときは、AppFormCheckboxGroup を使う。
// 共通の動作がまだないため、v-checkbox へ値を渡すだけの最小の形にしている（フロントエンド実装方針.md「6.2. Vuetifyの部品をラップする部品の作り方」）

withDefaults(
  defineProps<{
    /** 項目の名前 */
    label: string
    /** 操作できない状態にするか */
    disabled?: boolean
  }>(),
  { disabled: false },
)

/** チェックを付けているか */
const model = defineModel<boolean>({ required: true })
</script>

<template>
  <v-checkbox v-model="model" :label="label" :disabled="disabled" hide-details />
</template>
