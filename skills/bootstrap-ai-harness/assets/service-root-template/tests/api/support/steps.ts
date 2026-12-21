// 修正履歴
// <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。APIテストのステップと証跡の共通処理。

import { test, type TestStepInfo } from '@playwright/test'

/** ステップの中で行う処理。 */
type StepBody<T> = (step: TestStepInfo) => Promise<T>

/** 試験に必要なデータや状態を準備する。 */
export function precondition<T>(title: string, body: StepBody<T>): Promise<T> {
  return test.step(`前提条件：${title}`, body)
}

/** 結果の判定を含まない操作を実行する。 */
export function operation<T>(title: string, body: StepBody<T>): Promise<T> {
  return test.step(`操作手順：${title}`, body)
}

/** 期待結果を添付してから、操作の結果を確かめる。 */
export function expected<T>(title: string, expectations: string[], body: StepBody<T>): Promise<T> {
  return test.step(`期待結果：${title}`, async (step) => {
    await step.attach(`期待結果：${title}`, {
      body: expectations.map((expectation) => `- **${expectation}**`).join('\n'),
      contentType: 'text/markdown',
    })
    return body(step)
  })
}

/** 得られた値をMarkdownの証跡として添付する。判定の前に呼ぶ。 */
export async function attachActual(step: TestStepInfo, title: string, lines: string[]): Promise<void> {
  await step.attach(`実際の値：${title}`, { body: lines.join('\n'), contentType: 'text/markdown' })
}

/** 得られたCSVをUTF-8のファイルとして添付する。判定の前に呼ぶ。 */
export async function attachCsv(step: TestStepInfo, title: string, csv: string): Promise<void> {
  await step.attach(`実際の値：${title}.csv`, {
    body: Buffer.from(csv, 'utf-8'),
    contentType: 'text/csv',
  })
}

// Monocartの添付表では既定の右寄せがMarkdownの列指定より優先される。
const LEFT_ALIGN_STYLE = '<style>.mcr-attachment-body table td { text-align: left; }</style>'

/** Markdownの表を作る。セル内の縦線と改行で表が崩れないようにする。 */
export function markdownTable(header: string[], rows: string[][]): string[] {
  const cell = (value: string) => value.replace(/\|/g, '\\|').replace(/\r?\n/g, ' ')
  return [
    LEFT_ALIGN_STYLE,
    '',
    `| ${header.map(cell).join(' | ')} |`,
    `| ${header.map(() => ':---').join(' | ')} |`,
    ...rows.map((row) => `| ${row.map(cell).join(' | ')} |`),
  ]
}

/** 試験で追加したデータを片付ける。 */
export function cleanup<T>(title: string, body: StepBody<T>): Promise<T> {
  return test.step(`後片付け：${title}`, body)
}
