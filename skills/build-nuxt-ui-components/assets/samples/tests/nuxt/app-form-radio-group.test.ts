import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormRadioGroup from '~/components/app/form/AppFormRadioGroup.vue'

// 選択肢。「保留」は選べない
const OPTIONS = [
  { value: 'yes', label: 'はい' },
  { value: 'no', label: 'いいえ' },
  { value: 'hold', label: '保留', disabled: true },
]

/**
 * ラジオグループを描く。
 *
 * @param props 既定の値に足す、または上書きする props
 * @returns 描いた部品
 */
async function _mount(props: Record<string, unknown> = {}) {
  return mountSuspended(AppFormRadioGroup, {
    props: { label: '回答', options: OPTIONS, modelValue: 'yes', ...props },
  })
}

test('選択肢を表示し、選んだ選択肢の値を通知する。選べない選択肢は操作できない', async () => {
  const wrapper = await _mount()

  // 選択肢ごとにラジオボタンを出す
  const radios = wrapper.findAll('input[type="radio"]')
  expect(radios.map((radio) => radio.attributes('value'))).toEqual(['yes', 'no', 'hold'])
  expect(wrapper.text()).toContain('いいえ')

  // 「いいえ」を選ぶ
  await radios[1]!.setValue(true)
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual(['no'])

  // 「保留」は選べない
  expect(radios[2]!.attributes('disabled')).toBeDefined()
})

test('必須のとき、グループ名に「※必須」を付ける', async () => {
  const wrapper = await _mount({ required: true })

  expect(wrapper.find('.app-text-label').text()).toBe('回答 ※必須')
  expect(wrapper.find('[aria-required="true"]').exists()).toBe(true)
})

test('指定したエラーメッセージを表示する', async () => {
  const wrapper = await _mount({ errorMessages: '回答を選んでください。' })

  expect(wrapper.find('.v-messages').text()).toBe('回答を選んでください。')
})
