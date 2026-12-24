<script setup lang="ts">
// 業務リンクエリア。Headerの下に、すべての画面で置く（navigation.md「5-2. 業務リンクエリア」）。
// 関連画面のリンクは、各ページが definePageMeta の businessLinks で宣言する
import type { BusinessLink } from '~/types/app/pageMeta'

const props = defineProps<{
  /** メニューのボタンを出すか。Side Navigationが非表示の画面では出さない */
  showMenuButton: boolean
  /** 関連画面のリンク。href は、別のタブで開くリンクの移動先（画面のパスから求めたもの） */
  links: (BusinessLink & { href: string })[]
  /** 今の画面のパス。このパスのリンクは、リンクにせず、太字で示す */
  currentPath: string
  /** アクセスキーを受け付けないか。処理の実行中（全画面のマスクを出している間）は true */
  disabled: boolean
}>()

const emit = defineEmits<{
  // メニューのボタンが押された
  toggleMenu: []
}>()

// アクセスキーを割り当てるリンクの数。左から順に、Alt＋1〜9（components.md「アクセスキー」）
const MAX_ACCESS_KEYS = 9

// 位置の番号（1始まり）から、アクセスキーの表示を返す。割り当てがない位置は空
function keyLabel(index: number): string {
  return index < MAX_ACCESS_KEYS ? `（${index + 1}）` : ''
}

// Alt＋数字で、その位置のリンクを開く。今の画面の位置では、何も起きない。
// 重ねて開くもの（ダイアログ、読み込み中）がある間は、受けない
function onKeydown(event: KeyboardEvent, blocked: boolean) {
  if (props.disabled || blocked) return
  if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  if (!/^[1-9]$/.test(event.key)) return
  const target = document.querySelector<HTMLElement>(`[data-business-link="${event.key}"]`)
  event.preventDefault()
  // 今の画面はリンクではないため、見つからなければ何もしない。クリックにすることで、遷移の許可確認も、クリックと同じく行われる
  target?.click()
}

useLayerKeydown(onKeydown)
</script>

<template>
  <v-app-bar id="business-links" height="36" flat class="business-links">
    <AppFormButton
      v-if="showMenuButton"
      id="business-links-menu"
      size="small"
      variant="outlined"
      color="primary"
      prepend-icon="mdi-menu"
      class="ml-5 mr-3 business-links__menu-button"
      :aria-label="$t('common.menuToggle')"
      aria-keyshortcuts="Alt+M"
      @click="emit('toggleMenu')"
    >
      {{ $t('common.menuButton') }}
    </AppFormButton>

    <!-- 関連画面がない画面では、見出しと区切り線も出さない -->
    <template v-if="links.length > 0">
      <v-divider vertical class="my-2" />
      <nav class="app-text-dense business-links__nav" :aria-label="$t('common.related')">
        <!-- 見出し。通常の太さで淡い色にし、今の画面（太字）と区別する -->
        <span class="business-links__label app-text-label">{{ $t('common.relatedHeading') }}</span>
        <template v-for="(link, index) in links" :key="link.to">
          <!-- 今開いている画面は、リンクにせず、太字で示す -->
          <span
            v-if="currentPath === link.to"
            :id="`business-links-${index + 1}`"
            class="font-weight-bold"
            aria-current="page"
            >{{ link.label }}{{ keyLabel(index) }}</span
          >
          <a
            v-else-if="link.newTab"
            :id="`business-links-${index + 1}`"
            :href="link.href"
            target="_blank"
            rel="noopener"
            :aria-keyshortcuts="index < MAX_ACCESS_KEYS ? `Alt+${index + 1}` : undefined"
            :data-business-link="index < MAX_ACCESS_KEYS ? index + 1 : undefined"
          >
            {{ link.label }}{{ keyLabel(index)
            }}<v-icon size="14" class="ml-1" aria-hidden="true">mdi-open-in-new</v-icon
            ><span class="sr-only">{{ $t('common.newTab') }}</span>
          </a>
          <NuxtLink
            v-else
            :id="`business-links-${index + 1}`"
            :to="link.to"
            :aria-keyshortcuts="index < MAX_ACCESS_KEYS ? `Alt+${index + 1}` : undefined"
            :data-business-link="index < MAX_ACCESS_KEYS ? index + 1 : undefined"
          >
            {{ link.label }}{{ keyLabel(index) }}
          </NuxtLink>
        </template>
      </nav>
    </template>
  </v-app-bar>
</template>

<style scoped>
/* 背景は、primaryの薄い色にする（デザインシステム実現方式.md「業務リンクエリア」） */
.business-links {
  background-color: rgba(var(--v-theme-primary), 0.08);
  /* レイアウトに登録した高さの内側に境界線を描く。 */
  box-shadow: inset 0 -1px rgba(var(--v-border-color), var(--v-border-opacity));
}

/* 見出しの文字の色は、ラベルの文字色（app-text-label）。リンクとの間隔だけ、詰める */
.business-links__label {
  margin-right: -8px;
}

/* 規約の高さ36px固定に合わせ、リンクは折り返さず1行に並べる */
.business-links__nav {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: 20px;
  margin-left: 12px;
  white-space: nowrap;
  overflow: hidden;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}
</style>
