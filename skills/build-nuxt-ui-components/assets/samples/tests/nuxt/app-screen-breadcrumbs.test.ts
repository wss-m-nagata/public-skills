import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppScreenBreadcrumbs from '~/components/app/screen/AppScreenBreadcrumbs.vue'

// 上位画面から今の画面までの項目。最上位の画面にだけ、アクセスキー h を指定する
const ITEMS = [
  { title: 'ホーム', to: '/home', accessKey: 'h' },
  { title: '商品一覧', to: '/org' },
  { title: '階層管理' },
]

/**
 * パンくずを描く。
 *
 * @param disabled アクセスキーを受け付けないか
 * @returns 描いた部品
 */
async function _mountBreadcrumbs(disabled = false) {
  const wrapper = await mountSuspended(AppScreenBreadcrumbs, { props: { items: ITEMS, disabled } })
  return wrapper
}

/**
 * リンクのクリックを数える。ページの移動は止める。
 *
 * @param wrapper 描いた部品
 * @param href 数えるリンクの移動先
 * @returns クリックの回数を持つもの
 */
function _countClicks(wrapper: Awaited<ReturnType<typeof _mountBreadcrumbs>>, href: string) {
  const clicks = { count: 0 }
  wrapper.find(`a[href="${href}"]`).element.addEventListener('click', (event) => {
    event.preventDefault()
    clicks.count++
  })
  return clicks
}

/**
 * Alt と文字のキーを押す。
 *
 * @param key 押す文字
 */
function _pressAlt(key: string) {
  window.dispatchEvent(new KeyboardEvent('keydown', { key, altKey: true, cancelable: true }))
}

test('項目を順に、区切り記号をはさんで表示し、最後の項目は今の画面として、リンクにしない', async () => {
  const wrapper = await _mountBreadcrumbs()
  const items = wrapper.findAll('li')
  expect(items.map((item) => item.text())).toEqual(['ホーム（H）', '›商品一覧', '›階層管理'])

  // 最後の項目は、リンクではなく、今の画面として示す
  expect(items[2]!.find('a').exists()).toBe(false)
  expect(items[2]!.find('[aria-current="page"]').text()).toBe('階層管理')
})

test('上位画面の項目は、その画面へのリンクで表示する', async () => {
  const wrapper = await _mountBreadcrumbs()
  expect(wrapper.findAll('a').map((link) => link.attributes('href'))).toEqual(['/home', '/org'])
})

test('Alt と指定した文字を押すと、そのリンクを開く', async () => {
  const wrapper = await _mountBreadcrumbs()
  const clicks = _countClicks(wrapper, '/home')
  _pressAlt('h')
  expect(clicks.count).toBe(1)
})

test('アクセスキーを受け付けない指定のときは、Alt と文字を押してもリンクを開かない', async () => {
  const wrapper = await _mountBreadcrumbs(true)
  const clicks = _countClicks(wrapper, '/home')
  _pressAlt('h')
  expect(clicks.count).toBe(0)
})
