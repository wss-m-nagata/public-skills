<script setup lang="ts">
const props = defineProps<{
  /** 表示する画面。最後の項目は、今の画面（リンクにしない） */
  items: { title: string; to?: string; accessKey?: string }[]
  /** アクセスキーを受け付けないか。処理の実行中（全画面のマスクを出している間）は true */
  disabled: boolean
}>()

const navigation = ref<HTMLElement | null>(null)

// Altと指定された文字で上位画面へ移動する。重ねて開くもの（ダイアログ、読み込み中）がある間は、背後のリンクを操作しない。
function onKeydown(event: KeyboardEvent, blocked: boolean) {
  if (props.disabled || blocked) return
  if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.repeat) return
  const links = navigation.value?.querySelectorAll<HTMLAnchorElement>('a[data-access-key]') ?? []
  const link = [...links].find(
    (item) => item.dataset.accessKey?.toLowerCase() === event.key.toLowerCase(),
  )
  if (!link) return
  event.preventDefault()
  link.click()
}

useLayerKeydown(onKeydown)
</script>

<template>
  <nav ref="navigation" :aria-label="$t('common.breadcrumbs')" class="breadcrumbs">
    <ol>
      <li v-for="(item, index) in items" :key="index">
        <span v-if="index > 0" aria-hidden="true" class="divider">›</span>
        <span v-if="index === items.length - 1" aria-current="page">{{ item.title }}</span>
        <NuxtLink
          v-else
          :to="item.to"
          :data-access-key="item.accessKey"
          :aria-keyshortcuts="item.accessKey ? `Alt+${item.accessKey.toUpperCase()}` : undefined"
          >{{ item.title
          }}<template v-if="item.accessKey"
            >（{{ item.accessKey.toUpperCase() }}）</template
          ></NuxtLink
        >
      </li>
    </ol>
  </nav>
</template>

<style scoped>
.breadcrumbs {
  margin-bottom: 10px;
}
ol {
  display: flex;
  flex-wrap: wrap;
  list-style: none;
  margin: 0;
  padding: 0;
}
.divider {
  margin: 0 8px;
}
</style>
