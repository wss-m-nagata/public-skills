// 読み込み中も、フォーカスを維持する対象。入力部品が、自分で、読み込み中の状態（読み取り専用など）にする処理を持つ。
// ローディング部品は、どのような状態にするかを知らず、この処理を呼ぶだけ
export interface LoadingKeepTarget {
  // 対象の要素。フォーカスしているかの判定と、操作不可にしない範囲の決定に使う
  getElement: () => HTMLElement | null
  // 読み込み中の状態にする、または戻す
  setBusy: (busy: boolean) => void
}
