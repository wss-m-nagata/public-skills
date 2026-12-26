import { test } from '@playwright/test'
import { resetLocalData } from './dataset-loader'

test('件数を確認する前に対象の表を空にする', () => {
    resetLocalData('empty')
})
