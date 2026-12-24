import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppDataDescriptionList from '~/components/app/data/AppDataDescriptionList.vue'

test('項目名と値の組を、渡した順に表示し、id を指定した値の要素にだけ id を付ける', async () => {
  const wrapper = await mountSuspended(AppDataDescriptionList, {
    props: {
      items: [
        { term: '作成者', value: '山田', id: 'createdBy' },
        { term: '更新者', value: '佐藤' },
      ],
    },
  })

  // 項目名は dt、値は dd に、渡した順に出す
  expect(wrapper.findAll('dt').map((dt) => dt.text())).toEqual(['作成者', '更新者'])
  expect(wrapper.findAll('dd').map((dd) => dd.text())).toEqual(['山田', '佐藤'])
  // id は、指定した項目の値の要素にだけ付ける
  expect(wrapper.findAll('dd')[0]!.attributes('id')).toBe('createdBy')
  expect(wrapper.findAll('dd')[1]!.attributes('id')).toBeUndefined()
})

test('列の幅を指定すると、その幅で列を並べる。省略時は、項目名と値の2列にする', async () => {
  const items = [{ term: '作成者', value: '山田' }]

  // 指定した幅を、左から順に使う
  const specified = await mountSuspended(AppDataDescriptionList, {
    props: { items, columns: ['100px', '200px', '100px', '200px'] },
  })
  expect(specified.find('dl').attributes('style')).toContain(
    'grid-template-columns: 100px 200px 100px 200px',
  )

  // 省略時は、項目名の幅（max-content）と、残りの幅（1fr）の2列になる
  const omitted = await mountSuspended(AppDataDescriptionList, { props: { items } })
  expect(omitted.find('dl').attributes('style')).toContain('grid-template-columns: max-content 1fr')
})

test('列結合数を指定すると、項目名と値が、その数の列を占める。省略時は1列になる', async () => {
  const wrapper = await mountSuspended(AppDataDescriptionList, {
    props: {
      items: [
        { term: '作成者', value: '山田' },
        { term: '更新日時', value: '2026/11/11', termSpan: 2, valueSpan: 3 },
      ],
      columns: ['100px', '200px', '100px', '200px', '100px'],
    },
  })

  // 省略した項目は、項目名・値とも1列
  expect(wrapper.findAll('dt')[0]!.attributes('style')).toContain('grid-column: span 1')
  expect(wrapper.findAll('dd')[0]!.attributes('style')).toContain('grid-column: span 1')
  // 指定した項目は、項目名が2列、値が3列
  expect(wrapper.findAll('dt')[1]!.attributes('style')).toContain('grid-column: span 2')
  expect(wrapper.findAll('dd')[1]!.attributes('style')).toContain('grid-column: span 3')
})
