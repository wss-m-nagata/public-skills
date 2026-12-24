<script setup lang="ts">
const props = defineProps<{
  appTitle: string
  screenTitle: string
  // 画面が所属するメニューのグループの名称。ない場合は、画面名だけを表示する
  screenGroup?: string
  screenHelpUrl: string
  email: string | null | undefined
}>()

const emit = defineEmits<{ logout: [] }>()

// 画面説明のリンクの読み上げに使う、グループ名つきの画面名
const screenFullName = computed(() =>
  props.screenGroup ? `${props.screenGroup}[${props.screenTitle}]` : props.screenTitle,
)
</script>

<template>
  <v-app-bar height="48" flat class="app-header" color="surface" data-testid="app-header">
    <span class="app-title ml-4">{{ appTitle }}</span>
    <h1 v-if="screenTitle" class="app-text-page-title app-screen-title" data-testid="screen-title">
      <!-- グループ名は、ラベルの文字の色にし、画面名は、本文の色の太字にして、違いを示す。色だけに頼らず、角かっこでも区切る -->
      <template v-if="screenGroup"
        ><span class="app-screen-title__group" data-testid="screen-group">{{ screenGroup }}[</span
        ><span data-testid="screen-name">{{ screenTitle }}</span
        ><span class="app-screen-title__group">]</span></template
      >
      <template v-else>{{ screenTitle }}</template>
    </h1>
    <AppScreenHelp
      v-if="screenTitle && screenHelpUrl"
      :href="screenHelpUrl"
      :screen-name="screenFullName"
    />
    <v-spacer />
    <template v-if="email">
      <span class="app-text-dense mr-4" data-testid="login-user">{{ email }}</span>
      <AppFormButton
        variant="text"
        color="primary"
        prepend-icon="mdi-logout"
        data-testid="logout-button"
        @click="emit('logout')"
      >
        {{ $t('common.logout') }}
      </AppFormButton>
    </template>
  </v-app-bar>
</template>

<style scoped>
/* レイアウトに登録した高さの内側に境界線を描く。 */
.app-header {
  box-shadow: inset 0 -1px rgba(var(--v-border-color), var(--v-border-opacity));
}

.app-title {
  font-size: 16px;
  font-weight: 700;
  white-space: nowrap;
}

/* グループ名とその角かっこは、「ラベルの文字」の色（foundations.md「色」）にし、太字にしない */
.app-screen-title__group {
  color: rgb(var(--v-theme-label));
  font-weight: 400;
}

/* システム名との間に区切りを設ける */
.app-screen-title {
  margin: 0 0 0 8px;
  padding-left: 8px;
  border-left: 1px solid rgba(var(--v-border-color), 0.42);
  white-space: nowrap;
}
</style>
