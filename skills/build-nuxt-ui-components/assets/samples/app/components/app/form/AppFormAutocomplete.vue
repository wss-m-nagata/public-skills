<script setup lang="ts">
// コードと名称を検索し、候補にある値だけを選択する。
withDefaults(
  defineProps<{
    // 入力欄とラベルの関連付けに使う識別子。
    id: string
    // 入力欄の name 属性（画面機能設計書の「画面項目名（物理）」）。指定しない場合は、name を付けない
    name?: string
    // 入力項目の名前。
    label: string
    labelWidth?: string
    width?: string
    showLabel?: boolean
    // 表示名と選択値の一覧。
    items: { title: string; value: number }[]
    // 候補を選べない状態。
    disabled?: boolean
    // 候補を読み込んでいる状態。
    loading?: boolean
    // 入力方法や、操作できる条件の説明。
    help?: string
    // 選択が必須か。
    required?: boolean
    errorMessages?: string | string[]
  }>(),
  {
    name: undefined,
    showLabel: true,
    labelWidth: undefined,
    width: undefined,
    help: undefined,
    errorMessages: undefined,
  },
)

const model = defineModel<number | null>({ required: true })
const menuOpen = ref(false)
registerEscapeBlocker(menuOpen)
let menuEscapeEvent: KeyboardEvent | null = null

// 部品の内部処理で一覧が閉じる前に、Escapeの対象を記録する。
function onKeydownCapture(event: KeyboardEvent) {
  if (event.key === 'Escape' && menuOpen.value) menuEscapeEvent = event
}

// 一覧を閉じたEscapeだけを親へ伝えず、一覧が閉じていれば親へ伝える。
function onKeydown(event: KeyboardEvent) {
  if (event === menuEscapeEvent) {
    event.stopPropagation()
    menuEscapeEvent = null
  }
}
</script>

<template>
  <div class="app-form-autocomplete" @keydown.capture="onKeydownCapture" @keydown="onKeydown">
    <label
      :for="id"
      class="app-text-dense app-text-label"
      :class="{ 'app-form-autocomplete__label--hidden': showLabel === false }"
      :style="showLabel !== false && labelWidth ? { flex: `0 0 ${labelWidth}` } : undefined"
      >{{ label
      }}<span v-if="required" class="app-required-label">{{ $t('common.required') }}</span></label
    >
    <div
      class="app-form-autocomplete__control"
      :style="width ? { width, flex: `0 1 ${width}` } : undefined"
    >
      <v-autocomplete
        :id="id"
        v-model="model"
        v-model:menu="menuOpen"
        :name="name"
        :items="items"
        :disabled="disabled"
        :loading="loading"
        :required="required"
        :error-messages="errorMessages"
        :aria-label="label"
        variant="outlined"
        density="compact"
        :no-data-text="$t('common.noCandidates')"
        clearable
        :hide-details="errorMessages ? false : true"
      />
    </div>
    <AppFormHelp v-if="help" :label="`${label}について`" :text="help" />
  </div>
</template>

<style scoped>
/* AppFormAutocomplete：ラベルと検索可能な選択欄を横に並べる。 */
.app-form-autocomplete {
  display: flex;
  align-items: flex-start;
  gap: 4px;
}

.app-form-autocomplete > label {
  padding-top: 11px;
}

.app-form-autocomplete__control {
  flex: 1 1 auto;
  min-width: 0;
}

.app-form-autocomplete > .app-form-autocomplete__label--hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}
</style>
