import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormCheckboxGroup from '~/components/app/form/AppFormCheckboxGroup.vue'

// 選択肢。「C」だけ、選べない
const OPTIONS = [
  { value: 'a', label: 'A' },
  { value: 'b', label: 'B' },
  { value: 'c', label: 'C', disabled: true },
]

/**
 * チェックボックスグループを、「A」を選んだ状態で描く。
 *
 * @param props 部品に渡す props（id、label、options、modelValue 以外）
 * @returns 描いた部品
 */
async function _mountGroup(props: Record<string, unknown> = {}) {
  return mountSuspended(AppFormCheckboxGroup, {
    props: { id: 'g', label: '区分', options: OPTIONS, modelValue: ['a'], ...props },
  })
}

test('選択肢を表示し、選ぶと、選んでいる値の配列を知らせる', async () => {
  const wrapper = await _mountGroup()

  // 選択肢の名前を、指定の順に表示する
  expect(wrapper.findAll('.v-checkbox label').map((label) => label.text())).toEqual(['A', 'B', 'C'])

  // 「B」を選ぶと、「A」と「B」を知らせる
  await wrapper.findAll<HTMLInputElement>('input[type="checkbox"]')[1]!.setValue(true)
  expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([['a', 'b']])
})

test('グループ名を表示し、必須のときは「※必須」を付ける', async () => {
  const wrapper = await _mountGroup({ required: true })

  const legend = wrapper.get('legend')
  expect(legend.text()).toBe('区分 ※必須')
  expect(wrapper.get('fieldset').attributes('aria-required')).toBe('true')
})

test('showLabel が false のときは、グループ名を画面に出さず、読み上げ用に残す', async () => {
  const wrapper = await _mountGroup({ showLabel: false })

  // 要素は残し、見えなくする class を付ける
  const legend = wrapper.get('legend')
  expect(legend.text()).toBe('区分')
  expect(legend.classes()).toContain('app-checkbox-group__legend--hidden')
})

test('direction が horizontal のときは、選択肢を横に並べる', async () => {
  const vertical = await _mountGroup()
  const horizontal = await _mountGroup({ direction: 'horizontal' })

  // 横に並べる class は、horizontal のときだけ付く
  expect(vertical.get('.app-checkbox-group__options').classes()).not.toContain(
    'app-checkbox-group__options--horizontal',
  )
  expect(horizontal.get('.app-checkbox-group__options').classes()).toContain(
    'app-checkbox-group__options--horizontal',
  )
})

test('エラーメッセージを、選択肢の下に表示する', async () => {
  const wrapper = await _mountGroup({ errorMessages: ['1つ目のエラー。', '2つ目のエラー。'] })

  // 配列は、半角スペースでつないで表示し、グループから参照する
  const error = wrapper.get('#g-error')
  expect(error.text()).toBe('1つ目のエラー。 2つ目のエラー。')
  expect(error.attributes('role')).toBe('alert')
  expect(wrapper.get('fieldset').attributes('aria-describedby')).toBe('g-error')
})

test('選択肢ごと、またはグループ全体を、選べない状態にする', async () => {
  // 選択肢ごと：「C」だけ選べない
  const partial = await _mountGroup()
  const inputs = partial.findAll<HTMLInputElement>('input[type="checkbox"]')
  expect(inputs.map((input) => input.element.disabled)).toEqual([false, false, true])

  // グループ全体：すべて選べない
  const all = await _mountGroup({ disabled: true })
  expect(all.get<HTMLFieldSetElement>('fieldset').element.disabled).toBe(true)
  expect(
    all.findAll<HTMLInputElement>('input[type="checkbox"]').every((input) => input.element.disabled),
  ).toBe(true)
})
