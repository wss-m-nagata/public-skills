import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import { defineComponent, h } from 'vue'
import { VLayout } from 'vuetify/components'
import AppScreenHeader from '~/components/app/screen/AppScreenHeader.vue'

/**
 * ヘッダーを、Vuetify のレイアウトの中に描く（v-app-bar はレイアウトの中でしか描けないため）。
 *
 * @param props ヘッダーに渡す値
 * @param onLogout logout イベントを受けたときの処理
 * @returns 描いた部品
 */
async function _mountHeader(props: Record<string, unknown>, onLogout: () => void = () => {}) {
  const wrapper = await mountSuspended(
    defineComponent({
      setup() {
        return () => h(VLayout, null, () => h(AppScreenHeader, { ...props, onLogout } as never))
      },
    }),
  )
  return wrapper
}

// すべての表示を出すときの値
const FULL_PROPS = {
  appTitle: '商品管理',
  screenTitle: '商品一覧',
  screenHelpUrl: '/help/products',
  email: 'user@example.com',
}

test('システム名を表示する', async () => {
  const wrapper = await _mountHeader(FULL_PROPS)
  expect(wrapper.find('.app-title').text()).toBe('商品管理')
})

test('グループ名がないときは、画面名だけを見出しに表示する', async () => {
  const wrapper = await _mountHeader(FULL_PROPS)
  const title = wrapper.find('h1[data-testid="screen-title"]')
  expect(title.text()).toBe('商品一覧')
  expect(wrapper.find('[data-testid="screen-group"]').exists()).toBe(false)
})

test('グループ名があるときは、グループ名[画面名]の形で見出しに表示する', async () => {
  const wrapper = await _mountHeader({ ...FULL_PROPS, screenGroup: 'マスタ管理' })
  expect(wrapper.find('h1[data-testid="screen-title"]').text()).toBe('マスタ管理[商品一覧]')
  expect(wrapper.find('[data-testid="screen-name"]').text()).toBe('商品一覧')
})

test('画面説明の開き先を渡すと、画面説明を開くリンクを表示する', async () => {
  const wrapper = await _mountHeader(FULL_PROPS)
  expect(wrapper.find('a[href="/help/products"]').exists()).toBe(true)

  // 開き先が空の文字列のときは、リンクを出さない
  const withoutHelp = await _mountHeader({ ...FULL_PROPS, screenHelpUrl: '' })
  expect(withoutHelp.find('a[href="/help/products"]').exists()).toBe(false)
})

test('メールアドレスとログアウトのボタンを表示し、ボタンを押すと logout を知らせる', async () => {
  let logoutCount = 0
  const wrapper = await _mountHeader(FULL_PROPS, () => logoutCount++)
  expect(wrapper.find('[data-testid="login-user"]').text()).toBe('user@example.com')

  // ログアウトのボタンを押す
  await wrapper.find('[data-testid="logout-button"]').trigger('click')
  expect(logoutCount).toBe(1)
})

test('メールアドレスが空のときは、メールアドレスとログアウトのボタンを表示しない', async () => {
  const wrapper = await _mountHeader({ ...FULL_PROPS, email: null })
  expect(wrapper.find('[data-testid="login-user"]').exists()).toBe(false)
  expect(wrapper.find('[data-testid="logout-button"]').exists()).toBe(false)
})
