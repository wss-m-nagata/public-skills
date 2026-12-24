import { mountSuspended } from '@nuxt/test-utils/runtime'
import { h } from 'vue'
import { expect, test, vi } from 'vitest'
import AppFeedbackConfirmDialog from '~/components/app/feedback/AppFeedbackConfirmDialog.vue'

/**
 * 確認ダイアログを、開いた状態で描く。
 * v-model の更新は、部品の props へ戻す。
 *
 * @param props 部品に渡す props（modelValue 以外）
 * @param slot 既定スロットに差し込む文字。指定しない場合は、差し込まない
 * @returns 描いた部品
 */
async function _mountDialog(props: Record<string, unknown>, slot?: string) {
  const wrapper = await mountSuspended(AppFeedbackConfirmDialog, {
    props: {
      id: 'cd',
      title: '更新の確認',
      message: '入力した内容で更新します。よろしいですか。',
      executeLabel: '更新',
      ...props,
      modelValue: true,
      'onUpdate:modelValue': (value: boolean) => wrapper.setProps({ modelValue: value }),
    },
    // テストの道具（@vue/test-utils）は、既定で Transition を、開閉の完了（after-leave）を知らせない形に置き換える。
    // 閉じる動作の完了後に知らせる cancel を確かめるため、置き換えない
    global: { stubs: { transition: false } },
    slots: slot === undefined ? undefined : { default: () => h('span', { id: 'cd-slot' }, slot) },
  })
  // ダイアログの中身は body へ出るため、出るまで待つ
  await vi.waitFor(() => expect(document.getElementById('cd')).not.toBeNull())
  return wrapper
}

/**
 * body に出たダイアログの中から、id で要素を取る。
 *
 * @param id 要素の id
 * @returns 見つけた要素
 */
function _byId(id: string): HTMLElement {
  const element = document.getElementById(id)
  expect(element).not.toBeNull()
  return element!
}

test('タイトル、本文、実行ボタンの名前を表示し、実行ボタンを押すと submit を知らせる', async () => {
  const wrapper = await _mountDialog({})

  // 表示の確認
  const dialog = _byId('cd')
  expect(dialog.querySelector('h2')?.textContent).toBe('更新の確認')
  expect(dialog.textContent).toContain('入力した内容で更新します。よろしいですか。')
  expect(_byId('cd-execute').textContent).toContain('更新（F12）')

  // 実行ボタンを押す
  _byId('cd-execute').click()
  expect(wrapper.emitted('submit')).toHaveLength(1)
})

test('確認文字を指定すると、入力した文字が一致するまで実行ボタンを押せない', async () => {
  await _mountDialog({ requireText: '営業部', requireLabel: '分類名' })

  // 入力前は押せない
  const execute = _byId('cd-execute') as HTMLButtonElement
  expect(execute.disabled).toBe(true)

  // 一致しない文字では押せない
  const input = _byId('cd-input') as HTMLInputElement
  input.value = '営業'
  input.dispatchEvent(new Event('input'))
  await vi.waitFor(() => expect(execute.disabled).toBe(true))

  // 一致する文字で押せる
  input.value = '営業部'
  input.dispatchEvent(new Event('input'))
  await vi.waitFor(() => expect(execute.disabled).toBe(false))
})

test('キャンセルを押すと閉じ、閉じる動作の完了後に cancel を知らせる', async () => {
  const wrapper = await _mountDialog({})

  _byId('cd-cancel').click()

  // 閉じる（v-model を false にする）
  await vi.waitFor(() => expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([false]))
  // 閉じる動作の完了後に、cancel を知らせる
  await vi.waitFor(() => expect(wrapper.emitted('cancel')).toHaveLength(1))
  expect(wrapper.emitted('submit')).toBeUndefined()
})

test('F12で実行する。確認文字が一致しないときは、F12でも実行しない', async () => {
  // 確認文字がないとき
  const first = await _mountDialog({})
  _byId('cd').dispatchEvent(new KeyboardEvent('keydown', { key: 'F12', bubbles: true }))
  expect(first.emitted('submit')).toHaveLength(1)
  first.unmount()
  await vi.waitFor(() => expect(document.getElementById('cd')).toBeNull())

  // 確認文字が一致しないとき
  const second = await _mountDialog({ requireText: '営業部' })
  _byId('cd').dispatchEvent(new KeyboardEvent('keydown', { key: 'F12', bubbles: true }))
  expect(second.emitted('submit')).toBeUndefined()
})

test('Escでキャンセルする', async () => {
  const wrapper = await _mountDialog({})

  _byId('cd').dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))

  await vi.waitFor(() => expect(wrapper.emitted('update:modelValue')?.at(-1)).toEqual([false]))
  await vi.waitFor(() => expect(wrapper.emitted('cancel')).toHaveLength(1))
})

test('差し込んだ内容を、本文の下に枠線付きで表示する', async () => {
  await _mountDialog({}, '営業部（D001）')

  // 差し込んだ内容は、枠線付きの領域の中に出る
  const slot = _byId('cd-slot')
  expect(slot.textContent).toBe('営業部（D001）')
  expect(slot.closest('.confirm-dialog__content')?.classList.contains('v-sheet--border')).toBe(true)
})

test('実行ボタンのアイコンは、既定では色に合わせて出し、指定したものに替え、null なら出さない', async () => {
  // 既定（primary は保存、error は削除）
  const primary = await _mountDialog({})
  expect(_byId('cd-execute').querySelector('.mdi-content-save-outline')).not.toBeNull()
  primary.unmount()
  await vi.waitFor(() => expect(document.getElementById('cd')).toBeNull())
  const danger = await _mountDialog({ executeColor: 'error' })
  expect(_byId('cd-execute').querySelector('.mdi-delete-outline')).not.toBeNull()
  danger.unmount()
  await vi.waitFor(() => expect(document.getElementById('cd')).toBeNull())

  // 指定したアイコン
  const specified = await _mountDialog({ executeIcon: 'mdi-exit-to-app' })
  expect(_byId('cd-execute').querySelector('.mdi-exit-to-app')).not.toBeNull()
  specified.unmount()
  await vi.waitFor(() => expect(document.getElementById('cd')).toBeNull())

  // null ならアイコンを出さない
  await _mountDialog({ executeIcon: null })
  expect(_byId('cd-execute').querySelector('.v-icon')).toBeNull()
})
