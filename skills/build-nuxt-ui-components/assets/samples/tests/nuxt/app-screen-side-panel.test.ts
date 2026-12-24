import { mountSuspended } from '@nuxt/test-utils/runtime'
import { h } from 'vue'
import { expect, test } from 'vitest'
import AppScreenSidePanel from '~/components/app/screen/AppScreenSidePanel.vue'

/**
 * 右側パネルを描く。本文（既定のスロット）に文、操作（actions スロット）に「保存」のボタンを置く。
 *
 * @returns 描いた部品
 */
async function _mountSidePanel() {
  return mountSuspended(AppScreenSidePanel, {
    props: { title: '商品の詳細' },
    slots: {
      default: () => h('p', { 'data-testid': 'panel-body' }, '本文'),
      actions: () => h('button', { 'data-testid': 'panel-action' }, '保存'),
    },
  })
}

test('パネルの上に、タイトルを節の見出しの大きさで表示する', async () => {
  const wrapper = await _mountSidePanel()
  const title = wrapper.find('.app-side-panel__title h2')
  expect(title.text()).toBe('商品の詳細')
  expect(title.classes()).toContain('app-text-section-title')
})

test('本文の領域に、画面が渡した内容を表示する', async () => {
  const wrapper = await _mountSidePanel()
  expect(wrapper.find('.app-side-panel__content [data-testid="panel-body"]').text()).toBe('本文')
})

test('パネルの下の操作の領域に、画面が渡したボタンを表示する', async () => {
  const wrapper = await _mountSidePanel()

  // 操作の領域は、本文の後ろに置く
  const actions = wrapper.find('.app-side-panel__actions')
  const content = wrapper.find('.app-side-panel__content')
  expect(actions.find('[data-testid="panel-action"]').text()).toBe('保存')
  expect(
    content.element.compareDocumentPosition(actions.element) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy()
})
