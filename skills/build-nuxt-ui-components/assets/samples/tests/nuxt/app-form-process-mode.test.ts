import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFormProcessMode from '~/components/app/form/AppFormProcessMode.vue'

// 区分。「削除」は選べない
const OPTIONS = [
  { value: 'view', label: '照会' },
  { value: 'edit', label: '更新' },
  { value: 'delete', label: '削除', disabled: true },
]

/**
 * 処理区分を描く。
 *
 * @returns 描いた部品
 */
async function _mount() {
  return mountSuspended(AppFormProcessMode, {
    props: { id: 'process-mode', name: 'processMode', options: OPTIONS, modelValue: 'view' },
  })
}

test('区分を表示し、選んだ区分の値を通知する', async () => {
  const wrapper = await _mount()

  // 区分ごとに、id が「<id>-<区分の値>」のラジオボタンを出す
  const radios = wrapper.findAll('input[type="radio"]')
  expect(radios.map((radio) => radio.attributes('id'))).toEqual([
    'process-mode-view',
    'process-mode-edit',
    'process-mode-delete',
  ])
  expect(radios.every((radio) => radio.attributes('name') === 'processMode')).toBe(true)
  expect(wrapper.find('[aria-label="処理区分"]').exists()).toBe(true)

  // 「更新」を選ぶ
  await radios[1]!.setValue(true)
  expect(wrapper.emitted('update:modelValue')!.at(-1)).toEqual(['edit'])
})

test('無効を指定した区分は、選べない', async () => {
  const wrapper = await _mount()

  expect(wrapper.find('#process-mode-delete').attributes('disabled')).toBeDefined()
  expect(wrapper.find('#process-mode-edit').attributes('disabled')).toBeUndefined()
})
