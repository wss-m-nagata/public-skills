// 修正履歴
// <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。テストファイルごとの証跡出力設定。

import path from 'node:path'
import { defineConfig } from '@playwright/test'
import base from './playwright.config'

// 実行対象のテストファイル名をワーカープロセスにも引き継ぐ。
const specArgs = process.argv.filter((arg) => /\.spec\.[tj]s$/.test(arg))
if (specArgs.length > 1) {
  throw new Error('証跡の取得対象にはテストファイルを1つ指定してください。')
}

const name = specArgs[0]
  ? path.basename(specArgs[0]).replace(/\.spec\.[tj]s$/, '')
  : process.env.EVIDENCE_NAME
if (!name || name === '.' || name === '..' || /[\\/]/.test(name)) {
  throw new Error('証跡の取得対象を指定してください。例: npm run test:api:evidence -- tests/api/AB0101_一覧取得.spec.ts')
}

// 実行日をYYYYMMDDでそろえる。
const now = new Date()
const date = process.env.EVIDENCE_DATE ?? [
  now.getFullYear(),
  String(now.getMonth() + 1).padStart(2, '0'),
  String(now.getDate()).padStart(2, '0'),
].join('')
if (!/^\d{8}$/.test(date)) {
  throw new Error('EVIDENCE_DATEはYYYYMMDD形式で指定してください。')
}
process.env.EVIDENCE_NAME = name
process.env.EVIDENCE_DATE = date

export default defineConfig({
  ...base,
  reporter: [
    ['list'],
    ['monocart-reporter', {
      name: 'APIテストレポート',
      outputFile: `evidence/${name}/${date}/index.html`,
      json: false,
    }],
  ],
  use: { ...base.use, trace: 'off' },
})
