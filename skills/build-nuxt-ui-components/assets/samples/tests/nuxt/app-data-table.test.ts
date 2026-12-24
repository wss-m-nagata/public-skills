import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppDataTable from '~/components/app/data/AppDataTable.vue'

// 表の行。番号を識別子にする
interface Row {
  // 行の識別子
  id: number
  // 商品名
  name: string
}

// 列の見出し。v-data-table の属性として、そのまま渡す
const HEADERS = [
  { title: '番号', key: 'id' },
  { title: '商品名', key: 'name' },
]

/**
 * 指定した件数の行を作る。番号は1から振る。
 *
 * @param count - 行の件数
 * @returns 行の一覧
 */
function _rows(count: number): Row[] {
  return Array.from({ length: count }, (_, index) => ({ id: index + 1, name: `商品${index + 1}` }))
}

/**
 * データ表を描く。
 *
 * @param props - 部品に渡す属性（既定は3件の行、識別子 id、1ページ100件）
 * @returns 描いた部品
 */
async function _mountTable(props: Record<string, unknown> = {}) {
  // 型引数（行の型）を持つ部品は、mountSuspended で行の型が推論されないため、渡す値の型の検査を外す
  return mountSuspended(AppDataTable, {
    props: { items: _rows(3), itemValue: 'id', itemsPerPage: 100, headers: HEADERS, ...props } as never,
  })
}

test('渡した行を、指定した1ページ100件で表示する', async () => {
  const wrapper = await _mountTable({ items: _rows(101), itemsPerPage: 100, selection: 'none' })

  // 見出しと、1ページ目の100件を出す
  const headerText = wrapper.find('thead').text()
  expect(headerText).toContain('番号')
  expect(headerText).toContain('商品名')
  const rows = wrapper.findAll('tbody tr')
  expect(rows).toHaveLength(100)
  expect(rows[0]!.text()).toContain('商品1')
  expect(rows[99]!.text()).toContain('商品100')
})

test('単一選択では、行ごとにラジオボタンを出し、行を押すとその行の識別子を知らせる', async () => {
  const wrapper = await _mountTable({ selection: 'single' })

  // 行ごとにラジオボタンを出す
  expect(wrapper.findAll('tbody .v-radio')).toHaveLength(3)

  // 2行目を押すと、その行の識別子だけを選択値として知らせる
  await wrapper.findAll('tbody tr')[1]!.trigger('click')
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([[2]])
})

test('ラジオボタンでEnterを押すと、その行の識別子を知らせる', async () => {
  const wrapper = await _mountTable({ selection: 'single' })
  await wrapper.findAll('tbody input[type="radio"]')[1]!.trigger('keydown', { key: 'Enter' })
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([[2]])
})

test('複数選択では、行ごとにチェックボックスを出し、見出しのチェックボックスで表示中の行をすべて選ぶ', async () => {
  const wrapper = await _mountTable({ selection: 'multiple' })

  // 行ごとにチェックボックスを出し、ラジオボタンは出さない
  expect(wrapper.findAll('tbody input[type="checkbox"]')).toHaveLength(3)
  expect(wrapper.find('tbody .v-radio').exists()).toBe(false)

  // 見出しのチェックボックスを入れると、表示中の行がすべて選ばれる
  await wrapper.find('thead input[type="checkbox"]').setValue(true)
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([[1, 2, 3]])
})

test('選択なしでは、選択欄を出さない', async () => {
  const wrapper = await _mountTable({ selection: 'none' })

  expect(wrapper.find('.v-radio').exists()).toBe(false)
  expect(wrapper.find('input[type="checkbox"]').exists()).toBe(false)
  // 列は、見出しに渡した2列だけになる
  expect(wrapper.findAll('thead th')).toHaveLength(2)
})

test('選択操作を無効にすると、行を押しても選択を変えない', async () => {
  const wrapper = await _mountTable({ selection: 'single', selectionDisabled: true })

  // ラジオボタンは押せない状態になる
  wrapper.findAll('tbody input[type="radio"]').forEach((radio) => {
    expect(radio.attributes('disabled')).toBeDefined()
  })

  // 行を押しても、選択値を知らせない
  await wrapper.findAll('tbody tr')[1]!.trigger('click')
  await wrapper.findAll('tbody input[type="radio"]')[1]!.trigger('keydown', { key: 'Enter' })
  expect(wrapper.emitted('update:modelValue')).toBeUndefined()
})

test('行が1ページに収まらないときだけ、ページ送りを出す', async () => {
  // 指定した200件を超えると、ページ送りを出す
  const many = await _mountTable({ items: _rows(201), itemsPerPage: 200, selection: 'none' })
  expect(many.find('.v-pagination').exists()).toBe(true)
  expect(many.findAll('.v-pagination__item')).toHaveLength(2)

  // 1ページに収まるときは、出さない
  const few = await _mountTable({ items: _rows(200), itemsPerPage: 200, selection: 'none' })
  expect(few.find('.v-pagination').exists()).toBe(false)
})

test('最大の高さを指定すると、その高さを上限にし、見出しを固定する', async () => {
  const wrapper = await _mountTable({ maxHeight: 200 })

  const table = wrapper.find('.v-table')
  expect(table.attributes('style')).toContain('max-height: 200px')
  expect(table.classes()).toContain('v-table--fixed-header')
})

test('高さの指定がないときは、見出しを固定しない', async () => {
  const wrapper = await _mountTable()

  const table = wrapper.find('.v-table')
  expect(table.classes()).not.toContain('v-table--fixed-header')
  expect(table.attributes('style') ?? '').not.toContain('max-height')
})

test('総件数を指定すると、渡されたページの行を表示し並べ替えを通知する', async () => {
  const wrapper = await _mountTable({
    items: [
      { id: 603, name: '商品603' },
      { id: 601, name: '商品601' },
      { id: 602, name: '商品602' },
    ],
    itemsLength: 603,
    itemsPerPage: 300,
    page: 3,
    selection: 'none',
  })
  const rows = wrapper.findAll('tbody tr')
  expect(rows).toHaveLength(3)
  expect(rows[0]!.text()).toContain('商品603')
  expect(wrapper.findAll('.v-pagination__item')).toHaveLength(3)
  await wrapper.findAll('thead th')[0]!.trigger('click')
  expect(wrapper.emitted('update:sortBy')!.at(-1)).toEqual([[{ key: 'id', order: 'asc' }]])
  expect(wrapper.findAll('tbody tr')[0]!.text()).toContain('商品603')
})
