import { expect, test } from 'vitest'
import type { AppDataTreeNode } from '../../app/types/app/dataTree'
import {
  calculateAppDataTreeGeometry,
  placeAppDataTreeNodes,
} from '../../app/utils/app/dataTreeLayout'

test('枝ごとの座標を計算し、入力順とノードの同一性を保つ', () => {
  const nodes: AppDataTreeNode[] = [
    { id: 'A', parentId: null, column: 2, label: 'A' },
    { id: 'B', parentId: 'A', column: 3, label: 'B' },
    { id: 'C', parentId: 'A', column: 3, label: 'C' },
    { id: 'D', parentId: 'B', column: 4, label: 'D' },
    { id: 'E', parentId: 'missing', column: 2, label: 'E' },
  ]
  const placed = placeAppDataTreeNodes(nodes, 160, 16, 40)
  expect(placed.map(({ node, x, y }) => [node.id, x, y])).toEqual([
    ['A', 8, 8],
    ['B', 184, 8],
    ['C', 184, 80],
    ['D', 360, 8],
    ['E', 8, 152],
  ])
  placed.forEach((item, index) => expect(item.node).toBe(nodes[index]))
})

test('描画領域と列の見出し、非表示ノードを通る線を計算する', () => {
  const nodes: AppDataTreeNode[] = [
    { id: 'A', parentId: null, column: 1, label: 'A' },
    { id: 'H', parentId: 'A', column: 2, label: 'H', state: 'hidden' },
    { id: 'B', parentId: 'H', column: 3, label: 'B' },
  ]
  const placed = placeAppDataTreeNodes(nodes, 160, 16, 40)
  expect(calculateAppDataTreeGeometry(placed, 160, 48)).toEqual({
    contentWidth: 536,
    contentHeight: 104,
    columns: [
      { column: 1, x: 8 },
      { column: 2, x: 184 },
      { column: 3, x: 360 },
    ],
    links: [
      { id: 'A->H', d: 'M 168 72 H 176 V 72 H 184' },
      { id: 'H->B', d: 'M 184 72 H 272 V 72 H 360' },
    ],
  })
})

test('ノードが空のときは余白と見出しの高さだけを返す', () => {
  const placed = placeAppDataTreeNodes([], 160, 16, 40)
  expect(placed).toEqual([])
  expect(calculateAppDataTreeGeometry(placed, 160, 48)).toEqual({
    contentWidth: 16,
    contentHeight: 64,
    columns: [],
    links: [],
  })
})
