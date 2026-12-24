<script setup lang="ts">
// 選択肢から一つを選ぶ入力欄。
withDefaults(
  defineProps<{
    // グループ名。
    label: string
    // 選択肢。
    options: { value: string; label: string; disabled?: boolean }[]
    // 必須項目かどうか。
    required?: boolean
    // 横方向に並べるか。
    inline?: boolean
    // 選択操作を無効にするか。
    disabled?: boolean
    // 選択項目のエラーメッセージ。
    errorMessages?: string | string[]
  }>(),
  { required: false, inline: false, disabled: false, errorMessages: undefined },
)
const model = defineModel<string | null>({ required: true })
</script>

<template>
  <v-radio-group
    v-model="model"
    :inline="inline"
    :disabled="disabled"
    :aria-label="label"
    :aria-required="required || undefined"
    :error-messages="errorMessages"
  >
    <template #label>
      <span class="app-text-dense app-text-label"
        >{{ label
        }}<span v-if="required" class="app-required-label">{{ $t('common.required') }}</span></span
      >
    </template>
    <v-radio
      v-for="option in options"
      :key="option.value"
      :label="option.label"
      :value="option.value"
      :disabled="option.disabled"
    />
  </v-radio-group>
</template>
