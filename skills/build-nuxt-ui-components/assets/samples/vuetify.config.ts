import { defineVuetifyConfiguration } from 'vuetify-nuxt-module/custom-configuration'

// 色の値は、画面設計規約の foundations.md「色」と同じ値にする。
// 画面からは値を直接使わず、ここで定義した名前（primary など）で指定する
export default defineVuetifyConfiguration({
  icons: {
    defaultSet: 'mdi',
  },
  // 768px未満を狭い画面として扱う（foundations.md「ブレークポイント」）
  display: {
    mobileBreakpoint: 768,
  },
  theme: {
    defaultTheme: 'light',
    themes: {
      light: {
        dark: false,
        colors: {
          primary: '#3460fb',
          secondary: '#4979f5',
          background: '#ffffff',
          surface: '#ffffff',
          'surface-variant': '#f2f2f2',
          'field-disabled': '#e6e6e6',
          'on-background': '#1a1a1a',
          'on-surface': '#1a1a1a',
          'on-surface-variant': '#1a1a1a',
          // ラベルの文字（入力項目のラベル、業務リンクエリアの見出しなど）。SolidGray 600
          label: '#666666',
          // 表の見出しの背景
          'table-header': '#d6edf0',
          'focus-outline': '#000000',
          'focus-ring': '#ffd43d',
          'table-outline': '#777777',
          'table-divider': '#d1d1d1',
          error: '#ec0000',
          'danger-action': '#B42318',
          warning: '#927200',
          success: '#197a4b',
          info: '#264af4',
        },
        variables: {
          // 枠線と区切り線は、白い背景に対して3:1以上にする（DADSのGray-420と同じ見え方）
          'border-color': '#000000',
          'border-opacity': 0.42,
        },
      },
    },
  },
  // 部品の既定の見た目。画面ごとに指定しなくても、規約の見た目になるようにする
  defaults: {
    VBtn: { variant: 'flat', rounded: 'lg' },
    VBtnToggle: { rounded: 'lg' },
    VTextField: { variant: 'outlined', density: 'compact', hideDetails: 'auto', rounded: 'lg' },
    VSelect: { variant: 'outlined', density: 'compact', hideDetails: 'auto', rounded: 'lg' },
    VTextarea: { variant: 'outlined', density: 'compact', hideDetails: 'auto', rounded: 'lg' },
    VCheckbox: { density: 'compact', hideDetails: 'auto' },
    VDataTable: { density: 'compact' },
    VAlert: { variant: 'tonal', density: 'compact', rounded: 'lg' },
    VCard: { variant: 'outlined', rounded: 'lg' },
    VSheet: { rounded: 'lg' },
  },
})
