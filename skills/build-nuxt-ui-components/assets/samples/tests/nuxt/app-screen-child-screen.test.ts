import { mountSuspended } from '@nuxt/test-utils/runtime'
import { h } from 'vue'
import { expect, test, vi } from 'vitest'
import AppScreenChildScreen from '~/components/app/screen/AppScreenChildScreen.vue'

/**
 * 子画面を、開いた状態で描く。
 * 本文（既定のスロット）に入力欄、主な操作（actions スロット）に「登録」のボタンを置く。
 *
 * @param props 子画面に渡す props（modelValue と title 以外）
 * @returns 描いた部品
 */
async function _mountChildScreen(props: { id?: string; closeLabel?: string } = {}) {
  const wrapper = await mountSuspended(AppScreenChildScreen, {
    props: { modelValue: true, title: 'ファイルの選択', ...props },
    slots: {
      default: () => h('input', { 'data-testid': 'body-input' }),
      actions: () => h('button', { 'data-testid': 'action-button' }, '登録'),
    },
  })
  return wrapper
}

/**
 * 子画面の根の要素を、body から探す（v-dialog の中身は、body に出る）。
 *
 * @returns 子画面の根の要素
 */
function _childScreen(): HTMLElement {
  const element = document.body.querySelector<HTMLElement>('.child-screen')
  expect(element).not.toBeNull()
  return element!
}

test('開くと、親画面の上に、タイトルを付けた子画面を重ねて表示する', async () => {
  await _mountChildScreen({ id: 'upload' })

  // 子画面は、重ねて開く画面として、id とタイトルの読み上げの名前を持つ
  await vi.waitFor(() => _childScreen())
  const screen = _childScreen()
  expect(screen.id).toBe('upload')
  expect(screen.getAttribute('role')).toBe('dialog')
  expect(screen.getAttribute('aria-label')).toBe('ファイルの選択')
  expect(screen.closest('.v-overlay')?.classList.contains('v-overlay--active')).toBe(true)

  // タイトルは、画面名と同じ大きさの見出し（h2）で、id は `<id>-title` である
  const title = screen.querySelector('h2')!
  expect(title.id).toBe('upload-title')
  expect(title.textContent?.trim()).toBe('ファイルの選択')
  expect(title.classList.contains('app-text-page-title')).toBe(true)
})

test('本文の領域に、画面が渡した内容を表示する', async () => {
  await _mountChildScreen()
  await vi.waitFor(() => _childScreen())
  const body = _childScreen().querySelector('.child-screen__body')!
  expect(body.querySelector('[data-testid="body-input"]')).not.toBeNull()
})

test('閉じるボタンは、左端に「キャンセル（Esc）」と表示し、押すと閉じる', async () => {
  const wrapper = await _mountChildScreen({ id: 'upload' })
  await vi.waitFor(() => _childScreen())

  // 閉じるボタンは、業務ボタンエリアの最初の要素で、id は `<id>-close` である
  const footer = _childScreen().querySelector('.child-screen__footer')!
  const close = footer.querySelector<HTMLElement>('#upload-close')!
  expect(footer.firstElementChild).toBe(close)
  expect(close.textContent?.trim()).toBe('キャンセル（Esc）')

  close.click()
  expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([false])
})

test('closeLabel を指定すると、閉じるボタンの名前が、その文字に「（Esc）」を付けたものになる', async () => {
  await _mountChildScreen({ id: 'upload', closeLabel: '閉じる' })
  await vi.waitFor(() => _childScreen())
  expect(document.body.querySelector('#upload-close')?.textContent?.trim()).toBe('閉じる（Esc）')
})

test('Escapeキーを押すと、閉じる', async () => {
  const wrapper = await _mountChildScreen()
  await vi.waitFor(() => _childScreen())

  _childScreen().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))

  await vi.waitFor(() => expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([false]))
})

test('actions スロットのボタンは、業務ボタンエリアの右端に置く', async () => {
  await _mountChildScreen()
  await vi.waitFor(() => _childScreen())

  // 業務ボタンエリアの並びが、閉じる、余白、主な操作の順である
  const footer = _childScreen().querySelector('.child-screen__footer')!
  const children = Array.from(footer.children)
  const spacer = children.findIndex((child) => child.classList.contains('v-spacer'))
  const action = children.findIndex(
    (child) => child.getAttribute('data-testid') === 'action-button',
  )
  expect(spacer).toBeGreaterThan(0)
  expect(action).toBeGreaterThan(spacer)
  expect(children[action]!.textContent).toBe('登録')
})
