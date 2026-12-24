import type { ComponentPublicInstance, InjectionKey, Ref } from 'vue'

// 層の根の要素。層の中の部品が、キーのイベントを登録する先
type LayerRoot = Readonly<Ref<HTMLElement | null>>

// 層が、中の部品へ渡す、根の要素
const layerRootKey: InjectionKey<LayerRoot> = Symbol('layer-root')

// 同じ層でキーを共有するボタンを、表示された順に保持する
const shortcutHandlers = new Set<{ root: LayerRoot | null; shortcut: () => string | undefined }>()

// 開いている層の番号（開いた順）。画面は1つの画面で動くアプリ（SPA）のため、全体で1つ持つ
const openLayers = ref<number[]>([])
let layerSequence = 0

// 操作できる要素を探すための条件
const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

/**
 * 重ねて開くものが、1つでも開いているか。
 * 業務エリアの部品が、背面の操作を止めるかの判定に使う
 *
 * @returns 開いていれば true
 */
export function hasOpenLayer(): boolean {
  return openLayers.value.length > 0
}

// Escapeを押した時点で優先する部品が開いていたイベントを保持する。
const blockedEscapeEvents = new WeakSet<KeyboardEvent>()

/**
 * Escapeを先に受ける部品の開閉状態を登録する。
 * キーの伝播中に部品が閉じても、そのイベントで背面の操作が実行されないようにする。
 *
 * @param open 部品が開いているかを示す値
 */
export function registerEscapeBlocker(open: Readonly<Ref<boolean>>) {
  function onKeydownCapture(event: KeyboardEvent) {
    if (event.key === 'Escape' && open.value) {
      blockedEscapeEvents.add(event)
    }
  }
  onMounted(() => window.addEventListener('keydown', onKeydownCapture, true))
  onBeforeUnmount(() => window.removeEventListener('keydown', onKeydownCapture, true))
}

/** Escapeを押した時点で優先する部品が開いていたかを返す。 */
export function isEscapeBlocked(event: KeyboardEvent): boolean {
  return blockedEscapeEvents.has(event)
}

/**
 * 層を、開いている間だけ、積み重ねに登録する。
 * 開く指示が出た瞬間に登録し、閉じる指示が出た瞬間に外す。部品が消えるときも、必ず外す
 *
 * @param open 層が開いているかを示す値
 */
export function registerLayer(open: Readonly<Ref<boolean>>) {
  registerEscapeBlocker(open)
  const id = ++layerSequence

  // 開いているかを元に、積み重ねを合わせる（開く・閉じる処理の中では、手で更新しない）
  watch(
    open,
    (isOpen) => {
      const others = openLayers.value.filter((item) => item !== id)
      openLayers.value = isOpen ? [...others, id] : others
    },
    { immediate: true, flush: 'sync' },
  )

  // 開いたまま部品が消えるとき（画面遷移を含む）も、外す
  onBeforeUnmount(() => {
    openLayers.value = openLayers.value.filter((item) => item !== id)
  })
}

/**
 * 層の中にある部品が、キーのイベントを受ける。
 * 層の中の部品は、その層の根の要素で受ける。層の外（業務エリア）の部品は、window で受ける。
 * 層の根の要素で受けたキーは、window へ流さない
 *
 * @param handler キーを受けたときの処理。blocked が true のときは、背面の操作として止める
 * @param shortcut ボタンに割り当てたキー。指定した場合、同じ層で同じキーを持つ最後のボタンだけが受ける
 */
export function useLayerKeydown(
  handler: (event: KeyboardEvent, blocked: boolean) => void,
  shortcut?: () => string | undefined,
) {
  const root = inject(layerRootKey, null)
  const registration = shortcut ? { root, shortcut } : null
  if (registration) {
    onMounted(() => {
      shortcutHandlers.add(registration)
    })
    onBeforeUnmount(() => {
      shortcutHandlers.delete(registration)
    })
  }

  // 同じキーを持つ後から表示されたボタンがある間は、先のボタンのキー操作を止める
  function handleKeydown(event: KeyboardEvent, blocked: boolean) {
    if (registration) {
      const key = registration.shortcut()
      const latest = [...shortcutHandlers].findLast(
        (item) => item.root === root && item.shortcut() === key,
      )
      if (!key || latest !== registration) return
    }
    handler(event, blocked)
  }

  // 層の外の部品は、window で受ける。重ねて開くものがある間は、止める
  if (!root) {
    const onWindowKeydown = (event: KeyboardEvent) => handleKeydown(event, hasOpenLayer())
    onMounted(() => window.addEventListener('keydown', onWindowKeydown))
    onBeforeUnmount(() => window.removeEventListener('keydown', onWindowKeydown))
    return
  }

  // 層の中の部品は、根の要素が決まってから登録する
  const onLayerKeydown = (event: KeyboardEvent) => {
    handleKeydown(event, false)
    // 層の中で処理するキーは、window へ流さない
    if (event.defaultPrevented) event.stopPropagation()
  }
  watch(
    root,
    (element, previous) => {
      previous?.removeEventListener('keydown', onLayerKeydown)
      element?.addEventListener('keydown', onLayerKeydown)
    },
    { immediate: true, flush: 'post' },
  )
  onBeforeUnmount(() => root.value?.removeEventListener('keydown', onLayerKeydown))
}

/**
 * 層の部品（確認ダイアログ、子画面）が使う。
 * 積み重ねへの登録、根の要素の提供、開いたときのフォーカスの移動、閉じたときのフォーカスの復帰を行う
 *
 * @param open 層が開いているかを示す値
 * @param options.initialFocus 開いたときにフォーカスを移す要素のid。未指定なら、defaultFocus
 * @param options.defaultFocus initialFocus がないときの、フォーカスの移し先
 * @returns root は層の根の要素に付ける参照。moveFocusIn は開いたとき、restoreFocus は閉じたあとに呼ぶ
 */
export function useLayer(
  open: Readonly<Ref<boolean>>,
  options: {
    initialFocus: () => string | undefined
    defaultFocus: (root: HTMLElement) => HTMLElement | null
  },
) {
  registerLayer(open)

  // 層の根の要素。要素か、部品のどちらかを受け取り、要素に直す
  const rootRef = ref<HTMLElement | ComponentPublicInstance | null>(null)
  const rootElement = computed<HTMLElement | null>(() => {
    const value = rootRef.value
    if (!value) return null
    return value instanceof HTMLElement ? value : ((value.$el as HTMLElement | null) ?? null)
  })
  provide(layerRootKey, rootElement)

  // 開く前にフォーカスがあった要素。閉じたときに戻す
  let opener: HTMLElement | null = null
  watch(
    open,
    (isOpen) => {
      if (!isOpen) return
      opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
      // 要素ができてから、フォーカスを中へ移す
      void nextTick(moveFocusIn)
    },
    { flush: 'sync' },
  )

  // フォーカスを、層の中へ移す。すでに中にある場合は、動かさない
  function moveFocusIn() {
    const root = rootElement.value
    if (!open.value || !root || root.contains(document.activeElement)) return
    const id = options.initialFocus()
    const specified = id ? document.getElementById(id) : null
    const target = specified && root.contains(specified) ? specified : options.defaultFocus(root)
    target?.focus({ preventScroll: true })
  }

  // 閉じたあと、フォーカスを、開く前の要素へ戻す。画面が、すでに層の外の別の要素へ移していれば、動かさない
  function restoreFocus() {
    const previous = opener
    opener = null
    const active = document.activeElement
    // 閉じる層の中にフォーカスが残っている場合は、画面が移していないので、戻す
    const stillInLayer = !!active && !!rootElement.value?.contains(active)
    if (active && active !== document.body && !stillInLayer) return
    const target = previous?.isConnected ? previous : document.getElementById('main-content')
    target?.focus({ preventScroll: true })
  }

  return { root: rootRef, moveFocusIn, restoreFocus }
}

/**
 * 層の中で、最初に操作できる要素を返す
 *
 * @param container 探す範囲
 * @returns 見つかった要素。なければ null
 */
export function findFirstFocusable(container: ParentNode): HTMLElement | null {
  return container.querySelector<HTMLElement>(FOCUSABLE_SELECTOR)
}
