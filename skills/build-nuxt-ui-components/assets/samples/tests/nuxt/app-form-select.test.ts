import { mountSuspended } from '@nuxt/test-utils/runtime'
import { defineComponent, h, nextTick } from 'vue'
import { expect, test, vi } from 'vitest'
import AppFormSelect from '~/components/app/form/AppFormSelect.vue'

// 選択肢
const ITEMS = [
  { title: '東京', value: 'tokyo' },
  { title: '大阪', value: 'osaka' },
]

/**
 * 選択欄を描く。
 *
 * @param props 部品へ渡す props（id、label、items は既定の値を渡す）
 * @returns 描いた部品
 */
async function _mountSelect(props: Record<string, unknown>) {
  const wrapper = await mountSuspended(AppFormSelect, {
    props: { id: 'area', label: '地域', items: ITEMS, modelValue: null, ...props },
    attachTo: document.body,
  })
  return wrapper
}

/**
 * 選択欄の一覧を開き、開くまで待つ。
 *
 * @param root 選択欄を含む要素
 */
async function _openMenu(root: Element) {
  root.querySelector('.v-field')!.dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))
  await vi.waitFor(() => expect(document.body.querySelectorAll('.v-list-item').length).toBe(2))
}

test('一覧を開いて選んだ値を、v-modelへ知らせる', async () => {
  const wrapper = await _mountSelect({ modelValue: 'tokyo' })

  // 選ばれている値の名前を、選択欄に出す
  expect(wrapper.find('.v-select__selection').text()).toBe('東京')

  // 一覧（body に出る）から「大阪」を選ぶ
  await _openMenu(wrapper.element)
  const osaka = [...document.body.querySelectorAll<HTMLElement>('.v-list-item')].find(
    (item) => item.textContent?.trim() === '大阪',
  )
  osaka!.click()
  await nextTick()
  expect(wrapper.emitted('update:modelValue')).toEqual([['osaka']])
})

test('ラベルを選択欄に関連付けて表示し、必須のときは必須を付ける', async () => {
  const wrapper = await _mountSelect({ required: true })

  expect(wrapper.find('label[for="area"]').text()).toBe('地域 ※必須')
  expect(wrapper.find('input#area').attributes('required')).toBeDefined()
})

test('画面から渡したエラーを、選択欄の下に表示する', async () => {
  const wrapper = await _mountSelect({ errorMessages: '地域を選んでください。' })

  expect(wrapper.find('.v-messages').text()).toBe('地域を選んでください。')
})

test('無効のときは、選べない状態にする', async () => {
  const wrapper = await _mountSelect({ disabled: true })

  expect(wrapper.find('.v-input').classes()).toContain('v-input--disabled')
  expect(wrapper.find('input#area').attributes('disabled')).toBeDefined()
})

test('一覧を閉じたEscapeは親へ伝えず、一覧を開いていないときのEscapeは親へ伝える', async () => {
  // 親の部品は、伝わったEscapeを数える
  const parentKeydown = vi.fn()
  const Parent = defineComponent({
    setup() {
      return () =>
        h('div', { onKeydown: parentKeydown }, [
          h(AppFormSelect, { id: 'area', label: '地域', items: ITEMS, modelValue: null }),
        ])
    },
  })
  const wrapper = await mountSuspended(Parent, { attachTo: document.body })
  const input = wrapper.find('input#area').element

  // 一覧を開いた状態のEscapeは、一覧を閉じるだけで、親へ伝えない
  await _openMenu(wrapper.element)
  input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
  await nextTick()
  expect(parentKeydown).not.toHaveBeenCalled()

  // 一覧を開いていない状態のEscapeは、親へ伝える
  input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
  expect(parentKeydown).toHaveBeenCalledTimes(1)
})
