<script setup lang="ts" generic="T extends string | number">
// 選択肢と選択値を画面から受け取る。
withDefaults(
  defineProps<{
    id: string
    // 選択肢のチェックボックスの name 属性（画面機能設計書の「画面項目名（物理）」）。指定しない場合は、name を付けない
    name?: string
    label: string
    options: { value: T; label: string; disabled?: boolean }[]
    showLabel?: boolean
    direction?: 'vertical' | 'horizontal'
    required?: boolean
    disabled?: boolean
    errorMessages?: string | string[]
  }>(),
  {
    name: undefined,
    showLabel: true,
    direction: 'vertical',
    required: false,
    disabled: false,
    errorMessages: undefined,
  },
)
const model = defineModel<T[]>({ required: true })
</script>

<template>
  <fieldset
    :id="id"
    class="app-checkbox-group"
    :disabled="disabled"
    :aria-describedby="errorMessages ? `${id}-error` : undefined"
    :aria-required="required || undefined"
  >
    <legend
      class="app-text-dense app-text-label"
      :class="{ 'app-checkbox-group__legend--hidden': !showLabel }"
    >
      {{ label }}<span v-if="required" class="app-required-label">{{ $t('common.required') }}</span>
    </legend>
    <div
      class="app-checkbox-group__options"
      :class="{ 'app-checkbox-group__options--horizontal': direction === 'horizontal' }"
    >
      <v-checkbox
        v-for="option in options"
        :key="option.value"
        v-model="model"
        :value="option.value"
        :name="name"
        :label="option.label"
        :disabled="disabled || option.disabled"
        hide-details
      />
    </div>
    <div v-if="errorMessages" :id="`${id}-error`" class="app-checkbox-group__error" role="alert">
      {{ Array.isArray(errorMessages) ? errorMessages.join(' ') : errorMessages }}
    </div>
  </fieldset>
</template>

<style scoped>
/* AppFormCheckboxGroup：選択肢と読み上げ用のグループ名を配置する。 */
.app-checkbox-group {
  min-width: 0;
  border: 0;
  margin: 0;
  padding: 0;
}
.app-checkbox-group__options--horizontal {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.app-checkbox-group__legend--hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
.app-checkbox-group__error {
  color: rgb(var(--v-theme-error));
  font-size: 14px;
}
</style>
