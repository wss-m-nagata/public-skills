<script setup lang="ts">
// ラベルと入力欄を関連付け、入力幅を指定できるようにする。
defineOptions({ inheritAttrs: false })
const emit = defineEmits<{
  // キーが押されたとき。共通処理を通したあとに通知する。読み込み中のTabとEnterは、通知しない
  keydown: [event: KeyboardEvent]
  // 入力欄からフォーカスが外れたとき
  blur: [event: FocusEvent]
}>()
const props = withDefaults(
  defineProps<{
    // 入力欄とラベルを関連付ける識別子。
    id: string
    // 入力欄の名前。
    label: string
    // ラベルの表示幅と画面上の表示有無。
    labelWidth?: string
    showLabel?: boolean
    // 入力欄の幅。
    width?: string
    // 必須項目かどうか。
    required?: boolean
    // 画面から渡されたエラーメッセージ。
    errorMessages?: string | string[]
    // エラー文をラベルと入力欄の下全体に表示する。
    errorBelowLabel?: boolean
    // エラーや補足欄の表示方法。
    hideDetails?: boolean | 'auto'
    // 入力可能な文字種。未指定は制限しない。
    characterType?: 'any' | 'numeric' | 'alphanumeric' | 'ascii' | 'katakana'
  }>(),
  {
    labelWidth: undefined,
    showLabel: true,
    width: undefined,
    required: false,
    errorMessages: undefined,
    hideDetails: 'auto',
    characterType: 'any',
  },
)
const model = defineModel<string>()
const validationError = ref('')
const displayedErrors = computed(() => {
  const external =
    typeof props.errorMessages === 'string'
      ? props.errorMessages
        ? [props.errorMessages]
        : []
      : (props.errorMessages ?? [])
  return [...(validationError.value ? [validationError.value] : []), ...external]
})
// エラーがある場合は、呼び出し元が補足欄を隠していても表示する。
const hasErrors = computed(() => displayedErrors.value.length > 0)

const { t } = useI18n()

// 実行時に必須と文字種を検査し、入力中の値は変更しない。
function validate(): boolean {
  const value = model.value ?? ''
  validationError.value = ''
  if (props.required && value.trim() === '') {
    validationError.value = t('validation.required', { label: props.label })
  } else if (value) {
    const types = {
      numeric: { pattern: /^[0-9]+$/, name: t('validation.numeric') },
      alphanumeric: { pattern: /^[A-Za-z0-9]+$/, name: t('validation.alphanumeric') },
      ascii: { pattern: /^[\x20-\x7e]+$/, name: t('validation.ascii') },
      katakana: { pattern: /^[ァ-ヺー]+$/, name: t('validation.katakana') },
    }
    if (props.characterType !== 'any') {
      const rule = types[props.characterType]
      if (!rule.pattern.test(value))
        validationError.value = t('validation.characterType', {
          label: props.label,
          type: rule.name,
        })
    }
  }
  return !validationError.value
}

// 読み込み中か。ローディング部品が、setBusyで切り替える。読み込み中は、読み取り専用にして、値を変えられないようにする。
// 読み取り専用は、フォーカスを外さない。年月・日付の入力欄は、フォーカスが外れると、年と月のどちらにいたかを戻せない
const busy = ref(false)
const attrs = useAttrs()
const readonlyValue = computed(() => busy.value || (attrs.readonly as boolean | undefined))
const root = ref<HTMLElement | null>(null)

// キーダウンの共通処理。読み込み中は、Tabでフォーカスが外へ出ないよう、TabとEnterを止める
function onKeydown(event: KeyboardEvent) {
  if (busy.value && (event.key === 'Tab' || event.key === 'Enter')) {
    event.preventDefault()
    return
  }
  emit('keydown', event)
}

// フォーカスが外れたときの共通処理。今は、画面へ通知するだけ
function onBlur(event: FocusEvent) {
  emit('blur', event)
}

// ローディング部品へ渡す、フォーカス維持の対象としての窓口
function getElement(): HTMLElement | null {
  return root.value?.querySelector('input') ?? null
}
function setBusy(value: boolean) {
  busy.value = value
}

// 画面が実行ボタンの処理から検査を呼び出す。ローディング部品が、フォーカス維持の対象として使う（getElement、setBusy）
defineExpose({ validate, getElement, setBusy })
</script>

<template>
  <div
    ref="root"
    class="app-form-text-field"
    :class="{ 'app-form-text-field--error-below-label': errorBelowLabel }"
    :style="
      errorBelowLabel
        ? { gridTemplateColumns: `${showLabel ? labelWidth ?? 'auto' : '0'} minmax(0, ${width ?? '1fr'})` }
        : undefined
    "
  >
    <label
      :for="id"
      class="app-text-dense app-text-label"
      :class="{ 'app-form-text-field__label--hidden': !showLabel }"
      :style="showLabel && labelWidth ? { flex: `0 0 ${labelWidth}` } : undefined"
      >{{ label
      }}<span v-if="required" class="app-required-label">{{ $t('common.required') }}</span></label
    >
    <v-text-field
      :id="id"
      v-model="model"
      v-bind="$attrs"
      :readonly="readonlyValue"
      :required="required"
      :error-messages="displayedErrors"
      :aria-invalid="errorBelowLabel ? hasErrors : undefined"
      :hide-details="hasErrors ? false : hideDetails"
      :style="width ? { width, flex: `0 1 ${width}`, minWidth: 0 } : undefined"
      @keydown="onKeydown"
      @blur="onBlur"
    />
  </div>
</template>

<style scoped>
/* AppFormTextField：ラベルと入力欄を横に配置する。 */
.app-form-text-field {
  display: flex;
  align-items: flex-start;
  gap: 4px;
}

.app-form-text-field label {
  padding-top: 11px;
}

.app-form-text-field .app-form-text-field__label--hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

/* ラベルと入力欄を同じ行に固定し、エラー文だけを下に配置する。 */
.app-form-text-field--error-below-label {
  display: grid;
}

.app-form-text-field--error-below-label label {
  grid-area: 1 / 1 / 2 / 2;
}

.app-form-text-field--error-below-label :deep(.v-input) {
  display: contents;
}

.app-form-text-field--error-below-label :deep(.v-input__control) {
  grid-area: 1 / 2 / 2 / 3;
}

.app-form-text-field--error-below-label :deep(.v-input__details) {
  grid-area: 2 / 1 / 3 / -1;
  padding-inline: 0;
}
</style>
