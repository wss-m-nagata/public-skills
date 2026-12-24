<script setup lang="ts">
// 実行の確認ダイアログ。実行ボタンを押したあとに開き、キャンセルか、実行を選ばせる。
// 押し間違いで、データが変わるのを防ぐため、処理区分によらず、同じ形にする。
// タイトル、本文、実行のボタンの名前と色は、画面が指定する。
// 実際の処理（APIの呼び出しなど）と、ダイアログを閉じることは、画面が行う（submit を受け取る処理で）。
// 取り消せない操作では、requireText を指定すると、同じ文字を入力するまで、実行のボタンを押せなくできる

const open = defineModel<boolean>({ required: true })

const { t } = useI18n()

const props = withDefaults(
  defineProps<{
    // 要素の id の元。指定すると、ダイアログが id、キャンセルが `<id>-cancel`、実行が `<id>-execute`、確認の入力欄が `<id>-input` になる。指定しない場合は、id を付けない
    id?: string
    // ダイアログのタイトル（例: 更新の確認）
    title: string
    // 確認の文（例: 入力した内容で更新します。よろしいですか。）
    message: string
    // 実行のボタンの名前。画面の実行ボタンの名前に合わせる（例: 更新、削除）
    executeLabel: string
    // 実行のボタンの色。削除は、エラーの色にする
    executeColor?: 'primary' | 'error'
    // 実行のボタンのアイコン（例: mdi-exit-to-app）。指定しない場合は、色に合わせて保存（primary）か削除（error）のアイコン。null ならアイコンを出さない
    executeIcon?: string | null
    // 入力させる文字（例: 削除する分類の名称）。指定すると、同じ文字を入力するまで、実行のボタンを押せない
    requireText?: string
    // 入力欄のラベル（例: 分類名）。requireText を指定したときに使う。指定しない場合は、「文字」
    requireLabel?: string
    // ダイアログの最大幅（px）。表など、幅が要る内容を差し込むときに指定する。指定しない場合は、420（requireText を指定したときは480）
    maxWidth?: number
    // 開いたときにフォーカスを移す要素のid。指定しない場合は、入力欄（requireText を指定したとき）、なければキャンセル
    initialFocus?: string
  }>(),
  {
    id: undefined,
    executeColor: 'primary',
    executeIcon: undefined,
    requireText: undefined,
    requireLabel: undefined,
    maxWidth: undefined,
    initialFocus: undefined,
  },
)

// 層（重ねて開くもの）として登録し、キーとフォーカスを扱う
const layer = useLayer(open, {
  initialFocus: () => props.initialFocus,
  defaultFocus: (root) =>
    root.querySelector<HTMLElement>(
      props.requireText === undefined ? '.confirm-dialog__cancel' : 'input',
    ),
})

// 根の要素に付ける参照（テンプレートの ref="layerRoot"）
const layerRoot = layer.root

// 確認の入力欄の id。ラベルとの関連付けに要るため、id が渡されないときは、自動で付ける
const autoInputId = useId()
const inputId = computed(() => (props.id ? `${props.id}-input` : autoInputId))

// 入力欄のラベル
const labelText = computed(() => props.requireLabel ?? t('confirm.defaultLabel'))

const emit = defineEmits<{
  // 実行を選んだ
  submit: []
  // キャンセルまたはダイアログ外の操作によって閉じた
  cancel: []
}>()

const cancelPending = ref(false)

// ダイアログ自身のキャンセル操作を記録する。
function cancelDialog() {
  cancelPending.value = true
  open.value = false
}

// 画面側がフォーカスを設定できるよう、閉じるアニメーションの完了後に通知する。
function afterLeave() {
  // フォーカスを、開く前の位置へ戻す。画面が、このあとで別の位置へ移してもよい
  layer.restoreFocus()
  if (!cancelPending.value) return
  cancelPending.value = false
  emit('cancel')
}

// 実行のボタンのアイコン。null はアイコンなし、未指定は色に合わせた既定のアイコン
const executeIconName = computed(() => {
  if (props.executeIcon === null) return undefined
  return (
    props.executeIcon ??
    (props.executeColor === 'error' ? 'mdi-delete-outline' : 'mdi-content-save-outline')
  )
})

// 入力された文字
const typedText = ref('')

// 開くたびに、入力欄を空に戻す
watch(open, (value) => {
  if (value) {
    typedText.value = ''
    cancelPending.value = false
  }
})

// 実行のボタンを押せるか。入力を求める場合は、前後の空白を補わず、指定の文字と完全に一致するかで判定する
const canExecute = computed(
  () => props.requireText === undefined || typedText.value === props.requireText,
)

// 確認画面を開いたF12と、確認後の実行を別の押下として扱う。
// キーは、ダイアログの根の要素で受け、背面（window）へ流さない
function onConfirmKeydown(event: KeyboardEvent) {
  if (!open.value || event.key !== 'F12') return
  event.preventDefault()
  event.stopPropagation()
  if (!event.repeat && canExecute.value) emit('submit')
}
</script>

<template>
  <v-dialog
    :model-value="open"
    :max-width="maxWidth ?? (requireText === undefined ? 420 : 480)"
    @update:model-value="
      (value) => {
        if (!value) cancelDialog()
      }
    "
    @after-enter="layer.moveFocusIn"
    @after-leave="afterLeave"
  >
    <!-- カードの既定は、背景のない枠線のみ（vuetify.config.ts）。ダイアログは、背景のある形にする -->
    <v-card
      :id="id"
      ref="layerRoot"
      variant="elevated"
      @keydown="onConfirmKeydown"
    >
      <v-card-title class="confirm-dialog__title">
        <h2 class="app-text-section-title">{{ title }}</h2>
      </v-card-title>

      <v-card-text class="confirm-dialog__body">
        <p class="app-text-body confirm-dialog__message">
          {{ message }}
          <slot name="message-help" />
        </p>

        <!-- 確認する対象の内容（名称、コードなど）。画面が差し込む -->
        <v-sheet v-if="$slots.default" border class="confirm-dialog__content pa-4">
          <slot />
        </v-sheet>

        <template v-if="requireText !== undefined">
          <p class="app-text-dense mt-4 mb-2">
            {{ $t('confirm.typeToConfirm', { label: labelText, text: requireText }) }}<br />
            {{ $t('confirm.typeToConfirmResult', { label: labelText, action: executeLabel }) }}
          </p>
          <AppFormTextField
            :id="inputId"
            v-model="typedText"
            :label="labelText"
          />
        </template>
      </v-card-text>

      <!-- キャンセルは左、主な操作は右端に置く（components.md「Button」） -->
      <v-card-actions class="px-4 pb-4">
        <AppFormButton
          :id="id ? `${id}-cancel` : undefined"
          class="confirm-dialog__cancel"
          variant="text"
          color="primary"
          aria-keyshortcuts="Escape"
          @click="cancelDialog"
          >{{ $t('button.cancel') }}（Esc）</AppFormButton
        >
        <v-spacer />
        <AppFormButton
          :id="id ? `${id}-execute` : undefined"
          :color="executeColor === 'error' ? 'danger-action' : 'primary'"
          :variant="executeColor === 'error' ? 'outlined' : 'flat'"
          :prepend-icon="executeIconName"
          :disabled="!canExecute"
          aria-keyshortcuts="F12"
          @click="emit('submit')"
        >
          {{ executeLabel }}（F12）
        </AppFormButton>
      </v-card-actions>
    </v-card>
  </v-dialog>
</template>

<style scoped>
/* AppFeedbackConfirmDialog：タイトル、本文、差し込む内容の間を、規約の10pxにする（components.md「Dialog」）。
   見出しと段落には、ブラウザの標準の余白があるため、0にして、下の値で空ける */
.confirm-dialog__title {
  padding-bottom: 0;
}

.confirm-dialog__title h2 {
  margin: 0;
}

.confirm-dialog__body {
  padding-top: 10px;
}

.confirm-dialog__body p {
  margin: 0;
}

.confirm-dialog__message {
  display: flex;
  align-items: center;
  gap: 4px;
}

.confirm-dialog__content {
  margin-top: 10px;
}
</style>
