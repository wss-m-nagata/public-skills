import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import { h, nextTick } from 'vue'
import AppFormButton from '~/components/app/form/AppFormButton.vue'
import AppFormMenu from '~/components/app/form/AppFormMenu.vue'
import AppFormHelp from '~/components/app/form/AppFormHelp.vue'
import AppFeedbackLoading from '~/components/app/feedback/AppFeedbackLoading.vue'
import AppScreenPanelLayout from '~/components/app/screen/AppScreenPanelLayout.vue'

/**
 * 本体にボタン、パネルに入力欄を置いて、配置の部品を描く。
 * 部品は、ページ（document.body）に置き、キーとフォーカスも確かめられるようにする。
 *
 * @param props 配置の部品に渡す値
 * @returns 描いた部品
 */
async function _mountLayout(props: Record<string, unknown>) {
  const wrapper = await mountSuspended(AppScreenPanelLayout, {
    props: props as never,
    slots: {
      default: '<button id="opener">開く</button>',
      panel: '<input id="panel-input" />',
    },
    attachTo: document.body,
  })
  return wrapper
}

/**
 * Escape キーを押す。
 */
function _pressEscape() {
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', cancelable: true }))
}

test('パネルを閉じているときは、本体を全幅で表示し、パネルを表示しない', async () => {
  const wrapper = await _mountLayout({ open: false })
  expect(wrapper.find('.panel-layout__body').classes()).toContain('v-col--cols-12')
  expect(wrapper.find('.side-panel').exists()).toBe(false)
})

test('パネルを開いているときは、本体とパネルを、指定したパネルの幅との12カラムの比で並べる', async () => {
  const wrapper = await _mountLayout({ open: true, panelCols: 3 })
  expect(wrapper.find('.panel-layout__body').classes()).toContain('v-col--cols-9')
  const panel = wrapper.find('.side-panel')
  expect(panel.classes()).toContain('v-col--cols-3')
  expect(panel.find('#panel-input').exists()).toBe(true)
})

test('個別にスクロールする指定のときは、スクロールする配置にする', async () => {
  const wrapper = await _mountLayout({ open: true, scrollable: true })
  expect(wrapper.find('.panel-layout').classes()).toContain('panel-layout--scrollable')
})

test('パネルを開いているときに Escape キーを押すと、close を知らせる。閉じているときは知らせない', async () => {
  // 閉じているときに押す
  const closed = await _mountLayout({ open: false })
  _pressEscape()
  expect(closed.emitted('close')).toBeUndefined()
  closed.unmount()

  // 開いているときに押す
  const opened = await _mountLayout({ open: true })
  _pressEscape()
  expect(opened.emitted('close')).toHaveLength(1)
})

test('フォーカスを移す先を指定すると、開いたときにその要素へ移し、閉じたときに開く前の要素へ戻す', async () => {
  const wrapper = await _mountLayout({ open: false, initialFocus: 'panel-input' })

  // 本体のボタンにフォーカスを置いてから、パネルを開く
  const opener = wrapper.find<HTMLButtonElement>('#opener').element
  opener.focus()
  await wrapper.setProps({ open: true })
  await nextTick()
  expect(document.activeElement).toBe(wrapper.find('#panel-input').element)

  // パネルを閉じる
  await wrapper.setProps({ open: false })
  await nextTick()
  expect(document.activeElement).toBe(opener)
})

test('メニューが開いているときはパネルを閉じず、メニューを閉じた後のEscapeで通知する', async () => {
  const wrapper = await _mountLayout({ open: true })
  const menu = await mountSuspended(AppFormMenu, {
    slots: {
      activator: ({ props }: { props: Record<string, unknown> }) =>
        h(AppFormButton, { ...props, id: 'menu-opener' }, { default: () => '開く' }),
      default: () => h('div', 'メニュー'),
    },
    attachTo: document.body,
  })
  await menu.find('#menu-opener').trigger('click')
  await vi.waitFor(() => expect(menu.emitted('update:modelValue')?.at(-1)).toEqual([true]))
  _pressEscape()
  expect(wrapper.emitted('close')).toBeUndefined()
  menu.unmount()
  _pressEscape()
  expect(wrapper.emitted('close')).toHaveLength(1)
})

test('読み込み中はEscapeでパネルを閉じず、読み込みが終わると通知する', async () => {
  const wrapper = await _mountLayout({ open: true })
  const loading = await mountSuspended(AppFeedbackLoading, {
    props: { loading: true },
    attachTo: document.body,
  })
  _pressEscape()
  expect(wrapper.emitted('close')).toBeUndefined()
  await loading.setProps({ loading: false })
  _pressEscape()
  expect(wrapper.emitted('close')).toHaveLength(1)
})

test('補足表示が開いていてもEscapeでパネルを閉じる', async () => {
  const wrapper = await _mountLayout({ open: true })
  const help = await mountSuspended(AppFormHelp, {
    props: { label: '説明', text: '補足' },
    attachTo: document.body,
  })
  await help.find('button').trigger('click')
  await vi.waitFor(() => expect(help.find('button').attributes('aria-pressed')).toBe('true'))
  _pressEscape()
  expect(wrapper.emitted('close')).toHaveLength(1)
})
