<script setup lang="ts">
const props = withDefaults(
  defineProps<{
    // 読み上げ時に対象が分かる名前。
    label: string
    // アイコンを押したときに表示する説明。
    text: string
    // 必要に応じて指定するアクセスキー。
    accessKey?: string
    // 入力項目と重ならないよう、吹き出しを表示する方向。
    location?: 'top' | 'bottom' | 'left' | 'right'
    // 吹き出しの最大の幅（px）。説明文が長いときに広げる。既定は320
    width?: number
  }>(),
  { location: 'top', accessKey: undefined, width: 320 },
)

// アイコン上にいる間の一時表示と、クリックによる固定表示を区別する。
const hovered = ref(false)
const pinned = ref(false)
const open = computed(() => hovered.value || pinned.value)
// 文章を読みやすくするため、末尾以外の句点の後で改行する。
const displayText = computed(() => props.text.replace(/。(?=[^\n])/g, '。\n'))

// 一時表示が閉じられたときは、表示状態を戻す。
function onOpenChange(value: boolean) {
  if (!value) {
    pinned.value = false
    hovered.value = false
  }
}

// 固定を解除しても、マウスがアイコン上なら一時表示を続ける。
function togglePinned() {
  pinned.value = !pinned.value
}
</script>

<template>
  <v-menu
    :model-value="open"
    :location="location"
    :persistent="pinned"
    class="app-form-help-menu"
    :content-class="['app-form-help-content', { 'app-form-help-content--pinned': pinned }]"
    :open-on-click="false"
    :close-on-content-click="false"
    @update:model-value="onOpenChange"
  >
    <template #activator="{ props: activatorProps }">
      <AppFormButton
        v-bind="activatorProps"
        class="app-form-help-button"
        :icon="pinned ? 'mdi-help-circle' : 'mdi-help-circle-outline'"
        variant="text"
        color="primary"
        size="small"
        :aria-label="label"
        :accesskey="accessKey"
        :aria-keyshortcuts="accessKey ? `Alt+${accessKey.toUpperCase()}` : undefined"
        :aria-pressed="pinned"
        @mouseenter="hovered = true"
        @mouseleave="hovered = false"
        @click="togglePinned"
      />
    </template>
    <v-card class="app-form-help-text pa-3 app-text-dense" :max-width="width" role="note">
      {{ displayText }}
    </v-card>
  </v-menu>
</template>

<style scoped>
/* 「？」のボタン。高さは、並べる小さいボタン・処理区分と同じ28px、横幅は押しやすさのため40pxにする。
   入力欄（40px）の横に置くときも、並ぶ部品と上下中央にそろえる。 */
.app-form-help-button {
  width: 40px;
  height: 28px;
  align-self: center;
}

/* 塗りつぶしアイコンの「？」の抜き部分にだけ白を敷く。 */
.app-form-help-button :deep(.mdi-help-circle) {
  background-image: radial-gradient(circle closest-side, rgb(var(--v-theme-on-primary)) 75%, transparent 76%);
}

/* 説明文に含まれる改行を吹き出しに反映する。 */
.app-form-help-text {
  white-space: pre-line;
}
</style>
