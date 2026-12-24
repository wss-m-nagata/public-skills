<script setup lang="ts">
// 項目名と値の組を表示する部品（components.md「Description List」）。
// 編集できない値は、入力欄（readonly）ではなく、この部品で表示する

withDefaults(
  defineProps<{
    // 表示する項目名と値。列結合数の既定は1。id は、値の要素に付ける（画面機能設計書の画面項目ID）。指定しない場合は、id を付けない
    items: { term: string; value: string; id?: string; termSpan?: number; valueSpan?: number }[]
    // 各列の幅。省略時は項目名と値の2列。
    columns?: string[]
  }>(),
  { columns: () => ['max-content', '1fr'] },
)
</script>

<template>
  <dl class="app-description-list" :style="{ gridTemplateColumns: columns.join(' ') }">
    <template v-for="(item, index) in items" :key="index">
      <dt class="app-text-dense" :style="{ gridColumn: `span ${item.termSpan ?? 1}` }">
        {{ item.term }}
      </dt>
      <dd
        :id="item.id"
        class="app-text-dense"
        :style="{ gridColumn: `span ${item.valueSpan ?? 1}` }"
      >
        {{ item.value }}
      </dd>
    </template>
  </dl>
</template>

<style scoped>
.app-description-list {
  display: grid;
  margin: 0;
  overflow-x: auto;
}

.app-description-list dt,
.app-description-list dd {
  margin: 0;
  padding: 8px;
  min-width: 0;
  overflow-wrap: anywhere;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}

.app-description-list dt {
  background: rgb(var(--v-theme-table-header));
  font-weight: 700;
}
</style>
