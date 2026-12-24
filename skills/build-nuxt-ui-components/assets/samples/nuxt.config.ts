export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  ssr: false,
  imports: { dirs: ['~/composables/**', '~/utils/**'] },
  css: ['@fontsource/noto-sans-jp/400.css', '@fontsource/noto-sans-jp/700.css',
    '@fontsource/noto-sans-mono/400.css', '@mdi/font/css/materialdesignicons.css', '~/assets/css/main.css'],
  modules: ['@nuxtjs/i18n', 'vuetify-nuxt-module'],

  // メッセージ（複数の画面で使う文言）の管理。日本語のみで、URLに言語の接頭辞を付けない
  i18n: {
    strategy: 'no_prefix',
    defaultLocale: 'ja',
    locales: [{ code: 'ja', language: 'ja-JP', name: '日本語', file: 'ja.ts' }],
    // メッセージのキーの型を生成し、キーの補完を効かせる。未定義のキーは、型チェックではエラーにならない（t の型が、任意の文字列を受け付けるため）
    experimental: { typedOptionsAndMessages: 'default' },
  },

  vuetify: {
    moduleOptions: {
      // NuxtビルトインのuseLayoutと衝突するため、Vuetify側をuseVLayoutにリネームする
      prefixComposables: ['useLayout'],
    },
    vuetifyOptions: './vuetify.config.ts',
  },
})
