<script setup lang="ts" generic="T extends object">
// 表の単一行選択と複数行選択を共通化する。
// 総件数（itemsLength）を渡したときは、並べ替えとページ分けを画面の中で行わず、渡された行をそのまま表示する（サーバーで行う）
import { VDataTable, VDataTableServer } from 'vuetify/components'

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    // 行の一覧。
    items: T[]
    // 行の識別子となるプロパティ。
    itemValue: keyof T & string
    // 1ページの表示件数。呼び出し元が正の整数を指定する。
    itemsPerPage: number
    // 選択方法。
    selection?: 'none' | 'single' | 'multiple'
    // 選択操作を無効にする。
    selectionDisabled?: boolean
    // 利用可能な高さに伸縮し、見出しを固定して表内をスクロールする。
    flexible?: boolean
    // 見出しを固定する。
    fixedHeader?: boolean
    // 表の最大の高さ（px）。行が多く、この高さを超えるときは、見出しを固定して、行だけをスクロールする。行が少ないときは、行の数の高さになる
    maxHeight?: number
    // 検索結果の総件数。指定すると、並べ替えとページ分けを、画面の中で行わない（サーバーで行い、そのページの行を items に渡す）
    itemsLength?: number
  }>(),
  {
    selection: 'single',
    selectionDisabled: false,
    flexible: false,
    fixedHeader: false,
    maxHeight: undefined,
    itemsLength: undefined,
  },
)
const selected = defineModel<unknown[]>({ default: () => [] })
const page = defineModel<number>('page', { default: 1 })
// 並べ替えの状態。列の見出しを押すと変わる。key は列、order は方向（asc、desc）
const sortBy = defineModel<{ key: string; order: 'asc' | 'desc' }[]>('sortBy', { default: () => [] })
// ページの数。サーバーで分けるときは、総件数から求める
const pageCount = computed(() =>
  Math.ceil((props.itemsLength ?? props.items.length) / props.itemsPerPage),
)
// 使う表。総件数を渡したときは、サーバーで並べ替え・ページ分けをする表にする
const tableComponent = computed(() =>
  props.itemsLength === undefined ? VDataTable : VDataTableServer,
)

// 単一選択時は範囲選択中のクリックを無視する。
function onRowClick(_event: Event, data: { item: T }) {
  if (props.selectionDisabled || props.selection !== 'single' || window.getSelection()?.toString())
    return
  selected.value = [data.item[props.itemValue]]
}

// 選択された行を強調する。
function rowProps(data: { item: T }) {
  return {
    class: selected.value.includes(data.item[props.itemValue]) ? 'app-data-table-selected' : '',
  }
}
</script>

<template>
  <component
    :is="tableComponent"
    v-model="selected"
    v-model:page="page"
    v-model:sort-by="sortBy"
    v-bind="$attrs"
    class="app-data-table"
    :class="{
      'app-data-table--flexible': flexible,
      'app-data-table--limited': maxHeight !== undefined,
    }"
    :style="maxHeight !== undefined ? { maxHeight: `${maxHeight}px` } : undefined"
    :fixed-header="flexible || fixedHeader || maxHeight !== undefined"
    :items="items"
    :items-length="itemsLength"
    :item-value="itemValue"
    :items-per-page="itemsPerPage"
    :select-strategy="selection === 'single' ? 'single' : 'page'"
    :show-select="selection !== 'none'"
    :row-props="rowProps"
    @click:row="onRowClick"
  >
    <template #[`item.data-table-select`]="{ internalItem, isSelected, toggleSelect }">
      <v-radio-group
        v-if="selection === 'single'"
        :model-value="isSelected([internalItem])"
        :disabled="selectionDisabled"
        hide-details
        density="compact"
        :aria-label="$t('common.selectRow', { number: internalItem.index + 1 })"
      >
        <v-radio
          :value="true"
          @click.stop="!isSelected([internalItem]) && toggleSelect(internalItem)"
          @keydown.enter.stop.prevent="!selectionDisabled && !isSelected([internalItem]) && toggleSelect(internalItem)"
        />
      </v-radio-group>
      <v-checkbox-btn
        v-else
        :model-value="isSelected([internalItem])"
        :disabled="selectionDisabled"
        :aria-label="$t('common.selectRow', { number: internalItem.index + 1 })"
        @click.stop="toggleSelect(internalItem)"
      />
    </template>
    <template
      v-if="selection === 'multiple'"
      #[`header.data-table-select`]="{ allSelected, selectAll }"
    >
      <v-checkbox-btn
        :model-value="allSelected"
        :disabled="selectionDisabled"
        :aria-label="$t('common.selectAllRows')"
        @update:model-value="selectAll(!!$event)"
      />
    </template>
    <template #bottom>
      <slot name="bottom">
        <v-pagination
          v-if="pageCount > 1"
          v-model="page"
          :length="pageCount"
          density="comfortable"
          class="my-2"
        />
      </slot>
    </template>
    <template v-for="(_, name) in $slots" #[name]="slotProps">
      <slot :name="name" v-bind="slotProps ?? {}" />
    </template>
  </component>
</template>

<style scoped>
/* 表内スクロールでは、ページ送りを残して行の領域を伸縮する。 */
.app-data-table--flexible {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  min-height: 180px;
}

.app-data-table--flexible :deep(.v-table__wrapper) {
  flex: 1 1 0;
  min-height: 0;
  overflow: auto;
}

/* 絞り込みなどで最終行の下に余白が残る場合も、行の終わりが分かるようにする。 */
.app-data-table--flexible
  :deep(.v-table__wrapper > table > tbody > tr:last-child:not(.v-data-table-rows-no-data, .v-data-table-rows-loading) > td) {
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

/* 最大の高さを指定したときは、行の領域だけをスクロールし、見出しとページ送りは残す。 */
.app-data-table--limited {
  display: flex;
  flex-direction: column;
}

.app-data-table--limited :deep(.v-table__wrapper) {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
}

:deep(.app-data-table-selected) {
  background-color: rgba(var(--v-theme-primary), 0.12);
  font-weight: 700;
}
</style>
