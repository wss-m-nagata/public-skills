<script setup lang="ts">
// メニュー。
// ボタンなどの近くに、補助の操作を重ねて表示する。
// 開くもの（ボタンなど）と中身は、使う側がスロットで渡す。
// 中身の操作の処理は、使う側が行う。
// 共通の動作がまだないため、v-menu へ値を渡すだけの最小の形にしている（フロントエンド実装方針.md「6.2. Vuetifyの部品をラップする部品の作り方」）

const props = withDefaults(
  defineProps<{
    /** 開くものに対して、メニューを出す位置 */
    location?: 'bottom start' | 'bottom end' | 'top start' | 'top end' | 'bottom' | 'top'
    /**
     * 中身を押したときに、メニューを閉じるか。
     * 入力欄を置くときは false にする。
     */
    closeOnContentClick?: boolean
    /**
     * メニューを開いたときに、フォーカスを移す要素のid。
     * 指定しないときは、フォーカスを動かさない。
     */
    initialFocus?: string
  }>(),
  { location: 'bottom start', closeOnContentClick: false, initialFocus: undefined },
)

/** メニューを開いているか */
const isOpen = defineModel<boolean>({ default: false })
registerEscapeBlocker(isOpen)

// メニュー本体。開いたときに、フォーカスを移す先を探す範囲を得るために使う
const menu = ref<{ contentEl?: HTMLElement } | null>(null)

// 開いたとき、指定された要素が、メニューの中にあれば、フォーカスを移す
function moveFocusIn() {
  if (!props.initialFocus) return
  const target = document.getElementById(props.initialFocus)
  if (target && menu.value?.contentEl?.contains(target)) target.focus({ preventScroll: true })
}

defineSlots<{
  /**
   * メニューを開くもの。
   * 受け取った props を、開くものに v-bind で渡す。
   */
  activator: (scope: { props: Record<string, unknown> }) => unknown
  /** メニューの中身 */
  default?: () => unknown
}>()
</script>

<template>
  <v-menu
    ref="menu"
    v-model="isOpen"
    :location="location"
    :close-on-content-click="closeOnContentClick"
    @after-enter="moveFocusIn"
  >
    <template #activator="{ props: activatorProps }">
      <slot name="activator" :props="activatorProps" />
    </template>
    <slot />
  </v-menu>
</template>
