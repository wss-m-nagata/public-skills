import { enableAutoUnmount } from '@vue/test-utils'
import { afterEach } from 'vitest'
// テストの環境（happy-dom）には visualViewport がないため、重ねて開く部品（v-overlay、v-dialog、v-menu）が
// 位置を決めるときに使う値を、窓の大きさで補う
if (!('visualViewport' in globalThis)) {
  Object.defineProperty(globalThis, 'visualViewport', {
    configurable: true,
    value: {
      width: window.innerWidth,
      height: window.innerHeight,
      offsetLeft: 0,
      offsetTop: 0,
      pageLeft: 0,
      pageTop: 0,
      scale: 1,
      addEventListener: () => {},
      removeEventListener: () => {},
    },
  })
}

// テストで描いた部品を、各テストのあとに外す。テストが途中で落ちても外れ、次のテストに残らない
enableAutoUnmount(afterEach)
