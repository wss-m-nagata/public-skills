import { ja as $vuetify } from 'vuetify/locale'
import messages from './ja.json'

// 日本語のメッセージ。
// アプリの文言（複数の画面で使う文言）は、意味のあるキーで、ja.json に置く。
// $vuetify は、Vuetifyの部品（表の「データがありません」など）が使う文言。
// @nuxtjs/i18n があると、Vuetifyの locale の設定は無視されるため、ここに置く
export default {
  ...messages,
  $vuetify,
}
