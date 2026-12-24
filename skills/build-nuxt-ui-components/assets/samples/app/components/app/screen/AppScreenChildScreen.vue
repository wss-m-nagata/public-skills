<script setup lang="ts">
// 子画面。親画面の上に重ねて開く、小さな画面。
// 親画面と同じく、タイトル（ヘッダーと同じ高さ）、本文、業務ボタンエリア（フッターと同じ作り）を持つ。
// 確認や短いメッセージのためのダイアログ（AppFeedbackConfirmDialog）とは分け、ファイルの選択など、子画面の中で完結する入力や操作に使う。
// 本文は既定のスロット、業務ボタンエリアの主な操作は actions スロット（右端）に渡す。閉じるボタンは、部品が左端に置く（Escでも閉じる）。
// 何を行うか、閉じたあとの処理は、画面が行う
const open = defineModel<boolean>({ required: true })

const props = withDefaults(
  defineProps<{
    // 要素の id の元。指定すると、子画面が id、タイトルが `<id>-title`、閉じるボタンが `<id>-close` になる。指定しない場合は、id を付けない
    id?: string
    // 子画面のタイトル。親画面の画面名と同じ大きさで表示する
    title: string
    // 子画面の幅（px）
    width?: number
    // 閉じるボタンの名前。何も保存せずに閉じる場合は、キャンセル
    closeLabel?: string
    // 開いたときにフォーカスを移す要素のid。指定しない場合は、本文の最初の操作できる要素、なければ閉じるボタン
    initialFocus?: string
  }>(),
  {
    id: undefined,
    width: 560,
    closeLabel: undefined,
    initialFocus: undefined,
  },
)

// 層（重ねて開くもの）として登録し、キーとフォーカスを扱う
const layer = useLayer(open, {
  initialFocus: () => props.initialFocus,
  defaultFocus: (root) =>
    findFirstFocusable(root.querySelector('.child-screen__body') ?? root) ??
    root.querySelector<HTMLElement>('.child-screen__close'),
})

// 根の要素に付ける参照（テンプレートの ref="layerRoot"）
const layerRoot = layer.root
</script>

<template>
  <v-dialog
    v-model="open"
    :max-width="width"
    scrollable
    @after-enter="layer.moveFocusIn"
    @after-leave="layer.restoreFocus"
  >
    <!-- カードの既定は、背景のない枠線のみ（vuetify.config.ts）。子画面は、背景のある形にする -->
    <v-card
      :id="id"
      ref="layerRoot"
      variant="elevated"
      class="child-screen"
      role="dialog"
      :aria-label="title"
    >
      <!-- タイトル。親画面のヘッダーと同じ高さにし、区切り線で本文と分ける -->
      <div class="child-screen__header">
        <h2 :id="id ? `${id}-title` : undefined" class="app-text-page-title child-screen__title">
          {{ title }}
        </h2>
      </div>

      <v-card-text class="child-screen__body">
        <slot />
      </v-card-text>

      <!-- 業務ボタンエリア。閉じるは左端、主な操作は右端に置く（components.md「Button」） -->
      <div class="child-screen__footer">
        <AppFormButton
          :id="id ? `${id}-close` : undefined"
          class="child-screen__close"
          variant="text"
          color="primary"
          aria-keyshortcuts="Escape"
          @click="open = false"
          >{{ closeLabel ?? $t('button.cancel') }}（Esc）</AppFormButton
        >
        <v-spacer />
        <slot name="actions" />
      </div>
    </v-card>
  </v-dialog>
</template>

<style scoped>
/* AppScreenChildScreen：タイトル、本文、業務ボタンエリアの寸法を、親画面（ヘッダー48px、本文の余白20px、フッターの余白12px×20px）にそろえる。 */
.child-screen {
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 48px);
}

.child-screen__header {
  flex: none;
  display: flex;
  align-items: center;
  height: 48px;
  padding: 0 20px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.child-screen__title {
  margin: 0;
  white-space: nowrap;
}

/* 本文が長くなっても、タイトルと業務ボタンエリアは、画面内に残す */
.child-screen__body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding: 20px;
}

.child-screen__footer {
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 20px;
  border-top: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
</style>
