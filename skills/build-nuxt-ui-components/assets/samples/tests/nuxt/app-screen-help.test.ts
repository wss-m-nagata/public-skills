import { mountSuspended } from '@nuxt/test-utils/runtime'
import { afterEach, expect, test, vi } from 'vitest'
import AppScreenHelp from '~/components/app/screen/AppScreenHelp.vue'

afterEach(() => {
  vi.restoreAllMocks()
})

/**
 * 画面説明のリンクを描く。
 *
 * @returns 描いた部品
 */
async function _mountHelp() {
  return mountSuspended(AppScreenHelp, {
    props: { href: '/screen-help/products', screenName: '商品管理' },
  })
}

/**
 * リンクを押したときの click のイベントを送り、送ったイベントを返す。
 *
 * @param element 押す要素
 * @returns 送ったイベント（標準の動作が止められたかを確かめる）
 */
function _click(element: Element): MouseEvent {
  const event = new MouseEvent('click', { bubbles: true, cancelable: true })
  element.dispatchEvent(event)
  return event
}

test('画面説明のリンクを、指定した開き先と、全画面で共通のウィンドウ名で表示する', async () => {
  const wrapper = await _mountHelp()
  const link = wrapper.find('[data-testid="screen-help"]')
  expect(link.text()).toBe('画面説明')
  expect(link.attributes('href')).toBe('/screen-help/products')
  expect(link.attributes('target')).toBe('sample_screen_help')
})

test('押すと、画面説明を別ウィンドウで開き、そのウィンドウにフォーカスする', async () => {
  const focus = vi.fn()
  const open = vi.spyOn(window, 'open').mockReturnValue({ focus } as unknown as Window)
  const wrapper = await _mountHelp()

  const event = _click(wrapper.find('[data-testid="screen-help"]').element)

  // 開いたときは、リンクの標準の動作（同じ画面での移動）を止める
  expect(open).toHaveBeenCalledWith('/screen-help/products', 'sample_screen_help', expect.any(String))
  expect(focus).toHaveBeenCalled()
  expect(event.defaultPrevented).toBe(true)
})

test('別ウィンドウを開けないときは、リンクの標準の動作に任せる', async () => {
  vi.spyOn(window, 'open').mockReturnValue(null)
  const wrapper = await _mountHelp()
  const link = wrapper.find('[data-testid="screen-help"]').element

  // リンクの標準の動作で、テストの環境が移動しないよう、部品の処理の後で、確かめてから止める
  let prevented: boolean | undefined
  link.addEventListener(
    'click',
    (event) => {
      prevented = event.defaultPrevented
      event.preventDefault()
    },
    { once: true },
  )
  _click(link)

  expect(prevented).toBe(false)
})

test('読み上げの名前は、画面名と、別ウィンドウで開くことを示す', async () => {
  const wrapper = await _mountHelp()
  expect(wrapper.find('[data-testid="screen-help"]').attributes('aria-label')).toBe(
    '商品管理の画面説明（別ウィンドウ）',
  )
})
