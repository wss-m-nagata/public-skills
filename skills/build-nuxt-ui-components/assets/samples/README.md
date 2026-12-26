# Nuxtの画面共通部品の見本

部品を選ぶときは下の一覧から設計書を開き、概要と画面レイアウトを確認してください。
各フォルダには設計書、単体テスト仕様書と、両方の生成元があります。

## 取り出し方

「参考のみ」（既定）はこのまま参照します。
「不要」の場合は取り出しません。
「全部」または「指定した部品のみ」の場合は、スキルのルートで次のどちらかを実行してください。
Python 3.10以上を使い、出力先には存在しないフォルダを指定します。

```sh
python scripts/export_samples.py --all ../sample-app
python scripts/export_samples.py --component AppFormMonthField --component AppScreenHeader ../selected
```

指定した部品の実装とテストが参照する子部品も取り出します。
共通の型、補助処理、スタイル、日本語辞書、設定はまとめて付属します。
個別指定ではデモページを含めません。
画面基盤だけを確認する場合のIDは `app.vue` です。

## 見本アプリの確認

全部を取り出したフォルダで、Node.js 24.22.1以上の24系とpnpm 10.33.2を使います。

```sh
pnpm install
pnpm exec nuxt prepare
pnpm typecheck
pnpm test
pnpm dev
```

表示されたURLを開くと、商品一覧の例で表・ツリー・右パネルなどを確認できます。
メニューボタンで関連リンクと見出しの表示を切り替えます。
ツリーの下にある「成功」「エラー」「お知らせ」「警告」で通知を試せます。
各通知は×ボタンで閉じるか、最後の通知から8秒で自動的に消えます。
通知だけを取り出した場合は、導入先の画面基盤に AppFeedbackNotification を一度配置してください。
useNotify() が返す message、kind、visible、notificationId をそれぞれ message、kind、v-model:visible、key に渡します。
組み込み例は部品一覧の app.vue から確認できます。
ログアウトは表示用のメールアドレスを消すだけです。
認証、永続化、業務APIは含みません。
すべての部品の動作例は単体テストを参照してください。

## 既存アプリへ組み込むとき

1. 依存パッケージ、Nuxtの自動インポート設定、Vuetifyのテーマ、フォント、CSS、日本語辞書の差分を確認します。
2. 採用する部品と依存先を選び、既存の同名ファイルや辞書のキーと照合します。
3. リンク先、メニュー、認証状態、通知の管理を導入先に合わせ、テスト用のURLとデータを調整します。
4. 設計書と単体テスト仕様書の内容を実装に合わせ、型チェックとテストを実行します。

## 設計書の再作成

`docs/<部品ID>/設計内容.json` が設計内容、`画像配置.json` が画像と要素番号の位置です。
画像は設計書のExcelに埋め込んであります。
`nablarch-frontend-design-excel` の `scripts/rebuild_ui_component_design.py` に、作業用に複製した部品フォルダとその設計書を渡します。
Windows版Excelと同スキルの実行環境が必要です。
見た目を変更した場合は画面を撮り直し、画像配置も見直してください。

単体テスト仕様書は同スキルの `scripts/build_unit_test_spec.py` に共通コンポーネント用ひな形、`単体テスト仕様書.json`、新しい出力先の順で渡します。

## 部品一覧

| 部品ID | 設計書 | 実装 | 単体テスト |
|---|---|---|---|
| [app.vue](docs/app.vue/) | [画面基盤](docs/app.vue/画面共通部品設計書_app.vue_画面基盤.xlsx) | [Vue](app/app.vue) | [テスト](tests/nuxt/app.test.ts) |
| [AppDataDescriptionList](docs/AppDataDescriptionList/) | [項目名と値の一覧](docs/AppDataDescriptionList/画面共通部品設計書_AppDataDescriptionList_項目名と値の一覧.xlsx) | [Vue](app/components/app/data/AppDataDescriptionList.vue) | [テスト](tests/nuxt/app-data-description-list.test.ts) |
| [AppDataTable](docs/AppDataTable/) | [データ表](docs/AppDataTable/画面共通部品設計書_AppDataTable_データ表.xlsx) | [Vue](app/components/app/data/AppDataTable.vue) | [テスト](tests/nuxt/app-data-table.test.ts) |
| [AppDataTree](docs/AppDataTree/) | [ツリー](docs/AppDataTree/画面共通部品設計書_AppDataTree_ツリー.xlsx) | [Vue](app/components/app/data/AppDataTree.vue) | [テスト](tests/nuxt/app-data-tree.test.ts) |
| [AppFeedbackConfirmDialog](docs/AppFeedbackConfirmDialog/) | [確認ダイアログ](docs/AppFeedbackConfirmDialog/画面共通部品設計書_AppFeedbackConfirmDialog_確認ダイアログ.xlsx) | [Vue](app/components/app/feedback/AppFeedbackConfirmDialog.vue) | [テスト](tests/nuxt/app-feedback-confirm-dialog.test.ts) |
| [AppFeedbackLoading](docs/AppFeedbackLoading/) | [読み込み表示](docs/AppFeedbackLoading/画面共通部品設計書_AppFeedbackLoading_読み込み表示.xlsx) | [Vue](app/components/app/feedback/AppFeedbackLoading.vue) | [テスト](tests/nuxt/app-feedback-loading.test.ts) |
| [AppFeedbackNotification](docs/AppFeedbackNotification/) | [通知](docs/AppFeedbackNotification/画面共通部品設計書_AppFeedbackNotification_通知.xlsx) | [Vue](app/components/app/feedback/AppFeedbackNotification.vue) | [テスト](tests/nuxt/app-feedback-notification.test.ts) |
| [AppFeedbackProgressBar](docs/AppFeedbackProgressBar/) | [処理中の帯](docs/AppFeedbackProgressBar/画面共通部品設計書_AppFeedbackProgressBar_処理中の帯.xlsx) | [Vue](app/components/app/feedback/AppFeedbackProgressBar.vue) | [テスト](tests/nuxt/app-feedback-progress-bar.test.ts) |
| [AppFormAutocomplete](docs/AppFormAutocomplete/) | [候補検索の選択欄](docs/AppFormAutocomplete/画面共通部品設計書_AppFormAutocomplete_候補検索の選択欄.xlsx) | [Vue](app/components/app/form/AppFormAutocomplete.vue) | [テスト](tests/nuxt/app-form-autocomplete.test.ts) |
| [AppFormButton](docs/AppFormButton/) | [ボタン](docs/AppFormButton/画面共通部品設計書_AppFormButton_ボタン.xlsx) | [Vue](app/components/app/form/AppFormButton.vue) | [テスト](tests/nuxt/app-form-button.test.ts) |
| [AppFormCheckbox](docs/AppFormCheckbox/) | [チェックボックス](docs/AppFormCheckbox/画面共通部品設計書_AppFormCheckbox_チェックボックス.xlsx) | [Vue](app/components/app/form/AppFormCheckbox.vue) | [テスト](tests/nuxt/app-form-checkbox.test.ts) |
| [AppFormCheckboxGroup](docs/AppFormCheckboxGroup/) | [チェックボックスグループ](docs/AppFormCheckboxGroup/画面共通部品設計書_AppFormCheckboxGroup_チェックボックスグループ.xlsx) | [Vue](app/components/app/form/AppFormCheckboxGroup.vue) | [テスト](tests/nuxt/app-form-checkbox-group.test.ts) |
| [AppFormHelp](docs/AppFormHelp/) | [補足ボタン](docs/AppFormHelp/画面共通部品設計書_AppFormHelp_補足ボタン.xlsx) | [Vue](app/components/app/form/AppFormHelp.vue) | [テスト](tests/nuxt/app-form-help.test.ts) |
| [AppFormLink](docs/AppFormLink/) | [リンク](docs/AppFormLink/画面共通部品設計書_AppFormLink_リンク.xlsx) | [Vue](app/components/app/form/AppFormLink.vue) | [テスト](tests/nuxt/app-form-link.test.ts) |
| [AppFormMenu](docs/AppFormMenu/) | [メニュー](docs/AppFormMenu/画面共通部品設計書_AppFormMenu_メニュー.xlsx) | [Vue](app/components/app/form/AppFormMenu.vue) | [テスト](tests/nuxt/app-form-menu.test.ts) |
| [AppFormMonthField](docs/AppFormMonthField/) | [年月欄](docs/AppFormMonthField/画面共通部品設計書_AppFormMonthField_年月欄.xlsx) | [Vue](app/components/app/form/AppFormMonthField.vue) | [テスト](tests/nuxt/app-form-month-field.test.ts) |
| [AppFormProcessMode](docs/AppFormProcessMode/) | [処理区分](docs/AppFormProcessMode/画面共通部品設計書_AppFormProcessMode_処理区分.xlsx) | [Vue](app/components/app/form/AppFormProcessMode.vue) | [テスト](tests/nuxt/app-form-process-mode.test.ts) |
| [AppFormRadioGroup](docs/AppFormRadioGroup/) | [ラジオグループ](docs/AppFormRadioGroup/画面共通部品設計書_AppFormRadioGroup_ラジオグループ.xlsx) | [Vue](app/components/app/form/AppFormRadioGroup.vue) | [テスト](tests/nuxt/app-form-radio-group.test.ts) |
| [AppFormSelect](docs/AppFormSelect/) | [選択欄](docs/AppFormSelect/画面共通部品設計書_AppFormSelect_選択欄.xlsx) | [Vue](app/components/app/form/AppFormSelect.vue) | [テスト](tests/nuxt/app-form-select.test.ts) |
| [AppFormSlider](docs/AppFormSlider/) | [スライダー](docs/AppFormSlider/画面共通部品設計書_AppFormSlider_スライダー.xlsx) | [Vue](app/components/app/form/AppFormSlider.vue) | [テスト](tests/nuxt/app-form-slider.test.ts) |
| [AppFormTextField](docs/AppFormTextField/) | [テキストフィールド](docs/AppFormTextField/画面共通部品設計書_AppFormTextField_テキストフィールド.xlsx) | [Vue](app/components/app/form/AppFormTextField.vue) | [テスト](tests/nuxt/app-form-text-field.test.ts) |
| [AppScreenBreadcrumbs](docs/AppScreenBreadcrumbs/) | [パンくず](docs/AppScreenBreadcrumbs/画面共通部品設計書_AppScreenBreadcrumbs_パンくず.xlsx) | [Vue](app/components/app/screen/AppScreenBreadcrumbs.vue) | [テスト](tests/nuxt/app-screen-breadcrumbs.test.ts) |
| [AppScreenBusinessLinks](docs/AppScreenBusinessLinks/) | [業務リンクエリア](docs/AppScreenBusinessLinks/画面共通部品設計書_AppScreenBusinessLinks_業務リンクエリア.xlsx) | [Vue](app/components/app/screen/AppScreenBusinessLinks.vue) | [テスト](tests/nuxt/app-screen-business-links.test.ts) |
| [AppScreenChildScreen](docs/AppScreenChildScreen/) | [子画面](docs/AppScreenChildScreen/画面共通部品設計書_AppScreenChildScreen_子画面.xlsx) | [Vue](app/components/app/screen/AppScreenChildScreen.vue) | [テスト](tests/nuxt/app-screen-child-screen.test.ts) |
| [AppScreenFooter](docs/AppScreenFooter/) | [業務ボタンエリア](docs/AppScreenFooter/画面共通部品設計書_AppScreenFooter_業務ボタンエリア.xlsx) | [Vue](app/components/app/screen/AppScreenFooter.vue) | [テスト](tests/nuxt/app-screen-footer.test.ts) |
| [AppScreenHeader](docs/AppScreenHeader/) | [ヘッダー](docs/AppScreenHeader/画面共通部品設計書_AppScreenHeader_ヘッダー.xlsx) | [Vue](app/components/app/screen/AppScreenHeader.vue) | [テスト](tests/nuxt/app-screen-header.test.ts) |
| [AppScreenHelp](docs/AppScreenHelp/) | [画面説明](docs/AppScreenHelp/画面共通部品設計書_AppScreenHelp_画面説明.xlsx) | [Vue](app/components/app/screen/AppScreenHelp.vue) | [テスト](tests/nuxt/app-screen-help.test.ts) |
| [AppScreenPanelLayout](docs/AppScreenPanelLayout/) | [業務エリアと右側パネルの配置](docs/AppScreenPanelLayout/画面共通部品設計書_AppScreenPanelLayout_業務エリアと右側パネルの配置.xlsx) | [Vue](app/components/app/screen/AppScreenPanelLayout.vue) | [テスト](tests/nuxt/app-screen-panel-layout.test.ts) |
| [AppScreenSectionHeading](docs/AppScreenSectionHeading/) | [節の見出し](docs/AppScreenSectionHeading/画面共通部品設計書_AppScreenSectionHeading_節の見出し.xlsx) | [Vue](app/components/app/screen/AppScreenSectionHeading.vue) | [テスト](tests/nuxt/app-screen-section-heading.test.ts) |
| [AppScreenSideNav](docs/AppScreenSideNav/) | [サイドメニュー](docs/AppScreenSideNav/画面共通部品設計書_AppScreenSideNav_サイドメニュー.xlsx) | [Vue](app/components/app/screen/AppScreenSideNav.vue) | [テスト](tests/nuxt/app-screen-side-nav.test.ts) |
| [AppScreenSidePanel](docs/AppScreenSidePanel/) | [右側パネル](docs/AppScreenSidePanel/画面共通部品設計書_AppScreenSidePanel_右側パネル.xlsx) | [Vue](app/components/app/screen/AppScreenSidePanel.vue) | [テスト](tests/nuxt/app-screen-side-panel.test.ts) |
