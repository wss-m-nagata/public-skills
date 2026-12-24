import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import App from '~/app.vue'

test('メイン領域にページを表示する', async () => {
  const wrapper = await mountSuspended(App, {
    global: { stubs: { NuxtPage: { template: '<p>ページ本文</p>' } } },
  })
  expect(wrapper.get('main').text()).toContain('ページ本文')
  wrapper.unmount()
})
