import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormLink from '~/components/app/form/AppFormLink.vue'

test('指定した移動先へのリンクを、渡した文字で表示する', async () => {
  const wrapper = await mountSuspended(AppFormLink, {
    props: { to: '/component-playground/detail' },
    slots: { default: () => '下位画面' },
  })

  const link = wrapper.find('a')
  expect(link.attributes('href')).toBe('/component-playground/detail')
  expect(link.text()).toBe('下位画面')
  // アクセスキーを指定しないときは、キーの属性も表示も付けない
  expect(link.attributes('accesskey')).toBeUndefined()
  expect(link.attributes('aria-keyshortcuts')).toBeUndefined()
})

test('アクセスキーを指定すると、リンクに設定し、文字の末尾に大文字で表示する', async () => {
  const wrapper = await mountSuspended(AppFormLink, {
    props: { to: '/component-playground/detail', accessKey: 'l' },
    slots: { default: () => '下位画面' },
  })

  const link = wrapper.find('a')
  expect(link.attributes('accesskey')).toBe('l')
  expect(link.attributes('aria-keyshortcuts')).toBe('Alt+L')
  expect(link.text()).toBe('下位画面（L）')
})
