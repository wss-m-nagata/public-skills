<script setup lang="ts">
const { notify } = useNotify()
const detailed = ref(true)
const email = ref<string | null>('demo@example.com')
const items = ['ノート', '鉛筆', '消しゴム', '付箋', '定規', 'ファイル', '手帳'].map((name, id) => ({ id, name }))
const headers = [{ title: '番号', key: 'id' }, { title: '商品名', key: 'name' }]
const modes = ['single', 'multiple', 'none'] as const
const links = [{ label: '商品一覧', to: '/', href: '/' }, { label: '分類', to: '/#tree', href: '/#tree' }]
const nodes = [
  { id: 'a', parentId: null, column: 1, label: '文具' },
  { id: 'b', parentId: 'a', column: 2, label: '筆記具' },
  { id: 'c', parentId: 'a', column: 2, label: '紙製品' },
]
const changes = ['normal', 'changed', 'removed'] as const
const actions = new Map([['a', { left: { label: '除外' }, plus: { label: '追加' } }], ['b', { left: { label: '元に戻す' } }]])
const selected = ref<unknown[]>([])
</script>

<template>
  <AppScreenHeader app-title="商品管理サンプル" screen-title="商品一覧"
    :screen-group="detailed ? '商品管理' : undefined" :screen-help-url="detailed ? '/#help' : ''"
    :email="email" @logout="email = null" />
  <div class="pa-5">
    <div id="links">
      <AppScreenBusinessLinks show-menu-button :links="detailed ? links : []" current-path="/"
        :disabled="false" @toggle-menu="detailed = !detailed" />
    </div>
    <div id="crumbs">
      <AppScreenBreadcrumbs :items="[{ title: 'トップ', to: '/', accessKey: 'H' }, { title: '商品一覧' }]" :disabled="false" />
    </div>
    <div id="help" class="py-4">商品名<AppFormHelp label="商品名の説明" location="right" text="商品名は一覧の２列目に表示されます。" /></div>
    <div v-for="mode in modes" :id="mode" :key="mode" class="mb-5">
      <AppDataTable :items="items.slice(0, 3)" :headers="headers" item-value="id" :items-per-page="3" :selection="mode" />
    </div>
    <div id="paging">
      <AppDataTable v-model="selected" :items="items" :headers="headers" item-value="id" :items-per-page="3" />
    </div>
    <div id="tree" class="tree"><AppDataTree :nodes="nodes" selected-id="a" /></div>
    <div id="edit" class="tree">
      <AppDataTree :nodes="nodes.map((node, i) => ({ ...node, state: changes[i] }))"
        show-actions :node-actions="actions" />
    </div>
    <div class="d-flex flex-wrap ga-2 my-4">
      <AppFormButton @click="notify('保存しました。', 'success')">成功</AppFormButton>
      <AppFormButton @click="notify('保存できませんでした。', 'error')">エラー</AppFormButton>
      <AppFormButton @click="notify('一覧を表示しています。')">お知らせ</AppFormButton>
      <AppFormButton @click="notify('商品を選択してください。', 'warning')">警告</AppFormButton>
    </div>
    <div id="panel" style="height: 280px; width: 340px">
      <AppScreenSidePanel title="商品の詳細">
        選択した商品番号は {{ selected[0] ?? '未選択' }} です。
        <template #actions><AppFormButton @click="selected = []">選択解除</AppFormButton></template>
      </AppScreenSidePanel>
    </div>
  </div>
</template>

<style scoped>
.tree { height: 320px; width: min(540px, 100%); }
</style>
