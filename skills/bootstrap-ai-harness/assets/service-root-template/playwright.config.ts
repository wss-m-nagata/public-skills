// 修正履歴
// <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。サービスのAPIテストの共通設定。

import fs from 'node:fs'
import path from 'node:path'
import { defineConfig } from '@playwright/test'

// サービス直下の環境設定を読み込む。認証の設定は対象サービスのフィクスチャで行う。
const envFile = path.resolve(process.cwd(), '.env')
if (fs.existsSync(envFile)) {
  process.loadEnvFile(envFile)
}

const apiBaseUrl = process.env.API_BASE_URL
if (!apiBaseUrl) {
  throw new Error('API_BASE_URLに試験対象のAPIのURLを設定してください。')
}

export default defineConfig({
  testDir: './tests/api',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  workers: process.env.CI ? 1 : undefined,
  reporter: [
    ['list'],
    ['monocart-reporter', {
      name: 'APIテストレポート',
      outputFile: './monocart-report/index.html',
      json: false,
    }],
  ],
  use: {
    // ステージ名などのパスを保つため、末尾にスラッシュを付ける。
    baseURL: apiBaseUrl.endsWith('/') ? apiBaseUrl : `${apiBaseUrl}/`,
    trace: 'off',
  },
  projects: [{ name: 'api' }],
})
