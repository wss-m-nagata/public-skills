<script setup lang="ts">
// 画面下部のFooter（layout.md「7. Footer（業務ボタンエリア）」）。
// 戻るボタン（F4）は、戻り先（backTo）を指定した画面にだけ、左端に置く（メニューから開く画面には、置かない）。
// 左端に、画面が置くボタンは、left スロットに渡す。主な業務ボタンは、既定のスロットに渡し、右端に置く

withDefaults(
  defineProps<{
    // 戻るボタンの移動先。指定した画面にだけ、戻るボタンを置く。メニューから開く画面には、指定しない
    backTo?: string
    // 読み上げの名前
    label?: string
  }>(),
  {
    backTo: undefined,
    label: undefined,
  },
)
</script>

<template>
  <!-- 固定のFooterに業務エリアの末尾が隠れないよう、v-footerのapp指定が、業務エリア（v-main）の下に、Footerの高さの余白を作る -->
  <v-footer
    app
    border="t"
    class="app-footer"
    :aria-label="label ?? $t('common.screenActions')"
    data-testid="app-footer"
  >
    <AppFormButton
      v-if="backTo"
      class="app-button-aligned"
      variant="outlined"
      color="primary"
      prepend-icon="mdi-arrow-left"
      shortcut="F4"
      data-testid="back-button"
      :to="backTo"
    >
      {{ $t('button.back') }}
    </AppFormButton>
    <slot name="left" />
    <v-spacer />
    <slot />
  </v-footer>
</template>

<style scoped>
/* Footerの左右の余白は、Main Contentと同じ20px、上下は12px、ボタンの間隔は8px（layout.md「Footer」） */
.app-footer {
  padding: 12px 20px;
  gap: 8px;
}
</style>
