import { mountSuspended } from '@nuxt/test-utils/runtime'
import { defineComponent, h } from 'vue'
import { RouterLink } from 'vue-router'
import { afterEach, expect, test, vi } from 'vitest'
import { VLayout } from 'vuetify/components'
import AppScreenFooter from '~/components/app/screen/AppScreenFooter.vue'

afterEach(() => {
  vi.restoreAllMocks()
})

/**
 * 業務ボタンエリアを、アプリと同じく v-layout の中に描く。
 * 左側（left スロット）に「左」、右側（既定のスロット）に「右」のボタンを置く。
 *
 * @param props 業務ボタンエリアに渡す props
 * @returns 描いた部品
 */
async function _mountFooter(props: { backTo?: string; label?: string } = {}) {
  const wrapper = await mountSuspended(
    defineComponent({
      setup() {
        return () =>
          h(VLayout, null, () =>
            h(AppScreenFooter, props, {
              left: () => h('button', { 'data-testid': 'left-button' }, '左'),
              default: () => h('button', { 'data-testid': 'right-button' }, '右'),
            }),
          )
      },
    }),
    // テストの環境では、RouterLink が登録されないため、戻るボタン（to の指定）がリンクにならない。アプリと同じく登録する
    { global: { components: { RouterLink } } },
  )
  return wrapper
}

test('戻り先を指定すると、左端に戻るボタンを置く', async () => {
  const wrapper = await _mountFooter({ backTo: '/org' })

  // 戻るボタンは、Footer の最初の要素で、移動先は戻り先である
  const footer = wrapper.find('[data-testid="app-footer"]')
  const back = wrapper.find('[data-testid="back-button"]')
  expect(back.exists()).toBe(true)
  expect(back.text()).toBe('戻る（F4）')
  expect(back.attributes('href')).toBe('/org')
  expect(footer.element.querySelector('[data-testid="back-button"]')).toBe(
    footer.element.querySelector('a, button'),
  )
})

test('戻り先を指定しないと、戻るボタンを置かない', async () => {
  const wrapper = await _mountFooter()
  expect(wrapper.find('[data-testid="back-button"]').exists()).toBe(false)
})

test('F4を押すと、戻り先へ移動する', async () => {
  const push = vi.spyOn(useRouter(), 'push')
  await _mountFooter({ backTo: '/org' })

  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'F4', bubbles: true }))

  await vi.waitFor(() => expect(push).toHaveBeenCalled())
  expect(push.mock.calls[0]![0]).toBe('/org')
})

test('left スロットのボタンは、戻るボタンの右に、既定のスロットのボタンは、右側に置く', async () => {
  const wrapper = await _mountFooter({ backTo: '/org' })

  // Footer の子要素の並びが、戻る、左、余白、右の順である
  const children = Array.from(
    wrapper.find('[data-testid="app-footer"]').element.querySelectorAll('*'),
  )
  const back = children.indexOf(wrapper.find('[data-testid="back-button"]').element)
  const left = children.indexOf(wrapper.find('[data-testid="left-button"]').element)
  const spacer = children.indexOf(wrapper.find('.v-spacer').element)
  const right = children.indexOf(wrapper.find('[data-testid="right-button"]').element)
  expect(back).toBeLessThan(left)
  expect(left).toBeLessThan(spacer)
  expect(spacer).toBeLessThan(right)
})

test('読み上げの名前は、既定で「画面の操作」、label を指定すると、その文字になる', async () => {
  const defaultWrapper = await _mountFooter()
  expect(defaultWrapper.find('[data-testid="app-footer"]').attributes('aria-label')).toBe(
    '画面の操作',
  )

  const labeledWrapper = await _mountFooter({ label: '検索の操作' })
  expect(labeledWrapper.find('[data-testid="app-footer"]').attributes('aria-label')).toBe(
    '検索の操作',
  )
})
