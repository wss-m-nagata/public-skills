import { mountSuspended } from '@nuxt/test-utils/runtime'
import { afterEach, expect, test, vi } from 'vitest'
import AppFeedbackNotification from '~/components/app/feedback/AppFeedbackNotification.vue'
import type { NotificationKind } from '~/types/app/notification'

afterEach(() => {
  vi.useRealTimers()
})

/**
 * 通知を、出した状態で描く。
 *
 * @param message 表示するメッセージ
 * @param kind 表示する通知の種別
 * @returns 描いた部品
 */
async function _mountNotification(message = '更新しました。', kind: NotificationKind = 'info') {
  const wrapper = await mountSuspended(AppFeedbackNotification, {
    props: { message, kind, visible: true },
  })
  // 通知の中身は body へ出るため、出るまで待つ
  await vi.waitFor(() => expect(document.body.querySelector('[role="status"]')).not.toBeNull())
  return wrapper
}

test('受け取ったメッセージを画面上部の中央に表示する', async () => {
  await _mountNotification()

  expect(document.body.querySelector('[role="status"]')?.textContent).toContain('更新しました。')
  expect(document.body.querySelector('.v-snackbar--top.v-snackbar--center [role="status"]')).not.toBeNull()
})

test('メッセージの改行と句点をそのまま表示する', async () => {
  const message = '更新できませんでした。入力内容を確認してください。\n確認後にもう一度更新してください。'
  await _mountNotification(message)

  expect(document.body.querySelector('[role="status"] .app-message-lines')?.textContent).toBe(message)
})

test.each([
  ['success', '成功', 'mdi-check-circle-outline', 'success'],
  ['error', 'エラー', 'mdi-alert-circle.text-error', 'surface'],
  ['info', 'お知らせ', 'mdi-information-outline', 'info'],
  ['warning', '警告', 'mdi-alert-outline', 'warning'],
] as const)('%s の通知に種別名とアイコンを表示する', async (kind, label, icon, background) => {
  await _mountNotification('処理結果の通知です。', kind)

  const status = document.body.querySelector('[role="status"]')
  expect(status?.querySelector('strong')?.textContent).toBe(label)
  expect(status?.querySelector(`.${icon}`)).not.toBeNull()
  expect(status?.closest(`.bg-${background}`)).not.toBeNull()
  expect(Boolean(status?.closest('.app-notification--error'))).toBe(kind === 'error')
})

test('閉じるボタンを押すと、通知を出していないことを知らせる', async () => {
  const wrapper = await _mountNotification()

  // 閉じるボタンは、読み上げ用の名前「通知を閉じる」で探す
  const close = document.body.querySelector<HTMLButtonElement>('button[aria-label="通知を閉じる"]')
  expect(close).not.toBeNull()
  close!.click()

  await vi.waitFor(() => expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false]))
})

test.each(['success', 'error', 'info', 'warning'] as const)('%s は8秒で自動的に閉じる', async (kind) => {
  vi.useFakeTimers()
  const wrapper = await _mountNotification('処理結果の通知です。', kind)

  // 8秒より前は表示を保つ。
  await vi.advanceTimersByTimeAsync(7900)
  expect(wrapper.emitted('update:visible')).toBeUndefined()

  // 8秒を過ぎると通知を閉じる。
  await vi.advanceTimersByTimeAsync(200)
  expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false])
})
