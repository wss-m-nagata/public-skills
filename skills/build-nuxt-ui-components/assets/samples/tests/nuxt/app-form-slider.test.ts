import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormSlider from '~/components/app/form/AppFormSlider.vue'

/**
 * スライダーを、最小0、最大10、刻み2、値4で描く。
 *
 * @returns 描いた部品
 */
async function _mountSlider() {
  return mountSuspended(AppFormSlider, {
    props: { label: '表示する階層', min: 0, max: 10, step: 2, modelValue: 4 },
  })
}

test('項目の名前と、選べる範囲、選んでいる値を表示する', async () => {
  const wrapper = await _mountSlider()

  // 項目の名前
  expect(wrapper.text()).toContain('表示する階層')
  // つまみに、選べる範囲と選んでいる値が付く
  const thumb = wrapper.get('[role="slider"]')
  expect(thumb.attributes('aria-valuemin')).toBe('0')
  expect(thumb.attributes('aria-valuemax')).toBe('10')
  expect(thumb.attributes('aria-valuenow')).toBe('4')
})

test('キーでつまみを動かすと、刻みの分だけ変えた値を知らせる', async () => {
  const wrapper = await _mountSlider()

  // 右へ1つ動かすと、刻み（2）だけ増える
  await wrapper.get('[role="slider"]').trigger('keydown', { key: 'ArrowRight' })
  expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([6])
})

test('つまみの上でキーを離すと、end を知らせる', async () => {
  const wrapper = await _mountSlider()

  await wrapper.get('[role="slider"]').trigger('keyup', { key: 'ArrowRight' })
  expect(wrapper.emitted('end')).toHaveLength(1)
})
