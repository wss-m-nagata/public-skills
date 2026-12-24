<script setup lang="ts">
// ボタン。Vuetifyのボタン（v-btn）のpropsとslotsを渡し、クリックは部品で受けて通知する。
// 規約で定めたファンクションキーか、アクセスキー（Alt＋文字）を、shortcutで指定すると、
// ボタンの文字の末尾に、押すキー（ファンクションキーは「（F3）」、アクセスキーは文字だけの「（N）」）を付け、
// aria-keyshortcuts を付け、そのキーを押したときに、ボタンを押す。
// 1つのボタンに割り当てるキーは1つのため、ファンクションキーとアクセスキーは、同じshortcutで指定する
import { Text, createTextVNode } from 'vue'
import type { VBtn } from 'vuetify/components'

// 割り当てられるファンクションキー（components.md「アクセスキー」）
type FunctionKey = 'F2' | 'F3' | 'F4' | 'F6' | 'F8' | 'F12'
// 割り当てられるアクセスキー（Alt＋英字の大文字で書く）。
// Chrome・Edgeの操作と競合するAlt＋D、E、F、Gは、割り当てない（components.md「アクセスキー」）
type AccessLetter =
  | 'A'
  | 'B'
  | 'C'
  | 'H'
  | 'I'
  | 'J'
  | 'K'
  | 'L'
  | 'M'
  | 'N'
  | 'O'
  | 'P'
  | 'Q'
  | 'R'
  | 'S'
  | 'T'
  | 'U'
  | 'V'
  | 'W'
  | 'X'
  | 'Y'
  | 'Z'
type AccessKey = `Alt+${AccessLetter}`
type ShortcutKey = FunctionKey | AccessKey

defineOptions({ inheritAttrs: false })

const props = defineProps<{
  // 割り当てるファンクションキーか、アクセスキー。指定しない場合は、普通のボタンになる
  shortcut?: ShortcutKey
  // 押せない状態か。押せない状態のとき、割り当てたキーも何もしない
  disabled?: boolean
  // 押せない状態のとき、フォーカスを当てられるようにするか。
  // false（既定）は、標準のdisabled属性を付け、フォーカスが当たらない。
  // trueは、disabled属性を付けず、aria-disabledを付ける。キーボードや読み上げの利用者にも、ボタンの存在と、押せないことが伝わる
  focusableWhenDisabled?: boolean
}>()

const emit = defineEmits<{
  /** ボタンが押されたときのイベント */
  click: [event: MouseEvent]
}>()

const button = ref<InstanceType<typeof VBtn> | null>(null)

// 押せない状態で、フォーカスを当てられるようにするか（aria-disabled方式）
const isFocusableDisabled = computed(() => props.disabled && props.focusableWhenDisabled)

// v-btnへ渡す属性。aria-disabled方式では、ブラウザーが押下を止めないため、
// 移動先（to、href）を渡さず、部品が押下を止める。
const attrs = useAttrs()
const keyShortcuts = computed(
  () => props.shortcut ?? (attrs['aria-keyshortcuts'] as string | undefined),
)
const buttonAttrs = computed(() => {
  if (!isFocusableDisabled.value) {
    return attrs
  }
  const { to: _to, href: _href, ...rest } = attrs
  return rest
})

/** 操作可能なボタンのクリックを、元のイベントのまま呼び出し元へ通知する。 */
function onClick(event: MouseEvent) {
  const element = button.value?.$el as HTMLElement | undefined
  if (props.disabled || element?.closest('[inert]')) {
    event.preventDefault()
    return
  }
  emit('click', event)
}

// ボタンの文字の末尾に付ける、押すキーの表示。アクセスキーは、Altを省いて文字だけを見せる（規約の表示）
const shortcutText = computed(() => props.shortcut?.replace(/^Alt\+/, ''))

// 押されたキーが、割り当てたキーか。アクセスキーは、Altだけを押しながら、その文字を押したとき
function matchesShortcut(event: KeyboardEvent): boolean {
  const shortcut = props.shortcut
  if (!shortcut) return false
  if (!shortcut.startsWith('Alt+')) return event.key === shortcut
  return (
    event.altKey &&
    !event.ctrlKey &&
    !event.metaKey &&
    !event.shiftKey &&
    event.key.toLowerCase() === shortcut.slice(4).toLowerCase()
  )
}

// ボタンの文字（既定のスロット）。先頭と末尾の空白を除く。
// 画面側が、文字の前後で改行して書いても、「クリア （F2）」のように、キーの表示との間に空白が入らないようにする
const slots = useSlots()
const Label = () => {
  const nodes = [...(slots.default?.() ?? [])]
  const first = nodes[0]
  if (first?.type === Text && typeof first.children === 'string') {
    nodes[0] = createTextVNode(first.children.trimStart())
  }
  const last = nodes[nodes.length - 1]
  if (last?.type === Text && typeof last.children === 'string') {
    nodes[nodes.length - 1] = createTextVNode(last.children.trimEnd())
  }
  return nodes
}

// 割り当てたキーが押されたとき、ボタンを押す。
// 層（確認ダイアログ、子画面）の中のボタンは、その層の根の要素で受ける。業務エリアのボタンは、window で受け、
// 重ねて開くものがある間は、押さない（blocked）
function onKeydown(event: KeyboardEvent, blocked: boolean) {
  if (!matchesShortcut(event)) return
  // ブラウザーの機能（ページ内検索、アドレスバー、開発者ツールなど）は、ボタンが押せない状態でも動かさない
  event.preventDefault()

  const element = button.value?.$el as HTMLElement | undefined
  if (!element || props.disabled || blocked) return
  // 操作を受け付けない範囲（読み込み中など）にあるボタンは、押さない
  if (element.closest('[inert]')) return
  element.click()
}

useLayerKeydown(onKeydown, () => props.shortcut)
</script>

<template>
  <v-btn
    ref="button"
    v-bind="buttonAttrs"
    :disabled="disabled && !focusableWhenDisabled"
    :aria-disabled="isFocusableDisabled ? 'true' : undefined"
    :class="{ 'v-btn--disabled': isFocusableDisabled }"
    :aria-keyshortcuts="keyShortcuts"
    @click="onClick"
  >
    <template v-if="slots.default || shortcut" #default>
      <Label /><template v-if="shortcut">（{{ shortcutText }}）</template>
    </template>
  </v-btn>
</template>
