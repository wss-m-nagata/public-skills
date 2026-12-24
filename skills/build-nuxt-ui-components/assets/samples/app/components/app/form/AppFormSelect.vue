<script setup lang="ts" generic="T extends string | number">
// ラベルと選択欄を一組で扱う。
withDefaults(
  defineProps<{
    id: string
    // 入力欄の name 属性（画面機能設計書の「画面項目名（物理）」）。指定しない場合は、name を付けない
    name?: string
    label: string
    items: { title: string; value: T }[]
    labelWidth?: string
    width?: string
    showLabel?: boolean
    required?: boolean
    disabled?: boolean
    errorMessages?: string | string[]
  }>(),
  {
    name: undefined,
    labelWidth: undefined,
    width: undefined,
    showLabel: true,
    required: false,
    disabled: false,
    errorMessages: undefined,
  },
)
const model = defineModel<T | null>({ required: true })
const menuOpen = ref(false)
registerEscapeBlocker(menuOpen)
let menuEscapeEvent: KeyboardEvent | null = null

// 部品の内部処理で一覧が閉じる前に、Escapeの対象を記録する。
function onKeydownCapture(event: KeyboardEvent) {
  if (event.key === 'Escape' && menuOpen.value) menuEscapeEvent = event
}

// 一覧を閉じたEscapeは親へ伝えず、通常のEscapeは親へ伝える。
function onKeydown(event: KeyboardEvent) {
  if (event === menuEscapeEvent) {
    event.stopPropagation()
    menuEscapeEvent = null
  }
}
</script>

<template>
  <div class="app-form-select" @keydown.capture="onKeydownCapture" @keydown="onKeydown">
    <label
      :for="id"
      class="app-text-dense app-text-label"
      :class="{ 'app-form-select__label--hidden': !showLabel }"
      :style="showLabel && labelWidth ? { flex: `0 0 ${labelWidth}` } : undefined"
      >{{ label
      }}<span v-if="required" class="app-required-label">{{ $t('common.required') }}</span></label
    >
    <v-select
      :id="id"
      v-model="model"
      v-model:menu="menuOpen"
      :name="name"
      :items="items"
      :required="required"
      :disabled="disabled"
      :error-messages="errorMessages"
      :aria-label="label"
      :style="width ? { width, flex: `0 1 ${width}`, minWidth: 0 } : undefined"
    />
  </div>
</template>

<style scoped>
/* AppFormSelect：ラベルと選択欄を横に配置する。 */
.app-form-select {
  display: flex;
  align-items: flex-start;
  gap: 4px;
}
.app-form-select > label {
  padding-top: 11px;
}
.app-form-select :deep(.v-input) {
  min-width: 0;
}
.app-form-select > .app-form-select__label--hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
</style>
