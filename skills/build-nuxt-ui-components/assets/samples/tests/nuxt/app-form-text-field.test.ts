import { mountSuspended } from '@nuxt/test-utils/runtime'
import { nextTick } from 'vue'
import { expect, test } from 'vitest'
import AppFormTextField from '~/components/app/form/AppFormTextField.vue'

// 画面から呼ぶ、部品の公開関数
type _Exposed = {
  validate: () => boolean
  getElement: () => HTMLElement | null
  setBusy: (busy: boolean) => void
}

/**
 * テキストフィールドを描く。
 *
 * @param props 部品へ渡す props（id と label は、既定で「name」「氏名」を渡す）
 * @returns 描いた部品
 */
async function _mountField(props: Record<string, unknown>) {
  return mountSuspended(AppFormTextField, {
    props: { id: 'name', label: '氏名', ...props },
  })
}

test('ラベルと入力欄を、指定した識別子で関連付けて表示する', async () => {
  const wrapper = await _mountField({ modelValue: '山田' })

  const label = wrapper.find('label[for="name"]')
  expect(label.text()).toBe('氏名')
  expect(wrapper.find('input#name').element).toHaveProperty('value', '山田')
})

test('必須のとき、ラベルに必須を付け、空白だけの入力を検査でエラーにする', async () => {
  const wrapper = await _mountField({ modelValue: '  ', required: true })

  expect(wrapper.find('label[for="name"]').text()).toBe('氏名 ※必須')

  // 検査はエラーになり、入力欄の下にメッセージを出す。入力値は変えない
  expect((wrapper.vm as unknown as _Exposed).validate()).toBe(false)
  await nextTick()
  expect(wrapper.text()).toContain('＊氏名を入力してください。')
  expect(wrapper.find('input').element).toHaveProperty('value', '  ')
})

test('指定した文字種に合わない入力を、検査でエラーにする', async () => {
  const wrapper = await _mountField({
    label: 'コード',
    modelValue: '12a',
    characterType: 'numeric',
  })

  expect((wrapper.vm as unknown as _Exposed).validate()).toBe(false)
  await nextTick()
  expect(wrapper.text()).toContain('＊コードは半角数字で入力してください。')

  // 文字種に合う値なら、検査は通り、エラーは消える
  await wrapper.setProps({ modelValue: '123' })
  expect((wrapper.vm as unknown as _Exposed).validate()).toBe(true)
  await nextTick()
  expect(wrapper.text()).not.toContain('＊コードは半角数字で入力してください。')
})

test('画面から渡したエラーを、補足欄を隠す指定があっても、入力欄の下に表示する', async () => {
  const wrapper = await _mountField({
    modelValue: '山田',
    errorMessages: '同じ氏名が登録済みです。',
    hideDetails: true,
  })

  expect(wrapper.find('.v-messages').text()).toBe('同じ氏名が登録済みです。')
})

test('errorBelowLabel ではラベルと入力欄の下にエラーを表示し、入力欄に関連付ける', async () => {
  const message = '既存の履歴と連続していません。'
  const wrapper = await _mountField({ errorBelowLabel: true, errorMessages: message, width: '145px' })
  const field = wrapper.get('.app-form-text-field--error-below-label')
  const input = field.get('input#name')
  const details = field.get('.v-input__details')

  expect(field.find('label[for="name"]').exists()).toBe(true)
  expect(field.get('.v-field').classes()).toContain('v-field--error')
  expect(input.attributes('aria-invalid')).toBe('true')
  expect(input.attributes('aria-describedby')).toBe(details.attributes('id'))
  expect(details.text()).toBe(message)

  await wrapper.setProps({ errorMessages: '' })
  expect(input.attributes('aria-invalid')).toBe('false')
  expect(field.find('.v-input__details').exists()).toBe(false)
})

test('読み込み中は、入力欄を読み取り専用にし、TabとEnterを止める', async () => {
  const wrapper = await _mountField({ modelValue: '山田' })
  const exposed = wrapper.vm as unknown as _Exposed
  const input = wrapper.find('input')

  // 窓口から、入力欄の要素を取り出せる
  expect(exposed.getElement()).toBe(input.element)

  // 読み込み中は、読み取り専用になり、Tabは止めて、画面に知らせない
  exposed.setBusy(true)
  await nextTick()
  expect(input.attributes('readonly')).toBeDefined()
  const tab = new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true })
  input.element.dispatchEvent(tab)
  expect(tab.defaultPrevented).toBe(true)
  expect(wrapper.emitted('keydown')).toBeUndefined()

  // 読み込みが終わると、元に戻り、キーを画面に知らせる
  exposed.setBusy(false)
  await nextTick()
  expect(input.attributes('readonly')).toBeUndefined()
  await input.trigger('keydown', { key: 'Tab' })
  expect(wrapper.emitted('keydown')).toHaveLength(1)
})
