import { mountSuspended } from '@nuxt/test-utils/runtime'
import { afterEach, expect, test, vi } from 'vitest'
import AppFeedbackNotification from '~/components/app/feedback/AppFeedbackNotification.vue'

afterEach(() => {
  vi.useRealTimers()
})

/**
 * 通知を、出した状態で描く。
 *
 * @param message 表示するメッセージ
 * @returns 描いた部品
 */
async function _mountNotification(message = '更新しました。') {
  const wrapper = await mountSuspended(AppFeedbackNotification, {
    props: { message, visible: true },
  })
  // 通知の中身は body へ出るため、出るまで待つ
  await vi.waitFor(() => expect(document.body.querySelector('[role="status"]')).not.toBeNull())
  return wrapper
}

test('受け取ったメッセージを画面上部の中央に表示する', async () => {
  await _mountNotification()

  expect(document.body.querySelector('[role="status"]')?.textContent).toBe('更新しました。')
  expect(document.body.querySelector('.v-snackbar--top.v-snackbar--center [role="status"]')).not.toBeNull()
})

test('メッセージの改行と句点をそのまま表示する', async () => {
  const message = '更新できませんでした。入力内容を確認してください。\n確認後にもう一度更新してください。'
  await _mountNotification(message)

  expect(document.body.querySelector('.app-message-lines[role="status"]')?.textContent).toBe(message)
})

test('閉じるボタンを押すと、通知を出していないことを知らせる', async () => {
  const wrapper = await _mountNotification()

  // 閉じるボタンは、読み上げ用の名前「通知を閉じる」で探す
  const close = document.body.querySelector<HTMLButtonElement>('button[aria-label="通知を閉じる"]')
  expect(close).not.toBeNull()
  close!.click()

  await vi.waitFor(() => expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false]))
})

test('4000ミリ秒たつと、通知を出していないことを知らせる', async () => {
  vi.useFakeTimers()
  const wrapper = await _mountNotification()

  // 4000ミリ秒より前は、知らせない
  await vi.advanceTimersByTimeAsync(3900)
  expect(wrapper.emitted('update:visible')).toBeUndefined()

  // 4000ミリ秒を過ぎると、知らせる
  await vi.advanceTimersByTimeAsync(200)
  expect(wrapper.emitted('update:visible')?.at(-1)).toEqual([false])
})
