import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import AppFormHelp from '~/components/app/form/AppFormHelp.vue'

/**
 * 補足ボタンを、body に付けて描く。
 *
 * @param props 既定の値に足す、または上書きする props
 * @returns 描いた部品
 */
async function _mount(props: Record<string, unknown> = {}) {
  const wrapper = await mountSuspended(AppFormHelp, {
    props: { label: '商品について', text: '1行目。2行目。', ...props },
    attachTo: document.body,
  })
  return wrapper
}

/**
 * body に出た吹き出しを返す。出ていなければ null を返す。
 *
 * @returns 吹き出しの要素
 */
function _bubble() {
  return document.body.querySelector<HTMLElement>('.app-form-help-text')
}

test('マウスを載せている間、説明を句点の後で改行して吹き出しに表示し、離すと閉じる', async () => {
  const wrapper = await _mount()
  const button = wrapper.find('button[aria-label="商品について"]')

  // 載せると開く
  await button.trigger('mouseenter')
  await vi.waitFor(() => expect(_bubble()).not.toBeNull())
  expect(_bubble()!.textContent!.trim()).toBe('1行目。\n2行目。')

  // 離すと閉じる
  await button.trigger('mouseleave')
  // 開いている吹き出しには、Vuetify が v-overlay--active を付ける
  await vi.waitFor(() =>
    expect(_bubble()!.closest('.v-overlay')!.classList.contains('v-overlay--active')).toBe(false),
  )
})

test('押すと吹き出しを固定し、もう一度押すと固定を解除する', async () => {
  const wrapper = await _mount()
  const button = wrapper.find('button[aria-label="商品について"]')

  // 押すと固定し、塗りつぶしのアイコンにする
  await button.trigger('click')
  await vi.waitFor(() => expect(_bubble()).not.toBeNull())
  expect(button.attributes('aria-pressed')).toBe('true')
  expect(button.find('.mdi-help-circle').exists()).toBe(true)

  // もう一度押すと、固定を解除する
  await button.trigger('click')
  expect(button.attributes('aria-pressed')).toBe('false')
  expect(button.find('.mdi-help-circle-outline').exists()).toBe(true)
})

test('アクセスキーを指定すると、Alt＋そのキーで押せるようにする', async () => {
  const wrapper = await _mount({ accessKey: 'h' })
  const button = wrapper.find('button[aria-label="商品について"]')

  expect(button.attributes('accesskey')).toBe('h')
  expect(button.attributes('aria-keyshortcuts')).toBe('Alt+H')
})
