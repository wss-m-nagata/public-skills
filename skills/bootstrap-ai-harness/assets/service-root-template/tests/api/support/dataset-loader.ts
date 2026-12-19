// 修正履歴
// <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。試験データの準備と後片付け。

import { readdir, readFile } from 'node:fs/promises'
import path from 'node:path'

/** 呼び出し側が用意する、試験用DBのトランザクション処理。 */
export type RunTransaction = (
  operation: (execute: (sql: string) => Promise<void>) => Promise<void>,
) => Promise<void>

/** 番号付きSQLを順番に実行し、試験データを準備する。 */
export async function createTestData(folder: string, transaction: RunTransaction): Promise<void> {
  const files = (await readdir(folder))
    .filter((name) => /^\d+_.*\.sql$/.test(name))
    .sort((left, right) => Number.parseInt(left, 10) - Number.parseInt(right, 10) || left.localeCompare(right))
  if (files.length === 0) {
    throw new Error(`試験データのSQLがありません: ${folder}`)
  }
  await transaction(async (execute) => {
    for (const file of files) {
      await execute(await readFile(path.join(folder, file), 'utf8'))
    }
  })
}

/** 試験で追加した行だけを削除するSQLを実行する。 */
export async function deleteTestData(folder: string, transaction: RunTransaction): Promise<void> {
  const sql = await readFile(path.join(folder, 'delete.sql'), 'utf8')
  await transaction(async (execute) => execute(sql))
}

/** 試験データを準備し、途中で失敗した場合にも後片付けを実行する。 */
export async function withTestData<T>(
  folder: string,
  transaction: RunTransaction,
  body: () => Promise<T>,
): Promise<T> {
  await deleteTestData(folder, transaction)
  try {
    await createTestData(folder, transaction)
    return await body()
  } finally {
    await deleteTestData(folder, transaction)
  }
}
