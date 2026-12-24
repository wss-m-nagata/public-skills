import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import { h } from 'vue'
import AppFormMenu from '~/components/app/form/AppFormMenu.vue'

/**
 * 開くボタンと、入力欄とボタンを置いた中身を持つメニューを、body に付けて描く。
 *
 * @param props 既定の値に足す、または上書きする props
 * @returns 描いた部品
 */
async function _mount(props: Record<string, unknown> = {}) {
  const wrapper = await mountSuspended(AppFormMenu, {
    props,
    slots: {
      activator: ({ props: activatorProps }: { props: Record<string, unknown> }) =>
        h('button', { ...activatorProps, id: 'open' }, '開く'),
      default: () =>
        h('div', { id: 'menu-body' }, [
          h('input', { id: 'menu-input' }),
          h('button', { id: 'menu-ok' }, 'OK'),
        ]),
    },
    attachTo: document.body,
    // 開き終わり（after-enter）でフォーカスを移すため、アニメーションを置き換えずに動かす
    global: { stubs: { transition: false } },
  })
  return wrapper
}

/**
 * メニューの中身が表示されているかを返す。
 *
 * @returns 表示されていれば true
 */
function _isShown() {
  // 開いているメニューには、Vuetify が v-overlay--active を付ける
  const body = document.getElementById('menu-body')
  return !!body?.closest('.v-overlay')?.classList.contains('v-overlay--active')
}

test('開くものを押すと、中身を重ねて表示し、開いたことを通知する', async () => {
  const wrapper = await _mount()

  await wrapper.find('#open').trigger('click')

  await vi.waitFor(() => expect(_isShown()).toBe(true))
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([true])
})

test('既定では、中身を押しても閉じない', async () => {
  const wrapper = await _mount({ modelValue: true })
  await vi.waitFor(() => expect(_isShown()).toBe(true))

  document.getElementById('menu-ok')!.click()

  expect(wrapper.emitted('update:modelValue')).toBeUndefined()
})

test('中身を押したら閉じる指定のとき、中身を押すと閉じる', async () => {
  const wrapper = await _mount({ modelValue: true, closeOnContentClick: true })
  await vi.waitFor(() => expect(_isShown()).toBe(true))

  document.getElementById('menu-ok')!.click()

  await vi.waitFor(() => expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([false]))
})

test('フォーカスを移す先を指定すると、開いたときに、中身のその要素へフォーカスを移す', async () => {
  const wrapper = await _mount({ initialFocus: 'menu-input' })

  await wrapper.find('#open').trigger('click')

  await vi.waitFor(() => expect(document.activeElement?.id).toBe('menu-input'))
})
