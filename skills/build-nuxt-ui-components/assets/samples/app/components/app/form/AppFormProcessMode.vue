<script setup lang="ts" generic="T extends string">
// 処理区分。
// 画面で行える操作の区分から1つを選ぶ。
// 画面ごとに作り分けず、並び方と枠を画面全体でそろえる（components.md「追加コンポーネント」）

defineProps<{
  /**
   * 区分ごとの id の元。
   * 指定すると、各区分のラジオボタンが `<id>-<区分の値>` になる（グループの要素には、id を付けない）。指定しない場合は、id を付けない。
   */
  id?: string
  /** 区分のラジオボタンの name 属性（画面機能設計書の「画面項目名（物理）」） */
  name?: string
  /**
   * 画面で選べる区分。
   * value は区分を表す値、label は画面に表示する名前、disabled は選択できない区分かどうか。
   */
  options: { value: T; label: string; disabled?: boolean }[]
  /**
   * 読み上げの名前。
   * 処理区分以外に使うときに指定する。
   */
  label?: string
}>()

/** 選んでいる区分の値 */
const model = defineModel<T>({ required: true })
</script>

<template>
  <!-- 4つのうち1つだけを選ぶことが分かるよう、グループ全体を枠で囲む -->
  <v-radio-group
    v-model="model"
    inline
    hide-details
    density="compact"
    :aria-label="label ?? $t('common.processMode')"
    :name="name"
    class="app-process-mode"
  >
    <v-radio
      v-for="option in options"
      :id="id ? `${id}-${option.value}` : undefined"
      :key="option.value"
      :label="option.label"
      :value="option.value"
      :disabled="option.disabled"
    />
  </v-radio-group>
</template>

<style scoped>
.app-process-mode {
  flex: 0 0 auto;
  /* 同じ行の小さいボタン（高さ28px）に合わせる */
  height: 28px;
  padding: 0 10px;
  border: 1px solid rgba(var(--v-border-color), 0.42);
  border-radius: 8px;
}

/* 外枠の内側を基準にし、ラジオボタンの幅はVuetifyの既定値を使う。 */
.app-process-mode :deep(.v-input__control),
.app-process-mode :deep(.v-selection-control-group),
.app-process-mode :deep(.v-selection-control),
.app-process-mode :deep(.v-selection-control__wrapper),
.app-process-mode :deep(.v-selection-control__input) {
  height: 100%;
  min-height: 0;
  align-items: center;
}

/* 丸とラベルのまとまりが分かるよう、項目の間は、丸とラベルの間より広くする */
.app-process-mode :deep(.v-selection-control--inline) {
  margin-inline-end: 14px;
}

.app-process-mode :deep(.v-selection-control--inline:last-child) {
  margin-inline-end: 0;
}

/* ラベルは、選ぶ項目より目立たせないため、14pxにする */
.app-process-mode :deep(.v-label) {
  font-size: 14px;
  line-height: 1.3;
  /* フォーカスの線（丸の外側に6px）が、ラベルの文字に重ならないようにする */
  margin-inline-start: 6px;
}
</style>
