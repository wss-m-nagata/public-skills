import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import { defineComponent, h } from 'vue'
import { VLayout } from 'vuetify/components'
import AppScreenBusinessLinks from '~/components/app/screen/AppScreenBusinessLinks.vue'
import type { BusinessLink } from '~/types/app/pageMeta'

// 関連画面のリンク。1番目は今の画面、2番目は同じタブで開く画面、3番目は別のタブで開く画面
const LINKS: (BusinessLink & { href: string })[] = [
  { label: '確認', to: '/approval', href: '/approval' },
  { label: '価格', to: '/expense', href: '/expense' },
  { label: '商品一覧', to: '/master', href: '/master', newTab: true },
]

/**
 * 業務リンクエリアを、Vuetify のレイアウトの中に描く（v-app-bar はレイアウトの中でしか描けないため）。
 * 部品は、ページ（document.body）に置き、ページの中の要素を探すキーの操作も確かめられるようにする。
 *
 * @param props 業務リンクエリアに渡す値（指定しないものは、メニューのボタンあり・今の画面は /approval・アクセスキーを受け付ける）
 * @param onToggleMenu toggleMenu イベントを受けたときの処理
 * @returns 描いた部品
 */
async function _mountLinks(
  props: Record<string, unknown> = {},
  onToggleMenu: () => void = () => {},
) {
  const wrapper = await mountSuspended(
    defineComponent({
      setup() {
        return () =>
          h(VLayout, null, () =>
            h(AppScreenBusinessLinks, {
              showMenuButton: true,
              links: LINKS,
              currentPath: '/approval',
              disabled: false,
              ...props,
              onToggleMenu,
            } as never),
          )
      },
    }),
    { attachTo: document.body },
  )
  return wrapper
}

/**
 * Alt と数字のキーを押す。
 *
 * @param key 押す数字
 */
function _pressAlt(key: string) {
  window.dispatchEvent(new KeyboardEvent('keydown', { key, altKey: true, cancelable: true }))
}

/**
 * リンクのクリックを数える。ページの移動は止める。
 *
 * @param wrapper 描いた部品
 * @param selector 数えるリンクを探す条件
 * @returns クリックの回数を持つもの
 */
function _countClicks(wrapper: Awaited<ReturnType<typeof _mountLinks>>, selector: string) {
  const clicks = { count: 0 }
  wrapper.find(selector).element.addEventListener('click', (event) => {
    event.preventDefault()
    clicks.count++
  })
  return clicks
}

test('メニューのボタンを表示し、押すと toggleMenu を知らせる', async () => {
  let toggleCount = 0
  const wrapper = await _mountLinks({}, () => toggleCount++)

  // メニューのボタンを押す
  await wrapper.find('#business-links-menu').trigger('click')
  expect(toggleCount).toBe(1)
})

test('メニューのボタンを出さない指定のときは、メニューのボタンを表示しない', async () => {
  const wrapper = await _mountLinks({ showMenuButton: false })
  expect(wrapper.find('#business-links-menu').exists()).toBe(false)
})

test('今の画面はリンクにせず太字で示し、ほかの画面はリンクで表示する', async () => {
  const wrapper = await _mountLinks()

  // 今の画面（1番目）は、リンクではなく、太字の文字
  const current = wrapper.find('#business-links-1')
  expect(current.element.tagName).toBe('SPAN')
  expect(current.classes()).toContain('font-weight-bold')
  expect(current.attributes('aria-current')).toBe('page')
  expect(current.text()).toBe('確認（1）')

  // 同じタブで開く画面（2番目）は、移動先へのリンク
  const sameTab = wrapper.find('#business-links-2')
  expect(sameTab.element.tagName).toBe('A')
  expect(sameTab.attributes('href')).toBe('/expense')
  expect(sameTab.text()).toBe('価格（2）')

  // 別のタブで開く画面（3番目）は、別のタブで開くリンク
  const newTab = wrapper.find('#business-links-3')
  expect(newTab.attributes('href')).toBe('/master')
  expect(newTab.attributes('target')).toBe('_blank')
})

test('関連画面のリンクがないときは、見出しとリンクを表示しない', async () => {
  const wrapper = await _mountLinks({ links: [] })
  expect(wrapper.find('nav').exists()).toBe(false)
})

test('Alt＋数字を押すと、その位置のリンクを開く', async () => {
  const wrapper = await _mountLinks()
  const clicks = _countClicks(wrapper, '#business-links-3')
  _pressAlt('3')
  expect(clicks.count).toBe(1)
})

test('アクセスキーを受け付けない指定のときは、Alt＋数字を押してもリンクを開かない', async () => {
  const wrapper = await _mountLinks({ disabled: true })
  const clicks = _countClicks(wrapper, '#business-links-3')
  _pressAlt('3')
  expect(clicks.count).toBe(0)
})
