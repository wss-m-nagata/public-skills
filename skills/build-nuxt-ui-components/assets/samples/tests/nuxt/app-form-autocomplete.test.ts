import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test, vi } from 'vitest'
import AppFormAutocomplete from '~/components/app/form/AppFormAutocomplete.vue'

// 候補。表示名で絞り込む
const ITEMS = [
  { title: '1：東京', value: 1 },
  { title: '2：大阪', value: 2 },
]

/**
 * 候補検索の選択欄を、body に付けて描く。
 *
 * @param props 既定の値に足す、または上書きする props
 * @returns 描いた部品
 */
async function _mount(props: Record<string, unknown> = {}) {
  const wrapper = await mountSuspended(AppFormAutocomplete, {
    props: { id: 'ac', label: '商品', items: ITEMS, modelValue: null, ...props },
    attachTo: document.body,
  })
  return wrapper
}

/**
 * 欄にフォーカスを当ててから、文字を入力する（フォーカスがないと、一覧は開かない）。
 *
 * @param wrapper 描いた部品
 * @param text 入力する文字
 */
async function _search(wrapper: Awaited<ReturnType<typeof _mount>>, text: string) {
  const input = wrapper.find('input')
  ;(input.element as HTMLInputElement).focus()
  await input.trigger('focus')
  await input.setValue(text)
}

test('入力した文字で候補を絞り込み、選んだ候補の値を通知する', async () => {
  const wrapper = await _mount()

  // 「大阪」と入力して、一覧に残った候補を押す
  await _search(wrapper, '大阪')
  await vi.waitFor(() => expect(document.body.querySelectorAll('.v-list-item').length).toBe(1))
  const item = document.body.querySelector<HTMLElement>('.v-list-item')!
  expect(item.textContent).toContain('2：大阪')
  item.click()

  await vi.waitFor(() => expect(wrapper.emitted('update:modelValue')).toBeTruthy())
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([2])
})

test('選んだ値を消去すると、null を通知する', async () => {
  const wrapper = await _mount({ modelValue: 1 })

  // 選んだ候補の表示名が出ていることを確かめてから、消去のボタンを押す
  expect(wrapper.text()).toContain('1：東京')
  await wrapper.find('.v-field__clearable .v-icon').trigger('click')

  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual([null])
})

test('ラベルを欄に関連付けて表示し、必須のときは「※必須」を付ける', async () => {
  const wrapper = await _mount({ required: true })

  const label = wrapper.find('label[for="ac"]')
  expect(label.text()).toBe('商品 ※必須')
  expect(wrapper.find('input#ac').attributes('required')).toBeDefined()
})

test('絞り込んだ結果に候補がないとき、「該当する候補はありません。」を表示する', async () => {
  const wrapper = await _mount()

  await _search(wrapper, '名古屋')

  await vi.waitFor(() => expect(document.body.textContent).toContain('該当する候補はありません。'))
})

test('読み込み中のとき、欄に読み込み中の表示を出す', async () => {
  const wrapper = await _mount({ loading: true })

  expect(wrapper.find('.v-progress-linear').exists()).toBe(true)
})

test('補足を指定すると、欄の右に「？」のボタンを出す', async () => {
  const wrapper = await _mount({ help: '商品のコードか名前で絞り込む。' })

  expect(wrapper.find('button[aria-label="商品について"]').exists()).toBe(true)
})

test('指定したエラーメッセージを、欄の下に表示する', async () => {
  const wrapper = await _mount({ errorMessages: '商品を選んでください。' })

  expect(wrapper.find('.v-messages').text()).toBe('商品を選んでください。')
})

test('無効のとき、候補を選べない', async () => {
  const wrapper = await _mount({ disabled: true })

  expect(wrapper.find('input#ac').attributes('disabled')).toBeDefined()
})
