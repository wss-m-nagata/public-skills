import { mountSuspended } from '@nuxt/test-utils/runtime'
import { expect, test } from 'vitest'
import AppScreenSectionHeading from '~/components/app/screen/AppScreenSectionHeading.vue'

test('階層を指定しないと、title の文字を、節の見出し（h2）として表示する', async () => {
  const wrapper = await mountSuspended(AppScreenSectionHeading, {
    props: { id: 'basic', title: '基本情報' },
  })
  const heading = wrapper.find('.app-section-heading > *')
  expect(heading.element.tagName).toBe('H2')
  expect(heading.attributes('id')).toBe('basic')
  expect(heading.text()).toBe('基本情報')
  expect(heading.classes()).toContain('app-text-section-title')
})

test('階層に3を指定すると、節の中の小見出し（h3）として表示する', async () => {
  const wrapper = await mountSuspended(AppScreenSectionHeading, {
    props: { id: 'contact', title: '連絡先', level: 3 },
  })
  const heading = wrapper.find('.app-section-heading > *')
  expect(heading.element.tagName).toBe('H3')
  expect(heading.attributes('id')).toBe('contact')
  expect(heading.text()).toBe('連絡先')
  expect(heading.classes()).toContain('app-text-subsection-title')
})
