import { mountSuspended } from '@nuxt/test-utils/runtime'
import { defineComponent, h, nextTick, ref } from 'vue'
import { expect, test, vi } from 'vitest'

// 層を登録するだけの部品。open の値で、層が開く・閉じる
function _layerComponent(open: ReturnType<typeof ref<boolean>>) {
  return defineComponent({
    setup() {
      registerLayer(open as never)
      return () => h('div')
    },
  })
}

test('開いている間だけ、層が積み重ねに入る', async () => {
  const open = ref(false)
  const wrapper = await mountSuspended(_layerComponent(open))
  expect(hasOpenLayer()).toBe(false)

  open.value = true
  expect(hasOpenLayer()).toBe(true)

  open.value = false
  expect(hasOpenLayer()).toBe(false)
  wrapper.unmount()
})

test('開いたまま部品が消えても、積み重ねから外れる', async () => {
  const open = ref(true)
  const wrapper = await mountSuspended(_layerComponent(open))
  expect(hasOpenLayer()).toBe(true)

  wrapper.unmount()
  expect(hasOpenLayer()).toBe(false)
})

test('複数の層は、すべて閉じるまで、積み重ねに残る', async () => {
  const first = ref(true)
  const second = ref(true)
  const a = await mountSuspended(_layerComponent(first))
  const b = await mountSuspended(_layerComponent(second))

  second.value = false
  expect(hasOpenLayer()).toBe(true)
  first.value = false
  expect(hasOpenLayer()).toBe(false)
  a.unmount()
  b.unmount()
})

test('層の外の部品は、window でキーを受け、層が開いている間は、止めると伝える', async () => {
  const open = ref(false)
  const layer = await mountSuspended(_layerComponent(open))
  const received = vi.fn()
  const part = await mountSuspended(
    defineComponent({
      setup() {
        useLayerKeydown((event, blocked) => received(event.key, blocked))
        return () => h('div')
      },
    }),
  )

  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'F2' }))
  open.value = true
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'F2' }))

  expect(received.mock.calls).toEqual([
    ['F2', false],
    ['F2', true],
  ])
  part.unmount()
  layer.unmount()
  await nextTick()
})

test('層の中の部品は、層の根の要素でキーを受け、window へ流さない', async () => {
  const open = ref(true)
  const received = vi.fn()
  const windowReceived = vi.fn()
  window.addEventListener('keydown', windowReceived)

  const Part = defineComponent({
    setup() {
      useLayerKeydown((event) => {
        received(event.key)
        event.preventDefault()
      })
      return () => h('button', { id: 'layer-part' }, 'part')
    },
  })
  const Layer = defineComponent({
    setup() {
      const layer = useLayer(open as never, {
        initialFocus: () => undefined,
        defaultFocus: (root) => root.querySelector('button'),
      })
      return () => h('div', { ref: layer.root }, [h(Part)])
    },
  })
  const wrapper = await mountSuspended(Layer, { attachTo: document.body })
  await nextTick()

  document
    .getElementById('layer-part')
    ?.dispatchEvent(new KeyboardEvent('keydown', { key: 'F12', bubbles: true, cancelable: true }))

  expect(received).toHaveBeenCalledWith('F12')
  expect(windowReceived).not.toHaveBeenCalled()
  window.removeEventListener('keydown', windowReceived)
  wrapper.unmount()
})

test('Escapeを押した時点の開閉状態を、そのイベントの伝播中は保持する', async () => {
  const open = ref(true)
  const wrapper = await mountSuspended(
    defineComponent({
      setup() {
        registerEscapeBlocker(open)
        return () =>
          h(
            'button',
            {
              onKeydown: () => {
                open.value = false
              },
            },
            '閉じる',
          )
      },
    }),
    { attachTo: document.body },
  )
  const first = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })
  wrapper.find('button').element.dispatchEvent(first)
  expect(open.value).toBe(false)
  expect(isEscapeBlocked(first)).toBe(true)
  const next = new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })
  wrapper.find('button').element.dispatchEvent(next)
  expect(isEscapeBlocked(next)).toBe(false)

  open.value = true
  wrapper.unmount()
  const afterUnmount = new KeyboardEvent('keydown', { key: 'Escape' })
  window.dispatchEvent(afterUnmount)
  expect(isEscapeBlocked(afterUnmount)).toBe(false)
})
