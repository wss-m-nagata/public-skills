<script setup lang="ts">
// 画面説明のリンク。Headerの画面名の右に置く。
// 全画面で同じウィンドウ名を使うため、別の画面説明を開いても同じウィンドウを使う

const props = defineProps<{
  // 画面説明の開き先
  href: string
  // 画面名。読み上げで、どの画面の説明か分かるようにする
  screenName: string
}>()

// 全画面で共通のウィンドウ名
const HELP_WINDOW_NAME = 'sample_screen_help'

// 別ウィンドウで開く。開けない場合（ポップアップのブロックなど）は、リンクの標準の動作に任せる
function openHelp(event: MouseEvent) {
  const helpWindow = window.open(
    props.href,
    HELP_WINDOW_NAME,
    'popup=yes,width=960,height=720,resizable=yes,scrollbars=yes',
  )
  if (!helpWindow) return
  event.preventDefault()
  helpWindow.focus()
}
</script>

<template>
  <AppFormButton
    :href="href"
    :target="HELP_WINDOW_NAME"
    variant="text"
    color="primary"
    prepend-icon="mdi-book-open-page-variant-outline"
    :aria-label="$t('common.screenHelpLabel', { screen: screenName })"
    data-testid="screen-help"
    @click="openHelp"
  >
    {{ $t('common.screenHelp') }}
  </AppFormButton>
</template>
