import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import { h, nextTick } from 'vue'
import AppFeedbackLoading from '~/components/app/feedback/AppFeedbackLoading.vue'

/**
 * 読み込み表示を、対象領域（入力欄とボタン）を入れて、body に描く。
 *
 * @param props - 部品に渡す属性
 * @returns 描いた部品
 */
async function _mountLoading(props: Record<string, unknown>) {
  const wrapper = await mountSuspended(AppFeedbackLoading, {
    props: { loading: false, ...props },
    slots: {
      default: () =>
        h('div', [
          h('div', { class: 'field' }, [h('input', { id: 'keep-input' })]),
          h('button', { id: 'other-button' }, '別のボタン'),
        ]),
    },
    attachTo: document.body,
  })
  return wrapper
}

/**
 * 読み込み表示の状態表示（role=status）を、body から探す。
 *
 * @returns 状態表示の要素。ないときは null
 */
function _findStatus(): HTMLElement | null {
  return document.body.querySelector<HTMLElement>('[role="status"]')
}

test('処理中は、指定したラベルの読み込み表示を重ね、読み込み中であることを示す', async () => {
  const wrapper = await _mountLoading({ loading: false, label: '保存中' })
  await wrapper.setProps({ loading: true })

  // 読み込み表示（進行表示とラベル）が出る
  await vi.waitFor(() => expect(_findStatus()).not.toBeNull())
  expect(_findStatus()!.textContent).toContain('保存中')
  expect(_findStatus()!.querySelector('.v-progress-circular')).not.toBeNull()
  // 読み込み中であることを aria-busy で示す
  expect(wrapper.find('.loading-container').attributes('aria-busy')).toBe('true')
})

test('ラベルを省略したときは、「読み込み中」と出す', async () => {
  const wrapper = await _mountLoading({ loading: false })
  await wrapper.setProps({ loading: true })

  await vi.waitFor(() => expect(_findStatus()).not.toBeNull())
  expect(_findStatus()!.textContent).toContain('読み込み中')
})

test('処理していないときは、読み込み表示を出さず、対象領域を操作できる', async () => {
  const wrapper = await _mountLoading({ loading: false })
  await nextTick()

  expect(_findStatus()).toBeNull()
  expect(wrapper.find('.loading-container').attributes('aria-busy')).toBe('false')
  expect(document.getElementById('keep-input')!.closest('[inert]')).toBeNull()
})

test('処理中は、対象領域を操作不可（inert）にし、終わると戻す', async () => {
  const wrapper = await _mountLoading({ loading: false })

  // 処理中は、対象領域の中の入力欄とボタンが、操作不可の要素の中に入る
  await wrapper.setProps({ loading: true })
  expect(document.getElementById('keep-input')!.closest('[inert]')).not.toBeNull()
  expect(document.getElementById('other-button')!.closest('[inert]')).not.toBeNull()

  // 処理が終わると、操作できる
  await wrapper.setProps({ loading: false })
  expect(document.getElementById('keep-input')!.closest('[inert]')).toBeNull()
  expect(document.getElementById('other-button')!.closest('[inert]')).toBeNull()
})

test('keepFocus の入力部品にフォーカスがあるときは、その部品を操作不可にせず、読み込み中の状態にする', async () => {
  // フォーカスを維持する入力部品（getElement と setBusy を持つ）の代わり
  const setBusy = vi.fn()
  const target = { getElement: () => document.getElementById('keep-input'), setBusy }
  const wrapper = await _mountLoading({ loading: false, keepFocus: [target] })
  document.getElementById('keep-input')!.focus()

  // 処理中は、入力欄までの経路は操作可能のまま、兄弟のボタンだけを操作不可にする
  await wrapper.setProps({ loading: true })
  expect(document.getElementById('keep-input')!.closest('[inert]')).toBeNull()
  expect(document.getElementById('other-button')!.closest('[inert]')).not.toBeNull()
  expect(document.activeElement).toBe(document.getElementById('keep-input'))
  expect(setBusy).toHaveBeenLastCalledWith(true)

  // 処理が終わると、読み込み中の状態を戻し、ボタンも操作できる
  await wrapper.setProps({ loading: false })
  expect(setBusy).toHaveBeenLastCalledWith(false)
  expect(document.getElementById('other-button')!.closest('[inert]')).toBeNull()
})
