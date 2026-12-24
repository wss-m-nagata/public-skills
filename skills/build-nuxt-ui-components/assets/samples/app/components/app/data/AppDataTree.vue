<script setup lang="ts" generic="T extends AppDataTreeNode">
// ツリーを描く共通部品。列ごとに、親を左、子を右に置き、葉を上から順に並べ、折れ線で結ぶ。
// 階層の数は決めない。ノードの列の位置（column）から、列の数が決まる。
// 描くもの：座標の計算、親子の線、列の見出しの枠、ノードの枠と状態の見た目、＋・－・元に戻すのボタンの枠、スクロール。
// 状態で決まり、業務によらないもの（左のボタンが－か元に戻すか、removed のノードに＋を出さない）は、部品が決める。
// 持たないもの：並び順（nodes の並びのまま）、階層の空きの補い、どのノードにボタンを出すか、ボタンの読み上げの名前、列の見出しの文言。これらは、画面が渡す。
// ノードの中身は、ボタンの中に描かれる。customContent が true のノードは、node スロットで描く（文字や絵など、ボタンの中に置けるものだけを入れる）。
import type { AppDataTreeNode, AppDataTreeNodeActions } from '~/types/app/dataTree'
import type { AppDataTreePlacedNode } from '~/utils/app/dataTreeLayout'
import {
  APP_DATA_TREE_NODE_HEIGHT as NODE_HEIGHT,
  calculateAppDataTreeGeometry,
  placeAppDataTreeNodes,
} from '~/utils/app/dataTreeLayout'

const props = withDefaults(
  defineProps<{
    /** 描くノード。子の並び順と、Tabキーの順は、この並びのまま。親が先、ツリーの上から順に渡す */
    nodes: T[]
    /** ノードの幅（px） */
    nodeWidth?: number
    /** 列の間隔（px）。ボタンの押せる領域を、隣の列と重ならない範囲で外側へ広げる幅にも使う */
    columnGap?: number
    /** 行の間隔（px）。ボタンの押せる領域の高さを、隣の行と重ならない範囲で広げる幅にも使う */
    rowGap?: number
    /** 列の見出しの高さ（px） */
    headerHeight?: number
    /** 選択中のノードの識別子 */
    selectedId?: string | null
    /** 位置を示すノードの識別子。指定すると、そのノードまでスクロールし、選択状態にして、フォーカスを移す */
    revealId?: string | null
    /** ボタン（＋・－・元に戻す）を出すか。出し分けは、CSSで行う（描き直しを避けるため） */
    showActions?: boolean
    /** ノードごとのボタンの指定。一覧にないノードには、ボタンを出さない */
    nodeActions?: Map<string, AppDataTreeNodeActions>
    /** 要素の id の元。根の要素は `<id>`、見出しの行は `<id>-header`、ノードは `<id>-node-<ノードのid>`、ボタンは `<id>-<minus|revert|plus>-<ノードのid>`。指定しない場合は、id を付けない */
    id?: string
  }>(),
  {
    nodeWidth: 160,
    columnGap: 16,
    rowGap: 40,
    headerHeight: 48,
    selectedId: null,
    revealId: null,
    showActions: false,
    nodeActions: () => new Map<string, AppDataTreeNodeActions>(),
    id: undefined,
  },
)

const emit = defineEmits<{
  /** ノードが押された */
  select: [node: T]
  /** 右のボタン（＋）が押された */
  plus: [node: T]
  /** 左のボタン（－）が押された */
  minus: [node: T]
  /** 左のボタン（元に戻す）が押された */
  revert: [node: T]
}>()

defineSlots<{
  /** 列の見出し。column は、ノードの列の位置 */
  'column-header'?(props: { column: number }): unknown
  /** ノードの中身。customContent が true のノードだけ、これで描く。それ以外は、label と subLabel を描く */
  node?(props: { node: T }): unknown
}>()

/** 座標の計算中は true。画面が、読み込み中の表示に使う */
const layouting = defineModel<boolean>('layouting', { default: false })

/** ボタンの押せる領域の幅（px）。ボタンの押せる範囲の目安（accessibility.md）に合わせる */
const ACTION_WIDTH = 44
/** ボタンの押せる領域を、ノードの外側へ広げる最大の幅（px）。隣の列の領域と重ならないよう、列の間隔の半分まで */
const ACTION_OUTWARD_MAX = 8

// --- 座標の計算 ---
/**
 * 座標を求めたノード（hidden のノードも含む）。
 * 列ごとに分け、木を上から辿って、葉を上から順に1行ずつ置く。
 * 親は、最初の子と同じ高さに置く。
 * 1つの枝の配下をすべて置いてから、次の兄弟の枝を置くため、枝どうしが入り混じらない。
 * イベントで、渡したノードのオブジェクトをそのまま返すため、中身をリアクティブにしない（shallowRef）
 */
const placed = shallowRef<AppDataTreePlacedNode<T>[]>([])

/**
 * 座標を計算している間は true。この部品の中の判定（スクロールを待つ）に使う。
 * 親と共有する layouting は、親の更新を経て値が変わるため、判定には使わない
 */
const layoutBusy = ref(false)

/** 座標を計算し直す */
function layout() {
  const source = props.nodes
  if (source.length === 0) {
    placed.value = []
    return
  }
  layoutBusy.value = true
  layouting.value = true
  try {
    placed.value = placeAppDataTreeNodes(source, props.nodeWidth, props.columnGap, props.rowGap)
  } finally {
    layoutBusy.value = false
    layouting.value = false
  }
}

// ノードと、大きさと、間隔が変わったら、計算し直す
watch(
  [() => props.nodes, () => props.nodeWidth, () => props.columnGap, () => props.rowGap],
  layout,
  { immediate: true },
)

// --- スクロール ---
// 動きは付けない（動きを減らす設定の利用者に配慮するため）
const scrollEl = ref<HTMLElement | null>(null)

/** 位置を示したノードの識別子。同じノードに、何度もスクロールしないために覚える */
let revealedId: string | null = null

// 位置を示すノードまでスクロールする。ノードの座標は、座標の計算が終わってから決まるため、
// ノードの一覧が更新されるたびに確認し、見つかったときに、1回だけ行う。
// 座標の計算中は待つ。移動したノードは、移す前から一覧にあるため、待たないと、移す前の座標へスクロールしてしまう
watch(
  [() => props.revealId, placed, layoutBusy],
  async () => {
    const id = props.revealId
    if (!id) {
      revealedId = null
      return
    }
    if (layoutBusy.value) return
    const target = placed.value.find((item) => item.node.id === id)
    if (!target || revealedId === id || !scrollEl.value) return
    revealedId = id
    await nextTick()
    const container = scrollEl.value
    if (!container) return
    // 縦は、ノードが中央になる位置へ。横は、ノードの左に少し余白を残す
    container.scrollTo({
      top: Math.max(0, target.y + props.headerHeight - container.clientHeight / 2),
      left: Math.max(0, target.x - 80),
      behavior: 'auto',
    })
    // キーボードで操作している人が、位置を見失わないよう、フォーカスも移す
    container.querySelector<HTMLElement>(`[data-node-id="${id}"]`)?.focus({ preventScroll: true })
  },
  { flush: 'post' },
)

/**
 * 選択中のノードが、表示領域の外に出ているときだけ、見える位置までスクロールする（最小限の移動）。
 * ノードの左右のボタンの領域も、見える範囲に含める。
 * 上は、固定の列見出しの下に隠れないようにする
 */
function ensureSelectedVisible() {
  const container = scrollEl.value
  const target = props.selectedId
    ? placed.value.find((item) => item.node.id === props.selectedId)
    : undefined
  if (!container || !target) return
  const margin = 8
  const left = target.x - ACTION_WIDTH
  const right = target.x + props.nodeWidth + ACTION_WIDTH
  const top = target.y + props.headerHeight
  const bottom = top + NODE_HEIGHT
  let nextLeft = container.scrollLeft
  if (left < container.scrollLeft) nextLeft = Math.max(0, left)
  else if (right > container.scrollLeft + container.clientWidth)
    nextLeft = right - container.clientWidth
  let nextTop = container.scrollTop
  if (top - margin < container.scrollTop + props.headerHeight)
    nextTop = Math.max(0, top - props.headerHeight - margin)
  else if (bottom + margin > container.scrollTop + container.clientHeight)
    nextTop = bottom + margin - container.clientHeight
  if (nextLeft !== container.scrollLeft || nextTop !== container.scrollTop) {
    container.scrollTo({ left: nextLeft, top: nextTop, behavior: 'auto' })
  }
}

// ノードを選んだとき（右側のパネルが開く）と、表示領域の大きさが変わったとき（パネルの開閉で、ツリーの幅が変わる）に確かめる
watch(
  () => props.selectedId,
  () => ensureSelectedVisible(),
  { flush: 'post' },
)
let resizeObserver: ResizeObserver | undefined
onMounted(() => {
  if (!scrollEl.value) return
  resizeObserver = new ResizeObserver(() => ensureSelectedVisible())
  resizeObserver.observe(scrollEl.value)
})
onBeforeUnmount(() => resizeObserver?.disconnect())

// --- 描くもの ---
/** 描画領域の大きさ、列見出し、親子をつなぐ線 */
const geometry = computed(() =>
  calculateAppDataTreeGeometry(placed.value, props.nodeWidth, props.headerHeight),
)

/** 描くノード1つ分。枠と、左右のボタン */
interface Item<N> {
  /** 渡されたノード */
  node: N
  /** 見た目の状態（hidden は含まない） */
  state: 'normal' | 'changed' | 'removed'
  /** 位置と大きさ、ボタンの領域の大きさ */
  style: Record<string, string>
  /** 読み上げの名前 */
  label: string
  /** 選択状態か */
  selected: boolean
  /** 左のボタン。種類は、状態から決める（normal は minus、それ以外は revert） */
  left?: { kind: 'minus' | 'revert'; label: string }
  /** 右のボタン（＋）。removed のノードには出さない */
  plus?: { label: string }
}

/**
 * 描くノードの一覧。hidden のノードは含まない。
 * Tabキーの順を、画面上の順にそろえるため、ツリーの上から順の、1つの並びにする。
 * ボタンの有無と種類は、ここで1回だけ求める（表示の出し分けは、CSSで行う）
 */
const items = computed<Item<T>[]>(() => {
  const outward = Math.min(props.columnGap / 2, ACTION_OUTWARD_MAX)
  return placed.value.flatMap((item): Item<T>[] => {
    const state = item.node.state ?? 'normal'
    if (state === 'hidden') return []
    const actions = props.nodeActions.get(item.node.id) ?? {}
    return [
      {
        node: item.node,
        state,
        // ボタンの押せる領域の大きさは、変数で子のボタンへ渡す
        style: {
          left: `${item.x}px`,
          top: `${item.y + props.headerHeight}px`,
          width: `${props.nodeWidth}px`,
          height: `${NODE_HEIGHT}px`,
          '--action-width': `${ACTION_WIDTH}px`,
          '--action-outward': `${outward}px`,
          '--action-overhang': `${props.rowGap / 2}px`,
          '--action-height': `${NODE_HEIGHT + props.rowGap}px`,
        },
        label: item.node.ariaLabel ?? item.node.label,
        selected: item.node.id === props.selectedId || item.node.id === props.revealId,
        left: actions.left
          ? { kind: state === 'normal' ? 'minus' : 'revert', label: actions.left.label }
          : undefined,
        plus: actions.plus && state !== 'removed' ? { label: actions.plus.label } : undefined,
      },
    ]
  })
})

/**
 * ノードごとの要素の id を求める。id が未指定のときは、付けない
 *
 * @param kind - 要素の種類（node、minus、revert、plus）
 * @param nodeId - ノードの識別子
 * @returns id の値。未指定のときは undefined
 */
function idOf(kind: string, nodeId: string): string | undefined {
  return props.id ? `${props.id}-${kind}-${nodeId}` : undefined
}
</script>

<template>
  <!-- ボタンの出し分けはCSSで行う。表示するかを参照して描き直すと、全ノードが描き直されて重くなるため -->
  <div :id="id" ref="scrollEl" class="app-data-tree" :class="{ 'is-actions-visible': showActions }">
    <div
      class="app-data-tree__inner"
      :style="{ width: `${geometry.contentWidth}px`, height: `${geometry.contentHeight}px` }"
    >
      <!-- position: sticky により、縦のスクロールでは固定され、横のスクロールには追従する -->
      <div
        :id="id ? `${id}-header` : undefined"
        class="app-data-tree__header"
        :style="{ height: `${headerHeight}px` }"
      >
        <div
          v-for="col in geometry.columns"
          :key="col.column"
          class="app-data-tree__header-cell"
          :style="{ left: `${col.x}px`, width: `${nodeWidth}px` }"
        >
          <slot name="column-header" :column="col.column">{{ col.column }}</slot>
        </div>
      </div>

      <svg
        class="app-data-tree__links"
        :width="geometry.contentWidth"
        :height="geometry.contentHeight"
        aria-hidden="true"
      >
        <path v-for="link in geometry.links" :key="link.id" :d="link.d" />
      </svg>

      <!-- ノード本体と、左右のボタンは、入れ子にせず、兄弟のbuttonとして並べる -->
      <div
        v-for="item in items"
        :key="item.node.id"
        class="app-data-tree__item"
        :class="`is-${item.state}`"
        :style="item.style"
      >
        <button
          :id="idOf('node', item.node.id)"
          type="button"
          class="app-data-tree__node"
          :class="{
            'is-selected': item.selected,
            'has-left-action': !!item.left,
            'has-right-action': !!item.plus,
          }"
          :aria-pressed="item.node.id === selectedId"
          :aria-label="item.label"
          :data-node-id="item.node.id"
          @click="emit('select', item.node)"
        >
          <slot v-if="item.node.customContent" name="node" :node="item.node" />
          <template v-else>
            <span class="app-data-tree__label">{{ item.node.label }}</span>
            <span v-if="item.node.subLabel !== undefined" class="app-data-tree__sub-label">
              {{ item.node.subLabel }}
            </span>
          </template>
        </button>

        <!-- アイコンは16pxのまま、押せる領域だけを広げる（accessibility.md）。左は－か元に戻す、右は＋ -->
        <button
          v-if="item.left"
          :id="idOf(item.left.kind, item.node.id)"
          type="button"
          class="app-data-tree__action app-data-tree__action--left"
          :aria-label="item.left.label"
          :title="item.left.label"
          @click="item.left.kind === 'minus' ? emit('minus', item.node) : emit('revert', item.node)"
        >
          <v-icon
            class="app-data-tree__action-icon"
            size="16"
            :color="item.left.kind === 'minus' ? 'error' : 'primary'"
            aria-hidden="true"
          >
            {{ item.left.kind === 'minus' ? 'mdi-minus-circle-outline' : 'mdi-undo-variant' }}
          </v-icon>
        </button>
        <button
          v-if="item.plus"
          :id="idOf('plus', item.node.id)"
          type="button"
          class="app-data-tree__action app-data-tree__action--right"
          :aria-label="item.plus.label"
          :title="item.plus.label"
          @click="emit('plus', item.node)"
        >
          <v-icon class="app-data-tree__action-icon" size="16" color="primary" aria-hidden="true">
            mdi-plus-circle-outline
          </v-icon>
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* ツリー部品の外枠。内容は領域内でスクロールし、領域の高さは親から受け取る。 */
.app-data-tree {
  flex: 1 1 0;
  min-height: 0;
  position: relative;
  overflow: auto;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
  background-color: rgb(var(--v-theme-surface));
}

.app-data-tree__inner {
  position: relative;
  /* 内容が領域より狭いときも、列の見出しの帯が、領域の右端まで届くようにする */
  min-width: 100%;
}

/* 列の見出しの帯。縦のスクロールでは固定し、横のスクロールには追従する */
.app-data-tree__header {
  position: sticky;
  top: 0;
  left: 0;
  z-index: 2;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  background-color: rgb(var(--v-theme-surface-variant));
}

.app-data-tree__header-cell {
  position: absolute;
  top: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding-left: 8px;
  font-size: 14px;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
}

.app-data-tree__links {
  position: absolute;
  top: 0;
  left: 0;
  pointer-events: none;
}

.app-data-tree__links path {
  fill: none;
  stroke: rgba(var(--v-theme-on-surface), 0.38);
  stroke-width: 1;
}

/* ノードの外枠。ノード本体とボタンの位置の基準になる */
.app-data-tree__item {
  position: absolute;
}

.app-data-tree__node {
  position: absolute;
  inset: 0;
  box-sizing: border-box;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 0 8px;
  border: 1px solid rgba(var(--v-theme-on-surface), 0.38);
  border-left: 4px solid rgb(var(--v-theme-primary));
  border-radius: 4px;
  background-color: rgb(var(--v-theme-surface));
  font: inherit;
  color: inherit;
  text-align: left;
  overflow: hidden;
  cursor: pointer;
}

/* ボタンを出すとき、アイコンと文字が重ならないよう、ボタンの側に余白を取る */
.is-actions-visible .app-data-tree__node.has-left-action {
  padding-left: 28px;
}

.is-actions-visible .app-data-tree__node.has-right-action {
  padding-right: 28px;
}

.app-data-tree__node:hover {
  background-color: rgba(var(--v-theme-primary), 0.06);
}

/* 変更が予定されているものは、色に加えて、破線の枠で区別する */
.is-changed .app-data-tree__node {
  border-style: dashed;
  background-color: rgba(var(--v-theme-primary), 0.06);
}

/* 取り除かれるものは、色を薄くし、破線の枠と、文字の打ち消し線で区別する */
.is-removed .app-data-tree__node {
  border-style: dashed;
  border-left-color: rgba(var(--v-theme-on-surface), 0.38);
  background-color: rgba(var(--v-theme-on-surface), 0.04);
  color: rgba(var(--v-theme-on-surface), 0.6);
}

.is-removed .app-data-tree__label {
  text-decoration: line-through;
}

/* 選択中は、色に加えて枠の太さでも分かるようにする。状態の見た目より優先する */
.app-data-tree__item .app-data-tree__node.is-selected {
  border: 2px solid rgb(var(--v-theme-primary));
  border-left-width: 4px;
  background-color: rgba(var(--v-theme-primary), 0.12);
}

.app-data-tree__label {
  flex: 1 1 auto;
  min-width: 0;
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.app-data-tree__sub-label {
  flex: 0 0 auto;
  font-size: 14px;
  color: rgba(var(--v-theme-on-surface), var(--v-medium-emphasis-opacity));
}

/* ボタン（－・元に戻す・＋）。押せる領域は、幅44px、高さは行の間隔まで。隣の列・行の領域と重ならない範囲で広げる。
   アイコンは、ノードの内側の端に置く。出し分けは、CSSで行う */
.app-data-tree__action {
  position: absolute;
  top: calc(var(--action-overhang) * -1);
  z-index: 1;
  display: none;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  width: var(--action-width);
  height: var(--action-height);
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.is-actions-visible .app-data-tree__action {
  display: flex;
}

.app-data-tree__action--left {
  left: calc(var(--action-outward) * -1);
}

.app-data-tree__action--right {
  right: calc(var(--action-outward) * -1);
}

/* アイコンの周りの円。ホバーとフォーカスの表示は、押せる領域全体ではなく、この円に付ける（領域が大きく、他のノードや列見出しに重なって見えるため） */
.app-data-tree__action-icon {
  box-sizing: content-box;
  padding: 6px;
  border-radius: 50%;
}

.app-data-tree__action:hover .app-data-tree__action-icon {
  background-color: rgba(var(--v-theme-primary), 0.12);
}

/* フォーカスの線（main.css の共通の線）は、押せる領域全体ではなく、アイコンの円に付ける。
   共通の線より優先するため、セレクターを重ねている */
.app-data-tree .app-data-tree__action:focus-visible:focus-visible {
  outline: none;
  box-shadow: none;
}

.app-data-tree .app-data-tree__action:focus-visible .app-data-tree__action-icon {
  outline: 4px solid rgb(var(--v-theme-focus-outline));
  outline-offset: 2px;
  box-shadow: 0 0 0 2px rgb(var(--v-theme-focus-ring));
  transition: none;
}
</style>
