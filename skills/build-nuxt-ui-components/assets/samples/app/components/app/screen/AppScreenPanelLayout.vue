<script setup lang="ts">
import type { ComponentPublicInstance } from 'vue'

const props = withDefaults(
  defineProps<{
    // パネルを表示するときに本体の幅を狭める。
    open: boolean
    // パネルの幅を12カラムのうちの数で指定する。
    panelCols?: 3 | 4 | 6
    // 本体とパネルを利用可能な高さの中でスクロールする。
    scrollable?: boolean
    // パネルを開いたときにフォーカスを移す要素のid。指定しない場合は、フォーカスを動かさない
    initialFocus?: string
  }>(),
  { panelCols: 4, initialFocus: undefined },
)
const emit = defineEmits<{ close: [] }>()
const root = ref<ComponentPublicInstance | null>(null)

// 重ねて開くもの（ダイアログ、読み込み中）や、メニューが開いている場合は、その操作を優先する。
function onKeydown(event: KeyboardEvent, blocked: boolean) {
  if (
    blocked ||
    event.key !== 'Escape' ||
    !props.open ||
    event.defaultPrevented ||
    isEscapeBlocked(event)
  ) {
    return
  }
  const element = root.value?.$el as HTMLElement | undefined
  if (element?.closest('[inert]')) {
    return
  }
  event.preventDefault()
  emit('close')
}

useLayerKeydown(onKeydown)

// 画面が移す先を指定したときだけ、パネルを開いたときにフォーカスを移し、閉じたときに、開く前の要素へ戻す。
// 選択に合わせて内容が変わるパネルで、フォーカスを奪わないよう、指定がなければ動かさない
const panelColumn = ref<ComponentPublicInstance | null>(null)
let opener: HTMLElement | null = null
let moved = false
watch(
  () => props.open,
  async (isOpen) => {
    if (isOpen) {
      if (!props.initialFocus) return
      opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
      await nextTick()
      const target = document.getElementById(props.initialFocus)
      const panel = panelColumn.value?.$el as HTMLElement | undefined
      if (target && panel?.contains(target)) {
        target.focus({ preventScroll: true })
        moved = true
      }
      return
    }
    // 閉じたとき。フォーカスが、閉じたパネルの中にあった（なくなった）ときだけ、元の要素へ戻す
    if (!moved) return
    moved = false
    await nextTick()
    const active = document.activeElement
    if ((!active || active === document.body) && opener?.isConnected)
      opener.focus({ preventScroll: true })
    opener = null
  },
)
</script>

<template>
  <v-row ref="root" class="panel-layout" :class="{ 'panel-layout--scrollable': scrollable }">
    <v-col :cols="open ? 12 - panelCols : 12" class="panel-layout__body">
      <slot />
    </v-col>
    <v-col v-if="open" ref="panelColumn" :cols="panelCols" class="side-panel">
      <slot name="panel" />
    </v-col>
  </v-row>
</template>

<style scoped>
/* 階層管理では本体とパネルをパンくずの下で個別にスクロールする。 */
.panel-layout--scrollable {
  --v-col-gap-x: 0px;
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
}

.panel-layout--scrollable .panel-layout__body,
.panel-layout--scrollable .side-panel {
  height: 100%;
  min-height: 0;
  overflow: auto;
}

/* 本体の左右の内側に余白を取り、フォーカス枠を表示する。 */
.panel-layout--scrollable .panel-layout__body {
  display: flex;
  flex-direction: column;
  padding: 8px var(--app-content-padding-inline);
}

/* 他画面では本体のスクロール中もパネルを見える位置に保つ。 */
.side-panel {
  position: sticky;
  top: 64px;
  align-self: flex-start;
}

.panel-layout--scrollable .side-panel {
  position: static;
  align-self: stretch;
  overflow: hidden;
  /* パネルの右端を業務エリアの外周から20px離す。 */
  padding-inline-end: var(--app-content-padding-inline);
}
</style>
