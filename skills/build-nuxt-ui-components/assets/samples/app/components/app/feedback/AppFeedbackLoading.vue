<script setup lang="ts">
// 読み込み中は対象領域の操作を受け付けない。
// ただし、keepFocus に渡された入力部品がフォーカスしているときは、その部品までの経路を操作不可にしない。
// 操作を止める方法（読み取り専用にするなど）は、入力部品が持つ処理に任せ、この部品は呼ぶだけにする
import type { LoadingKeepTarget } from '~/types/app/feedback'

const props = withDefaults(
  defineProps<{
    loading: boolean
    label?: string
    // 読み込み中も、フォーカスを維持する入力部品
    keepFocus?: LoadingKeepTarget[]
  }>(),
  { label: undefined, keepFocus: () => [] },
)

const content = ref<HTMLElement | null>(null)
registerEscapeBlocker(toRef(props, 'loading'))
// 読み込み中に、フォーカスを維持している対象。ないときは、領域全体を操作不可にする
const keeping = ref<LoadingKeepTarget | null>(null)
// 対象の経路の兄弟として、操作不可にした要素。読み込みの終了時に戻す
let inertSiblings: HTMLElement[] = []

// 対象から領域の直下まで、経路上の各要素の兄弟を、操作不可にする（対象と、その親は、操作可能のまま）
function inertAround(element: HTMLElement) {
  let node: HTMLElement | null = element
  while (node && node !== content.value && node.parentElement) {
    const parent: HTMLElement = node.parentElement
    for (const sibling of Array.from(parent.children)) {
      if (sibling instanceof HTMLElement && sibling !== node && !sibling.inert) {
        sibling.inert = true
        inertSiblings.push(sibling)
      }
    }
    node = parent
  }
}

// 読み込みの開始と終了。画面の描画より前に、対象を決める（描画で領域全体が操作不可になり、フォーカスが外れるため）
watch(
  () => props.loading,
  (loading) => {
    if (loading) {
      const active = document.activeElement
      const target = props.keepFocus.find((candidate) => candidate.getElement() === active)
      if (!target) return
      keeping.value = target
      inertAround(active as HTMLElement)
      target.setBusy(true)
      return
    }
    keeping.value?.setBusy(false)
    keeping.value = null
    for (const element of inertSiblings) element.inert = false
    inertSiblings = []
  },
  { flush: 'sync' },
)

onBeforeUnmount(() => {
  for (const element of inertSiblings) element.inert = false
})
</script>

<template>
  <div class="loading-container" :aria-busy="loading">
    <div ref="content" :inert="loading && !keeping"><slot /></div>
    <v-overlay
      :model-value="loading"
      contained
      persistent
      no-click-animation
      class="align-center justify-center"
      :aria-label="label ?? $t('status.loading')"
    >
      <div role="status" class="d-flex align-center ga-3 pa-4 bg-surface rounded-lg">
        <v-progress-circular indeterminate color="primary" />
        <span class="app-text-body">{{ label ?? $t('status.loading') }}</span>
      </div>
    </v-overlay>
  </div>
</template>

<style scoped>
.loading-container {
  position: relative;
}
</style>
