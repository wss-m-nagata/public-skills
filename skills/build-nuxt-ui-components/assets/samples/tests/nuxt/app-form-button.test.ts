import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import AppFormButton from '~/components/app/form/AppFormButton.vue'

/**
 * ボタンを描く。
 *
 * @param props 部品へ渡す props
 * @param label ボタンの文字（既定のスロット）
 * @returns 描いた部品と、押されたときに呼ばれる処理
 */
async function _mountButton(props: Record<string, unknown>, label: string) {
  const onClick = vi.fn()
  const wrapper = await mountSuspended(AppFormButton, {
    props,
    attrs: { onClick },
    slots: { default: () => label },
  })
  return { wrapper, onClick }
}

/**
 * window でキーを押す。
 *
 * @param init 押すキーの情報
 * @returns 送ったキーのイベント
 */
function _pressKey(init: KeyboardEventInit): KeyboardEvent {
  const event = new KeyboardEvent('keydown', { cancelable: true, ...init })
  window.dispatchEvent(event)
  return event
}

test('渡した文字のボタンを表示し、押すと click を知らせる', async () => {
  const { wrapper, onClick } = await _mountButton({ color: 'primary' }, '検索')

  // v-btn のボタンとして、渡した文字を出す
  const button = wrapper.find('button')
  expect(button.classes()).toContain('v-btn')
  expect(button.text()).toBe('検索')

  await button.trigger('click')
  expect(onClick).toHaveBeenCalledTimes(1)
})

test('ファンクションキーを指定すると、文字の末尾にキーを出し、そのキーでボタンを押す', async () => {
  const { wrapper, onClick } = await _mountButton({ shortcut: 'F3' }, '検索')

  const button = wrapper.find('button')
  expect(button.text()).toBe('検索（F3）')
  expect(button.attributes('aria-keyshortcuts')).toBe('F3')

  // 割り当てたキーは、ブラウザーの機能を止めて、ボタンを押す
  const event = _pressKey({ key: 'F3' })
  expect(event.defaultPrevented).toBe(true)
  expect(onClick).toHaveBeenCalledTimes(1)

  // 割り当てていないキーでは、押さない
  _pressKey({ key: 'F2' })
  expect(onClick).toHaveBeenCalledTimes(1)
})

test('アクセスキーを指定すると、文字の末尾に英字だけを出し、Alt＋英字でボタンを押す', async () => {
  const { wrapper, onClick } = await _mountButton({ shortcut: 'Alt+N' }, '新規')

  const button = wrapper.find('button')
  expect(button.text()).toBe('新規（N）')
  expect(button.attributes('aria-keyshortcuts')).toBe('Alt+N')

  // Altを押さない英字では押さず、Alt＋英字で押す
  _pressKey({ key: 'n' })
  expect(onClick).not.toHaveBeenCalled()
  _pressKey({ key: 'n', altKey: true })
  expect(onClick).toHaveBeenCalledTimes(1)
})

test('押せない状態では、割り当てたキーを押しても、ボタンを押さない', async () => {
  const { wrapper, onClick } = await _mountButton({ shortcut: 'F3', disabled: true }, '検索')

  expect(wrapper.find('button').attributes('disabled')).toBeDefined()

  // ブラウザーの機能は止めるが、ボタンは押さない
  const event = _pressKey({ key: 'F3' })
  expect(event.defaultPrevented).toBe(true)
  expect(onClick).not.toHaveBeenCalled()
})

test('同じキーは後から表示したボタンだけが受け、取り除くと元のボタンに戻る', async () => {
  const footer = await _mountButton({ shortcut: 'F12' }, '更新')
  const panel = await _mountButton({ shortcut: 'F12' }, '追加')

  // パネルが表示されている間は、F12は追加だけを実行する
  expect(_pressKey({ key: 'F12' }).defaultPrevented).toBe(true)
  expect(panel.onClick).toHaveBeenCalledTimes(1)
  expect(footer.onClick).not.toHaveBeenCalled()

  // フッターはマウスで操作できる
  await footer.wrapper.find('button').trigger('click')
  expect(footer.onClick).toHaveBeenCalledTimes(1)

  // パネルを閉じると、フッターがF12を受け取る
  panel.wrapper.unmount()
  _pressKey({ key: 'F12' })
  expect(footer.onClick).toHaveBeenCalledTimes(2)
  expect(panel.onClick).toHaveBeenCalledTimes(1)
})

test('後から表示した同じキーのボタンが無効でも元のボタンは押さない', async () => {
  const footer = await _mountButton({ shortcut: 'F12' }, '更新')
  const panel = await _mountButton({ shortcut: 'F12', disabled: true }, '追加')

  expect(_pressKey({ key: 'F12' }).defaultPrevented).toBe(true)
  expect(panel.onClick).not.toHaveBeenCalled()
  expect(footer.onClick).not.toHaveBeenCalled()
})

test('押せない状態で、フォーカスを当てられるようにすると、disabled属性を付けず、押しても何もしない', async () => {
  const { wrapper, onClick } = await _mountButton(
    { disabled: true, focusableWhenDisabled: true },
    '登録',
  )

  const button = wrapper.find('button')
  expect(button.attributes('disabled')).toBeUndefined()
  expect(button.attributes('aria-disabled')).toBe('true')

  await button.trigger('click')
  expect(onClick).not.toHaveBeenCalled()
})

test('文字の前後の空白を除き、キーの表示との間に空白を入れない', async () => {
  const { wrapper } = await _mountButton({ shortcut: 'F2' }, '\n  クリア\n  ')

  expect(wrapper.find('button').text()).toBe('クリア（F2）')
})

test('クリックを元のMouseEventのまま一度だけ通知する', async () => {
  const { wrapper, onClick } = await _mountButton({}, '検索')
  const event = new MouseEvent('click', { bubbles: true, cancelable: true })
  wrapper.find('button').element.dispatchEvent(event)
  expect(wrapper.emitted('click')).toEqual([[event]])
  expect(onClick).toHaveBeenCalledExactlyOnceWith(event)

  await wrapper.setProps({ disabled: true, focusableWhenDisabled: true })
  wrapper.find('button').element.dispatchEvent(new MouseEvent('click', { bubbles: true }))
  expect(wrapper.emitted('click')).toHaveLength(1)
  expect(onClick).toHaveBeenCalledTimes(1)
})
