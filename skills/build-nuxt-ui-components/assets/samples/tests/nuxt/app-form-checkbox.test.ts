import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormCheckbox from '~/components/app/form/AppFormCheckbox.vue'

test('項目の名前を表示し、押すとチェックを付けたことを知らせる', async () => {
  const wrapper = await mountSuspended(AppFormCheckbox, {
    props: { label: '除外した行も表示する', modelValue: false },
  })

  // 項目の名前
  expect(wrapper.get('label').text()).toBe('除外した行も表示する')

  // 押すと、チェックを付けたことを知らせる
  await wrapper.get('input[type="checkbox"]').setValue(true)
  expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([true])
})

test('チェックを付けた状態で押すと、チェックを外したことを知らせる', async () => {
  const wrapper = await mountSuspended(AppFormCheckbox, {
    props: { label: '除外した行も表示する', modelValue: true },
  })

  const input = wrapper.get<HTMLInputElement>('input[type="checkbox"]')
  expect(input.element.checked).toBe(true)
  await input.setValue(false)
  expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([false])
})

test('disabled を指定すると、操作できない', async () => {
  const wrapper = await mountSuspended(AppFormCheckbox, {
    props: { label: '除外した行も表示する', modelValue: false, disabled: true },
  })

  expect(wrapper.get<HTMLInputElement>('input[type="checkbox"]').element.disabled).toBe(true)
})
