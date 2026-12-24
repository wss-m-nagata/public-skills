import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import { defineComponent, h, nextTick, ref } from 'vue'
import { VLayout } from 'vuetify/components'
import AppScreenSideNav from '~/components/app/screen/AppScreenSideNav.vue'

// メニューの構成。見出しのあるセクションに2つのグループ、見出しのないセクションに1つのグループを置く。
// 「今の画面」はテストの環境で開いている画面と同じ移動先、「準備中」は移動先のないリンク。
// 作るときに、開いている画面のパスを渡す
/**
 * メニューの構成を作る。
 *
 * @param currentPath テストの環境で開いている画面のパス
 * @returns メニューの構成
 */
const _items = (currentPath: string) => [
  {
    title: 'マスタ管理',
    groups: [
      {
        title: '分類',
        icon: 'mdi-sitemap',
        links: [
          { id: 'current', title: '今の画面', to: currentPath },
          { id: 'other', title: '別の画面', to: '/other' },
        ],
      },
      {
        title: '価格',
        icon: 'mdi-cash',
        links: [{ id: 'expense', title: '価格', to: '/expense' }],
      },
    ],
  },
  {
    groups: [
      {
        title: 'その他',
        icon: 'mdi-dots-horizontal',
        links: [{ id: 'soon', title: '準備中' }],
      },
    ],
  },
]

/**
 * サイドメニューを、開いた状態で、Vuetify のレイアウトの中に描く（v-navigation-drawer はレイアウトの中でしか描けないため）。
 * 部品は、ページ（document.body）に置き、フォーカスも確かめられるようにする。
 *
 * @param props サイドメニューに渡す値（items と modelValue は、この関数が渡す）
 * @returns 描いた部品と、サイドメニューの部品への参照
 */
async function _mountSideNav(props: Record<string, unknown> = {}) {
  const sideNav = ref<InstanceType<typeof AppScreenSideNav> | null>(null)
  const wrapper = await mountSuspended(
    defineComponent({
      setup() {
        return () =>
          h(VLayout, null, () =>
            h(AppScreenSideNav, {
              ref: sideNav,
              items: _items(useRouter().currentRoute.value.path),
              modelValue: true,
              ...props,
            } as never),
          )
      },
    }),
    { attachTo: document.body },
  )
  // グループの初期状態は、描いたあとに当てるため、1回待つ
  await nextTick()
  return { wrapper, sideNav }
}

/**
 * 見えているリンクの名前を返す。
 *
 * @param wrapper 描いた部品
 * @returns 見えているリンクの名前の一覧
 */
function _linkTitles(wrapper: Awaited<ReturnType<typeof _mountSideNav>>['wrapper']): string[] {
  // 閉じたグループのリンクは、隠して置かれるため、見えているものだけを返す
  return wrapper
    .findAll('.menu-link')
    .filter((link) => link.isVisible())
    .map((link) => link.text())
}

test('セクションの見出しとグループを表示し、初期状態を開く指定のときは、リンクも表示する', async () => {
  const { wrapper } = await _mountSideNav({ initiallyOpen: true })

  // セクションの見出しとグループ
  expect(wrapper.findAll('.menu-label').map((label) => label.text())).toEqual(['マスタ管理'])
  expect(wrapper.findAll('.menu-group').map((group) => group.text())).toEqual([
    '分類',
    '価格',
    'その他',
  ])
  // すべてのグループが開き、リンクを表示する
  expect(_linkTitles(wrapper)).toEqual(['今の画面', '別の画面', '価格', '準備中'])
})

test('初期状態ではグループを閉じ、グループを押すと、そのグループだけを開く', async () => {
  const { wrapper } = await _mountSideNav()
  expect(_linkTitles(wrapper)).toEqual([])

  // 「分類」のグループを押す
  await wrapper.findAll('.menu-group')[0]!.trigger('click')
  expect(_linkTitles(wrapper)).toEqual(['今の画面', '別の画面'])
})

test('所属するリンクを強調し、読み上げには、今の画面と同じ移動先なら page、違えば location を伝える', async () => {
  // 今の画面と同じ移動先のリンクを、所属するリンクにする
  const samePage = await _mountSideNav({ initiallyOpen: true, activeItem: 'current' })
  const current = samePage.wrapper.findAll('.menu-link')[0]!
  expect(current.classes()).toContain('v-list-item--active')
  expect(current.attributes('aria-current')).toBe('page')

  // 今の画面と違う移動先のリンクを、所属するリンクにする
  const otherState = await _mountSideNav({ initiallyOpen: true, activeItem: 'other' })
  const other = otherState.wrapper.findAll('.menu-link')[1]!
  expect(other.classes()).toContain('v-list-item--active')
  expect(other.attributes('aria-current')).toBe('location')
})

test('移動先のないリンクは、押せない状態で表示する', async () => {
  const { wrapper } = await _mountSideNav({ initiallyOpen: true })
  const soon = wrapper.findAll('.menu-link')[3]!
  expect(soon.classes()).toContain('v-list-item--disabled')
})

test('focusFirstGroup を呼ぶと、先頭のグループにフォーカスを移す', async () => {
  const { wrapper, sideNav } = await _mountSideNav()
  sideNav.value!.focusFirstGroup()
  expect(document.activeElement).toBe(wrapper.findAll('.menu-group')[0]!.element)
})
