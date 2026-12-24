import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppFeedbackProgressBar from '~/components/app/feedback/AppFeedbackProgressBar.vue'

test('処理中（active が true）のときは、帯を表示する', async () => {
  const wrapper = await mountSuspended(AppFeedbackProgressBar, { props: { active: true } })

  // 終わるまでの割合を示さない、流れる帯を出す
  const bar = wrapper.find('.v-progress-linear')
  expect(bar.exists()).toBe(true)
  expect(bar.attributes('role')).toBe('progressbar')
  expect(bar.find('.v-progress-linear__indeterminate').exists()).toBe(true)
})

test('処理していない（active が false）ときは、帯を表示しない', async () => {
  const wrapper = await mountSuspended(AppFeedbackProgressBar, { props: { active: false } })

  expect(wrapper.find('.v-progress-linear').exists()).toBe(false)
})
