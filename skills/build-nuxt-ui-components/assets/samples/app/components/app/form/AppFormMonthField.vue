<script setup lang="ts">
import { isValidMonth } from '~/utils/app/isoDate'

// 年月（YYYY-MM）の入力欄。ラベル付き入力欄（AppFormTextField）を中に置き、年月の入力だけの動きを足す。
// 欄の値（入力中の値）と、確定した年月を分けて持つ。上下キーで続けて変えられるよう、最後の入力から少し待って、1回だけ確定する。
// 入力の途中（空や形式の誤り）の値は確定せず、欄から離れたときは、確定した年月に戻す。上限を超える年月は、上限にして確定する。
// 選べる上限や、変えてよいかどうかは、画面が決めて渡す（max、disabled）。ラベルや幅などの指定は、そのまま中の入力欄へ渡す
import type { LoadingKeepTarget } from '~/types/app/feedback'

defineOptions({ inheritAttrs: false })

const props = defineProps<{
  // 入力欄とラベルを関連付ける識別子
  id: string
  // 入力欄の名前
  label: string
  // 選べる年月の上限（YYYY-MM）。指定しない場合は、上限なし
  max?: string
}>()

// 確定した年月（YYYY-MM）。最後の入力から待ち時間がたつと、更新を知らせる
const month = defineModel<string>({ required: true })
// 欄の値（入力中の値）。入力のたびに変わる。画面が入力中の値を使わない場合は、指定しなくてよい（部品の中だけで持つ）
const draft = defineModel<string>('draft')

// 最後の入力から、確定するまでの待ち時間（ミリ秒）
const APPLY_DELAY_MS = 300

const field = ref<LoadingKeepTarget | null>(null)

// 確定した年月が変わったら（画面が今月へ戻したときなど）、欄の値も同じにする
watch(
  month,
  (value) => {
    draft.value = value
  },
  { immediate: true },
)

// 欄の値を確定する。上限を超える場合は、上限にする。変更がなければ、知らせない
function apply() {
  const value = draft.value
  if (!value || !isValidMonth(value)) return
  const next = props.max && value > props.max ? props.max : value
  draft.value = next
  if (next !== month.value) month.value = next
}

// 入力のたびに、待ち時間をやり直す。入力の途中（空や形式の誤り）と、変更がないときは、確定しない
let timer: ReturnType<typeof setTimeout> | undefined
watch(draft, (value) => {
  clearTimeout(timer)
  if (!value || !isValidMonth(value) || value === month.value) return
  timer = setTimeout(apply, APPLY_DELAY_MS)
})
onBeforeUnmount(() => clearTimeout(timer))

// 欄から離れたとき、入力の途中（空や形式の誤り）の値は、確定した年月に戻す
function onBlur() {
  if (!draft.value || !isValidMonth(draft.value)) draft.value = month.value
}

// ローディング部品が、フォーカス維持の対象として使う窓口。中の入力欄のものを、そのまま公開する
defineExpose<LoadingKeepTarget>({
  getElement: () => field.value?.getElement() ?? null,
  setBusy: (busy: boolean) => field.value?.setBusy(busy),
})
</script>

<template>
  <AppFormTextField
    :id="id"
    ref="field"
    v-model="draft"
    v-bind="$attrs"
    :label="label"
    type="month"
    :max="max"
    @blur="onBlur"
  />
</template>
