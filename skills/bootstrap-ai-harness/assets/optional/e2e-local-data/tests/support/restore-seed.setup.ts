import { test } from '@playwright/test'
import { resetLocalData } from './dataset-loader'

test('ローカルの対象表を初期データに戻す', () => {
    resetLocalData('seeded')
})
