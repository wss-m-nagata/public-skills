<script setup lang="ts">
// ラベル、開閉可能なグループ、画面リンクを表示する。
interface SideLink {
  id: string
  title: string
  to?: string
}
interface SideGroup {
  title: string
  icon: string
  links: SideLink[]
}
interface SideSection {
  title?: string
  groups: SideGroup[]
}
const props = withDefaults(
  defineProps<{
    // メニュー構成。
    items: SideSection[]
    // 現在の画面が所属するリンクの識別子。
    activeItem?: string
    // メニューを業務エリアに重ねるか。
    temporary?: boolean
    // 初期表示でグループを開くか。
    initiallyOpen?: boolean
  }>(),
  { activeItem: undefined, temporary: false, initiallyOpen: false },
)
const opened = defineModel<boolean>({ required: true })
const openedGroups = ref<string[]>([])
const route = useRoute()
const menuRoot = ref<HTMLElement | null>(null)

// 先頭の操作可能なグループにフォーカスを移す。
function focusFirstGroup() {
  menuRoot.value?.querySelector<HTMLElement>('.menu-group:not([aria-disabled="true"])')?.focus()
}

defineExpose({ focusFirstGroup })

// メニューが入れ替わるときは指定された初期状態を適用する。
watch(
  () => props.items,
  (items) => {
    openedGroups.value = props.initiallyOpen
      ? items.flatMap((section) => section.groups.map((group) => group.title))
      : []
  },
  { immediate: true },
)

// リンクの登録時に開かれたグループにも初期指定を適用する。
onMounted(async () => {
  await nextTick()
  openedGroups.value = props.initiallyOpen
    ? props.items.flatMap((section) => section.groups.map((group) => group.title))
    : []
})
</script>

<template>
  <v-navigation-drawer
    v-model="opened"
    width="256"
    border="e"
    :temporary="temporary"
    :scrim="false"
    data-testid="app-side-nav"
  >
    <div ref="menuRoot">
      <v-list
        v-model:opened="openedGroups"
        open-strategy="multiple"
        density="compact"
        nav
        :aria-label="$t('common.menu')"
      >
        <template v-for="(section, index) in items" :key="section.title ?? index">
          <v-divider v-if="index > 0" class="my-2" />
          <v-list-subheader v-if="section.title" class="menu-label">{{
            section.title
          }}</v-list-subheader>
          <v-list-group v-for="group in section.groups" :key="group.title" :value="group.title">
            <template #activator="{ props: activatorProps }">
              <v-list-item
                v-bind="activatorProps"
                :prepend-icon="group.icon"
                :title="group.title"
                class="menu-group"
              />
            </template>
            <v-list-item
              v-for="link in group.links"
              :key="link.id"
              :title="link.title"
              :to="link.to"
              :active="activeItem === link.id"
              :aria-current="
                activeItem === link.id
                  ? route.fullPath === link.to || route.path === link.to
                    ? 'page'
                    : 'location'
                  : undefined
              "
              :disabled="!link.to"
              color="primary"
              class="menu-link"
            />
          </v-list-group>
        </template>
      </v-list>
    </div>
  </v-navigation-drawer>
</template>

<style scoped>
.menu-label {
  font-size: 14px;
  font-weight: 700;
}
.menu-group {
  padding-inline-start: 28px;
}
.menu-link {
  padding-inline-start: 96px;
}
.menu-link::before {
  content: '';
  position: absolute;
  top: 0;
  bottom: 0;
  left: 40px;
  border-left: 1px solid rgba(var(--v-border-color), 0.42);
}
</style>
