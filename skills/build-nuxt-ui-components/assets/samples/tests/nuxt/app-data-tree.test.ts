import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import AppDataTree from '~/components/app/data/AppDataTree.vue'
import type { AppDataTreeNode, AppDataTreeNodeActions } from '~/types/app/dataTree'

// 最上位 A の配下に、通常 B、変更予定 C、除外予定 D を置き、描かない H を挟んで E を置く
const NODES: AppDataTreeNode[] = [
  { id: 'A', parentId: null, column: 1, label: 'A' },
  { id: 'B', parentId: 'A', column: 2, label: 'B' },
  { id: 'C', parentId: 'A', column: 2, label: 'C', state: 'changed' },
  { id: 'D', parentId: 'A', column: 2, label: 'D', state: 'removed' },
  { id: 'H', parentId: 'A', column: 2, label: 'H', state: 'hidden' },
  { id: 'E', parentId: 'H', column: 3, label: 'E' },
]

// すべてのノードに、左のボタンと＋を指定する
const ACTIONS = new Map<string, AppDataTreeNodeActions>(
  NODES.map((node) => [
    node.id,
    { left: { label: `${node.id}-left` }, plus: { label: `${node.id}-plus` } },
  ]),
)

/**
 * ツリー部品を、ボタンを出す状態で描く。
 *
 * @returns 描いた部品
 */
async function _mountTree() {
  return mountSuspended(AppDataTree, {
    props: { nodes: NODES, nodeActions: ACTIONS, showActions: true, id: 't' },
    // アイコン（Vuetify）は、テストの環境に Vuetify がないため、空の部品に置き換える
    global: { stubs: { VIcon: true } },
  })
}

test('左のボタンは、通常なら「－」、変更予定と除外予定なら「元に戻す」になり、押すと対応するイベントを知らせる', async () => {
  const wrapper = await _mountTree()
  expect(wrapper.find('#t-minus-B').exists()).toBe(true)
  expect(wrapper.find('#t-revert-C').exists()).toBe(true)
  expect(wrapper.find('#t-revert-D').exists()).toBe(true)
  expect(wrapper.find('#t-revert-B').exists()).toBe(false)

  await wrapper.find('#t-minus-B').trigger('click')
  await wrapper.find('#t-revert-D').trigger('click')
  expect((wrapper.emitted('minus') as [AppDataTreeNode][])[0]![0]).toBe(NODES[1])
  expect((wrapper.emitted('revert') as [AppDataTreeNode][])[0]![0]).toBe(NODES[3])
})

test('除外予定のノードには、指定があっても＋を出さない', async () => {
  const wrapper = await _mountTree()
  expect(wrapper.find('#t-plus-B').exists()).toBe(true)
  expect(wrapper.find('#t-plus-C').exists()).toBe(true)
  expect(wrapper.find('#t-plus-D').exists()).toBe(false)
})

test('描かないノードを通る線は、描かないノードの左端から引き、途切れない', async () => {
  const wrapper = await _mountTree()
  const paths = wrapper.findAll('.app-data-tree__links path').map((path) => path.attributes('d')!)
  // A から H への線の終点と、H から E への線の始点が、同じ位置（H の左端）になる
  const toHidden = paths.find((d) => d.endsWith(' H 184'))
  const fromHidden = paths.find((d) => d.startsWith('M 184 '))
  expect(toHidden).toBeDefined()
  expect(fromHidden).toBeDefined()
  // 描かないノード H は、ノードとしては描かない
  expect(wrapper.find('[data-node-id="H"]').exists()).toBe(false)
})

/**
 * ノードの上端の位置（px）を、描いた要素の style から読む。
 *
 * @param wrapper - 描いた部品
 * @param id - ノードの識別子
 * @returns 上端の位置（px）
 */
function _topOf(wrapper: Awaited<ReturnType<typeof _mountTree>>, id: string): number {
  const item = wrapper.find(`[data-node-id="${id}"]`).element.parentElement as HTMLElement
  return parseFloat(item.style.top)
}

/**
 * ノードの左端の位置（px）を、描いた要素の style から読む。
 *
 * @param wrapper - 描いた部品
 * @param id - ノードの識別子
 * @returns 左端の位置（px）
 */
function _leftOf(wrapper: Awaited<ReturnType<typeof _mountTree>>, id: string): number {
  const item = wrapper.find(`[data-node-id="${id}"]`).element.parentElement as HTMLElement
  return parseFloat(item.style.left)
}

test('子は親の右の列に置き、親は最初の子と同じ高さに、兄弟は渡した順に上から置く', async () => {
  const wrapper = await _mountTree()

  // 子（B、C、D）は、親（A）より右の列に置く
  expect(_leftOf(wrapper, 'B')).toBeGreaterThan(_leftOf(wrapper, 'A'))
  // 親は、最初の子と同じ高さに置く
  expect(_topOf(wrapper, 'A')).toBe(_topOf(wrapper, 'B'))
  // 兄弟は、nodes の並びのまま、上から順に置く
  expect(_topOf(wrapper, 'B')).toBeLessThan(_topOf(wrapper, 'C'))
  expect(_topOf(wrapper, 'C')).toBeLessThan(_topOf(wrapper, 'D'))
})

test('ノードがある列ごとに見出しを出し、スロットを省略したときは列の位置の数値を出す', async () => {
  // スロットを省略したときは、列の位置を出す
  const omitted = await _mountTree()
  expect(
    omitted.findAll('#t-header .app-data-tree__header-cell').map((cell) => cell.text()),
  ).toEqual(['1', '2', '3'])

  // スロットを渡したときは、画面が描いた文言を出す
  const specified = await mountSuspended(AppDataTree, {
    props: { nodes: NODES, id: 't' },
    slots: { 'column-header': ({ column }: { column: number }) => `第${column}階層` },
    global: { stubs: { VIcon: true } },
  })
  expect(
    specified.findAll('#t-header .app-data-tree__header-cell').map((cell) => cell.text()),
  ).toEqual(['第1階層', '第2階層', '第3階層'])
})

test('ノードの状態ごとに、見た目を切り替える', async () => {
  const wrapper = await _mountTree()

  // 通常、変更予定、除外予定で、ノードの見た目の種類が変わる
  expect(wrapper.find('[data-node-id="B"]').element.parentElement!.className).toContain('is-normal')
  expect(wrapper.find('[data-node-id="C"]').element.parentElement!.className).toContain(
    'is-changed',
  )
  expect(wrapper.find('[data-node-id="D"]').element.parentElement!.className).toContain(
    'is-removed',
  )
})

test('ノードを押すと、そのノードを知らせ、選択中のノードは選択中の見た目にする', async () => {
  const wrapper = await mountSuspended(AppDataTree, {
    props: { nodes: NODES, selectedId: 'C', id: 't' },
    global: { stubs: { VIcon: true } },
  })

  // 選択中のノードだけ、選択中の見た目と、押された状態（aria-pressed）にする
  expect(wrapper.find('#t-node-C').classes()).toContain('is-selected')
  expect(wrapper.find('#t-node-C').attributes('aria-pressed')).toBe('true')
  expect(wrapper.find('#t-node-B').classes()).not.toContain('is-selected')

  // ノードを押すと、nodes に渡したオブジェクトのまま知らせる
  await wrapper.find('#t-node-B').trigger('click')
  expect((wrapper.emitted('select') as [AppDataTreeNode][])[0]![0]).toBe(NODES[1])
})

test('位置を示すノードを指定すると、そこまでスクロールし、選択中の見た目にして、フォーカスを移す', async () => {
  // スクロールの呼び出しを記録する（テストの環境では、実際には動かない）
  const scrollTo = vi.fn()
  const wrapper = await mountSuspended(AppDataTree, {
    props: { nodes: NODES, id: 't' },
    global: { stubs: { VIcon: true } },
    attachTo: document.body,
  })
  ;(wrapper.find('#t').element as HTMLElement).scrollTo = scrollTo

  await wrapper.setProps({ revealId: 'E' })

  // スクロールし、選択中の見た目にして、フォーカスを移す
  await vi.waitFor(() => expect(scrollTo).toHaveBeenCalledTimes(1))
  expect(wrapper.find('#t-node-E').classes()).toContain('is-selected')
  expect(document.activeElement).toBe(wrapper.find('#t-node-E').element)
})

test('customContent のノードは、名前の代わりに、node スロットで描いた内容を出す', async () => {
  const nodes: AppDataTreeNode[] = [
    { id: 'A', parentId: null, column: 1, label: 'A' },
    { id: 'B', parentId: 'A', column: 2, label: 'B', customContent: true },
  ]
  const wrapper = await mountSuspended(AppDataTree, {
    props: { nodes, id: 't' },
    slots: { node: ({ node }: { node: AppDataTreeNode }) => `差し替え-${node.id}` },
    global: { stubs: { VIcon: true } },
  })

  // customContent のノードは、スロットの内容を出し、名前は出さない
  expect(wrapper.find('#t-node-B').text()).toBe('差し替え-B')
  expect(wrapper.find('#t-node-B .app-data-tree__label').exists()).toBe(false)
  // それ以外のノードは、名前を出す
  expect(wrapper.find('#t-node-A .app-data-tree__label').text()).toBe('A')
})
