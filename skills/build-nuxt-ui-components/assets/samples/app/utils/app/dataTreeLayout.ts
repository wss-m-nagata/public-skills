import type { AppDataTreeNode } from '../../types/app/dataTree.ts'

/** ノードの高さ（px） */
export const APP_DATA_TREE_NODE_HEIGHT = 32
/** ツリーの左と上の余白（px） */
const TREE_MARGIN = 8
/** ツリーの右と下の余白（px） */
const TREE_PADDING = 16

/** 座標を求めたノード */
export interface AppDataTreePlacedNode<T> {
  /** 渡されたノード */
  node: T
  /** 左上のx座標（px） */
  x: number
  /** 左上のy座標（px。列の見出しの下から数える） */
  y: number
}

/**
 * ノードを親子関係に従って配置する。親は最初の子と同じ高さに置く。
 * 返すノードの並びとオブジェクトは、入力のままにする。
 *
 * @param nodes 描画するノード（hidden のノードを含む）
 * @param nodeWidth ノードの幅（px）
 * @param columnGap 列の間隔（px）
 * @param rowGap 行の間隔（px）
 * @returns 各ノードの座標
 */
export function placeAppDataTreeNodes<T extends AppDataTreeNode>(
  nodes: readonly T[],
  nodeWidth: number,
  columnGap: number,
  rowGap: number,
): AppDataTreePlacedNode<T>[] {
  if (nodes.length === 0) {
    return []
  }

  // 親ごとの子を集める。子の並びは、nodes の並びのまま。
  const byId = new Map(nodes.map((node) => [node.id, node]))
  const children = new Map<string, T[]>()
  const roots: T[] = []
  for (const node of nodes) {
    // 親が一覧にないノードは、最上位として置く。
    if (node.parentId && byId.has(node.parentId)) {
      const siblings = children.get(node.parentId)
      if (siblings) {
        siblings.push(node)
      } else {
        children.set(node.parentId, [node])
      }
    } else {
      roots.push(node)
    }
  }

  const leftColumn = Math.min(...nodes.map((node) => node.column))
  const columnWidth = nodeWidth + columnGap
  const rowHeight = APP_DATA_TREE_NODE_HEIGHT + rowGap
  const result = new Map<string, AppDataTreePlacedNode<T>>()
  let row = 0

  /** 枝を上から配置し、配置したノードの縦位置を返す。 */
  function place(node: T): number {
    const kids = children.get(node.id) ?? []
    let y: number
    if (kids.length === 0) {
      y = TREE_MARGIN + row * rowHeight
      row += 1
    } else {
      y = place(kids[0]!)
      for (const kid of kids.slice(1)) {
        place(kid)
      }
    }
    result.set(node.id, { node, x: TREE_MARGIN + (node.column - leftColumn) * columnWidth, y })
    return y
  }

  for (const root of roots) {
    place(root)
  }
  return nodes.map((node) => result.get(node.id)!)
}

/**
 * 配置済みノードから描画領域、列見出し、親子をつなぐ線を計算する。
 *
 * @param placed 座標を求めたノード
 * @param nodeWidth ノードの幅（px）
 * @param headerHeight 列見出しの高さ（px）
 */
export function calculateAppDataTreeGeometry<T extends AppDataTreeNode>(
  placed: readonly AppDataTreePlacedNode<T>[],
  nodeWidth: number,
  headerHeight: number,
) {
  const right = Math.max(0, ...placed.map((item) => item.x + nodeWidth))
  const bottom = Math.max(0, ...placed.map((item) => item.y + APP_DATA_TREE_NODE_HEIGHT))
  const xByColumn = new Map<number, number>()
  for (const item of placed) {
    const known = xByColumn.get(item.node.column)
    if (known === undefined || item.x < known) {
      xByColumn.set(item.node.column, item.x)
    }
  }
  const columns = [...xByColumn.entries()]
    .sort(([a], [b]) => a - b)
    .map(([column, x]) => ({ column, x }))

  const byId = new Map(placed.map((item) => [item.node.id, item]))
  const links = placed.flatMap((item) => {
    const parent = item.node.parentId ? byId.get(item.node.parentId) : undefined
    if (!parent) {
      return []
    }
    // 親がhiddenの場合は、左端から線を始め、親に入る線とつなぐ。
    const startX = parent.node.state === 'hidden' ? parent.x : parent.x + nodeWidth
    const startY = parent.y + APP_DATA_TREE_NODE_HEIGHT / 2 + headerHeight
    const endX = item.x
    const endY = item.y + APP_DATA_TREE_NODE_HEIGHT / 2 + headerHeight
    const middleX = startX + (endX - startX) / 2
    return [
      {
        id: `${parent.node.id}->${item.node.id}`,
        d: `M ${startX} ${startY} H ${middleX} V ${endY} H ${endX}`,
      },
    ]
  })

  return {
    contentWidth: right + TREE_PADDING,
    contentHeight: bottom + headerHeight + TREE_PADDING,
    columns,
    links,
  }
}
