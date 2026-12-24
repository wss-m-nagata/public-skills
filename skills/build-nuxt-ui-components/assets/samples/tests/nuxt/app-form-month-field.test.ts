import { mountSuspended } from '@nuxt/test-utils/runtime'
import { nextTick } from 'vue'
import { afterEach, expect, test, vi } from 'vitest'
import AppFormMonthField from '~/components/app/form/AppFormMonthField.vue'

// ローディング部品が使う、部品の公開関数
type _Exposed = {
  getElement: () => HTMLElement | null
  setBusy: (busy: boolean) => void
}

afterEach(() => {
  vi.useRealTimers()
})

/**
 * 年月欄を、確定した年月「2026-01」で描く。
 *
 * @param props 部品へ渡す、追加の props
 * @returns 描いた部品
 */
async function _mountMonth(props: Record<string, unknown> = {}) {
  return mountSuspended(AppFormMonthField, {
    props: { id: 'month', label: '対象年月', modelValue: '2026-01', ...props },
  })
}

test('入力のたびに欄の値を知らせ、最後の入力から300ミリ秒たって1回だけ確定する', async () => {
  const wrapper = await _mountMonth()
  vi.useFakeTimers()
  const input = wrapper.find('input')

  // 続けて2回入力する。欄の値は、入力のたびに知らせる
  await input.setValue('2026-02')
  vi.advanceTimersByTime(100)
  await input.setValue('2026-03')
  expect(wrapper.emitted('update:draft')!.slice(-2)).toEqual([['2026-02'], ['2026-03']])

  // 最後の入力から300ミリ秒たつまでは、確定しない
  vi.advanceTimersByTime(299)
  expect(wrapper.emitted('update:modelValue')).toBeUndefined()
  vi.advanceTimersByTime(1)
  expect(wrapper.emitted('update:modelValue')).toEqual([['2026-03']])
})

test('上限を超える年月は、上限にして確定する', async () => {
  const wrapper = await _mountMonth({ max: '2026-06' })
  vi.useFakeTimers()

  // テストの環境（happy-dom）は、max を超える値を入力欄に入れると空にするため、欄の値は v-model:draft から渡す
  await wrapper.setProps({ draft: '2026-09' })
  vi.advanceTimersByTime(300)
  await nextTick()
  expect(wrapper.emitted('update:modelValue')).toEqual([['2026-06']])
  expect(wrapper.emitted('update:draft')!.at(-1)).toEqual(['2026-06'])
})

test('空のまま欄から離れると、確定せずに、確定した年月に戻す', async () => {
  const wrapper = await _mountMonth()
  vi.useFakeTimers()
  const input = wrapper.find('input')

  await input.setValue('')
  await input.trigger('blur')
  vi.advanceTimersByTime(300)
  await nextTick()
  expect(input.element.value).toBe('2026-01')
  expect(wrapper.emitted('update:modelValue')).toBeUndefined()
})

test('画面が確定した年月を変えると、欄の値も同じ年月にそろえる', async () => {
  const wrapper = await _mountMonth()

  await wrapper.setProps({ modelValue: '2026-05' })
  expect(wrapper.find('input').element.value).toBe('2026-05')
})

test('ローディング部品の窓口から、入力欄の要素を取り出し、読み込み中にできる', async () => {
  const wrapper = await _mountMonth()
  const exposed = wrapper.vm as unknown as _Exposed
  const input = wrapper.find('input')

  expect(exposed.getElement()).toBe(input.element)
  exposed.setBusy(true)
  await nextTick()
  expect(input.attributes('readonly')).toBeDefined()
  exposed.setBusy(false)
  await nextTick()
  expect(input.attributes('readonly')).toBeUndefined()
})
