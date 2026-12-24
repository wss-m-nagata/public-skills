<script setup lang="ts">
// スライダー。
// つまみを動かして、範囲の中の数値を選ぶ。
// 値の変更が重い処理につながる画面のため、つまみを離したときに end を知らせる。
// 値を使う処理は、使う側が行う。

withDefaults(
  defineProps<{
    /** 項目の名前 */
    label: string
    /** 選べる最小の値 */
    min: number
    /** 選べる最大の値 */
    max: number
    /** 値の刻み */
    step?: number
  }>(),
  { step: 1 },
)

/** 選んでいる値 */
const model = defineModel<number>({ required: true })

const emit = defineEmits<{
  /** つまみを離したとき（マウスを離したとき、キーを離したとき） */
  end: []
}>()

/**
 * end を知らせる。
 * つまみを離したときに呼ぶ。
 */
function onSliderRelease() {
  emit('end')
}
</script>

<template>
  <!-- v-slider の end はマウスを離したときだけ届くため、キーボードの操作は keyup で受ける -->
  <v-slider
    v-model="model"
    :label="label"
    :min="min"
    :max="max"
    :step="step"
    hide-details
    @end="onSliderRelease"
    @keyup="onSliderRelease"
  />
</template>
