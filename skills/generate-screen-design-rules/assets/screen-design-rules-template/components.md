# UIコンポーネント

> 各項目の`ローカル参照`は`generate-screen-design-rules` Skillに同梱されたファイルを指し、本プロジェクトには含まれません。詳細は[README.md](./README.md)を参照してください。

Button、Form、Table、Dialogなど、画面で共通利用するUI部品の見た目と使い方を定義します。

## 1. 基本方針

<!-- template-only:start -->
- **状態:** 暫定
- **基本:** DADS
<!-- template-only:end -->

### 説明

画面で使う共通部品の見た目と操作をそろえる方針を定めます。

### 規約

DADSに該当するUI部品がある場合は、DADSの見た目・状態・アクセシビリティ上の考え方を優先します。

同じ役割の部品を、画面ごとに別の見た目で作り分けません。

部品ライブラリや共通コンポーネントとの対応は、[デザインシステム実現方式.md](./デザインシステム実現方式.md)に記載します。

---

## 2. Button

<!-- template-only:start -->
- **状態:** 暫定
- **出典:** DADS
- **参照ヒント:** コンポーネント > ボタン
- **ローカル参照:** `references/dads/components/button/index.md`
<!-- template-only:end -->

### 説明

操作の重要度に応じたボタンの種類と配置を定めます。

### 規約

- 操作の重要度に応じてボタンの種類を使い分ける
- 1つの操作領域でPrimaryを乱立させない
- 同じ意味のボタンは画面ごとに色・サイズを変えない
- ボタンのサイズはDADSの定義から選ぶ
- ボタンの大きさの区分（標準、小など）と、高さの値、使い分けの条件を定める
- hover / focus / disabled等の状態を統一し、見え方を具体値で定める
- ファンクションキーやアクセスキーを割り当てる場合は、対象のブラウザー、OS、支援技術のキーと重ならないことを確認し、重なるキーは、その旨と確認方法を書く
- 画面ごとの判断で変わるもの（実行ボタンを1つにするか、削除ボタンを別に置くかなど）は、基本の形、変えてよい条件（判断の基準）、変えたときの扱いの3つを書く（「〜してよい」だけで終わらせない）

<!-- template-only:start -->
### 確認事項

- [ ] 主要操作ボタンの標準配置を決める
- [ ] 戻る / キャンセル / 保存の順序を決める
<!-- template-only:end -->

---

## 3. Form

<!-- template-only:start -->
- **状態:** 暫定
- **出典:** DADS
- **参照ヒント:** コンポーネント > インプットテキスト／テキストエリア／セレクトボックス／チェックボックス／ラジオボタン／日付ピッカー・カレンダー
- **ローカル参照:** `references/dads/components/input-text/index.md`、`references/dads/components/textarea/index.md`、`references/dads/components/select/index.md`、`references/dads/components/checkbox/index.md`、`references/dads/components/radio/index.md`、`references/dads/components/date-picker/index.md`
<!-- template-only:end -->

### 説明

入力欄とラベル、必須項目、エラーの示し方を定めます。

### 対象

- Text Input
- Textarea
- Select
- Checkbox
- Radio Button
- 日付等の入力部品

### 規約

- ラベルの位置を統一する
- 必須項目の表示方法を統一する
- エラーは対象項目との関係が分かる位置に表示する
- placeholderだけをラベル代わりにしない
- 同じ種類の入力欄は高さ・余白を統一する
- 入力欄の幅は、入力される値の長さに合わせて定める
- ラベルの文字の大きさを、具体値で定める
- 入力欄の状態（通常、フォーカス、無効、エラー）の見え方を、具体値で定める

<!-- template-only:start -->
### 確認事項

- [ ] ラベルの標準位置を決める
- [ ] フォームを1列中心にするか決める
- [ ] 横並びを許可する条件を決める
- [ ] 必須表示の形式を決める
- [ ] 入力値を本文色で表示し、非活性時も値の色を保ち、背景と枠線で状態を区別するか決める
<!-- template-only:end -->

---

## 4. Table / Data Table

<!-- template-only:start -->
- **状態:** 暫定
- **基本:** DADS
- **高度な操作の補完:** Carbon
- **参照ヒント:** コンポーネント > テーブル／データテーブル、テーブルコントロール（DADS）／Data table > Usage > Table toolbar / Batch actions（Carbon）
- **ローカル参照:** `references/dads/components/table/index.md`、`references/dads/components/table-control/index.md`、`references/carbon/data-table/usage.mdx`
<!-- template-only:end -->

### 説明

表の表示と検索、並べ替えなどの操作の使い方を定めます。

### 規約

テーブルの見た目、文字、余白等はDADSを優先します。

必要に応じて以下の機能を利用します。

- ソート
- フィルタ
- ページング
- 行選択
- 複数行選択
- 一括操作
- 検索
- エクスポート

一覧全体に対する操作と、行単位の操作は区別して配置します。

<!-- template-only:start -->
### 確認事項

- [ ] Default / Denseのどちらを標準にするか
- [ ] 行クリックで詳細画面へ移動するか
- [ ] 操作列を設けるか
- [ ] 一括操作を利用するか
- [ ] 並べ替え可能な見出しの文字を囲むフォーカス枠と、行選択のラジオボタンをSpaceまたはEnterで選ぶ操作を確認する
- [ ] 表の縦スクロールは業務領域全体と表内のどちらにするか。両方使う場合は選択基準、表内スクロール時の見出し固定と高さ不足時の扱いを決める。
<!-- template-only:end -->

---

## 5. Dialog / Modal

<!-- template-only:start -->
- **状態:** 暫定
- **基本:** DADS
- **使い分けの補完:** Carbon
- **参照ヒント:** コンポーネント > モーダルダイアログ（DADS）／Modal > Usage（Modalとサイドパネルの使い分け）、UI shell right panel > Usage（Carbon）
- **検索キーワード:** modal vs side panel, editable fields, scrolling
- **ローカル参照:** `references/dads/components/modal-dialog/index.md`、`references/carbon/modal/usage.mdx`、`references/carbon/UI-shell-right-panel/usage.mdx`
<!-- template-only:end -->

### 説明

元の画面の上に開く確認・入力画面を使う条件を定めます。

### 規約

Dialogは、元画面の文脈を保ったまま短時間で完了する操作に利用します。

複雑な入力や大量の情報を扱う処理はDialogに詰め込まず、別画面やSide Panelを検討します。

<!-- template-only:start -->
### 確認事項

- [ ] Side Panel / Drawerを利用するか
- [ ] Dialogで扱う操作の目安を決める
- [ ] 標準の最大幅（例は480px）と、確認用の表があるときに画面内で広げられる範囲を決める
<!-- template-only:end -->

---

## 6. Card

<!-- template-only:start -->
- **状態:** 暫定
- **出典:** DADS
- **参照ヒント:** コンポーネント > カード
- **ローカル参照:** `references/dads/components/card/index.md`
<!-- template-only:end -->

### 説明

関連する情報を枠にまとめて表示する部品の使い方を定めます。

### 規約

関連する情報を一つのまとまりとして見せる必要がある場合に利用します。

意味のない装飾目的では多用しません。

---

## 7. 状態表示

<!-- template-only:start -->
- **状態:** 暫定
- **出典:** DADS
- **参照ヒント:** コンポーネント > ノティフィケーションバナー
- **ローカル参照:** `references/dads/components/notification-banner/index.md`
<!-- template-only:end -->

### 説明

エラー、警告、完了などの状態を利用者に伝える方法を定めます。

### 規約

エラー、警告、完了、情報などは、色だけではなくテキストやアイコン等を組み合わせて意味を伝えます。

---

<!-- template-only:start -->
### 確認事項

- [ ] 通知の表示位置（例は画面上部の左右中央）と閉じる操作を決める
- [ ] 自動で閉じるまでの時間と、表示中に次の通知を受けたときの扱いを決める（例は全種別で一律8秒、最新の通知から計り直す）
- [ ] 更新成功・失敗を操作を妨げないトーストで伝え、操作を止めて判断を求める場合にダイアログを使うか決める
- [ ] 成功・エラー・情報・警告を色、アイコン、種別名で区別し、入力欄ごとのエラーは該当欄の下に表示するか確認する
- [ ] APIのJSONの `\n` を改行として表示し、メッセージをHTMLとして解釈しないことを確認する
<!-- template-only:end -->

## 8. 追加コンポーネント

### 説明

既存の部品では満たせない用途の部品を追加する場合の考え方を定めます。


DADSや既存共通部品にないコンポーネントが必要になった場合に記載します。

<!-- template-only:start -->
- **状態:** 要確認
<!-- template-only:end -->

| コンポーネント | 必要な理由 | 採用元 |
|---|---|---|
| `[例: Tree]` | `[理由]` | `[Radix / TanStack / 独自等]` |

追加する場合は、既存部品で代替できないかを確認してから採用します。
