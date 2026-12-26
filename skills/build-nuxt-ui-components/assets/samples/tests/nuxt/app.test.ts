import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import { nextTick } from 'vue'
import App from '~/app.vue'

test('メイン領域にページを表示する', async () => {
  const wrapper = await mountSuspended(App, {
    global: { stubs: { NuxtPage: { template: '<p>ページ本文</p>' } } },
  })
  expect(wrapper.get('main').text()).toContain('ページ本文')
  wrapper.unmount()
})

test('表示中に同じ通知が届いても、新しい通知から8秒で閉じる', async () => {
  const wrapper = await mountSuspended(App, {
    global: { stubs: { NuxtPage: true } },
  })
  vi.useFakeTimers()
  try {
    const { notify, visible } = useNotify()
    notify('保存しました。', 'success')
    await nextTick()
    await vi.advanceTimersByTimeAsync(5000)
    expect(visible.value).toBe(true)

    // 同じ文言と種別でも、新しい通知を起点に計り直す。
    notify('保存しました。', 'success')
    await nextTick()
    await vi.advanceTimersByTimeAsync(7900)
    expect(visible.value).toBe(true)
    await vi.advanceTimersByTimeAsync(200)
    expect(visible.value).toBe(false)
  } finally {
    vi.useRealTimers()
    wrapper.unmount()
  }
})
