// 年月（YYYY-MM）の形式として正しいかを返す
export function isValidMonth(value: string): boolean {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(value)
}
