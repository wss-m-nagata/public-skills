// ツリー部品（AppDataTree）が扱うノードと、ノードごとの操作の型。業務の語を持たない

/** ノードの見た目の状態。色と枠は、部品が決める */
export type AppDataTreeState =
  // 通常。実線の枠
  | 'normal'
  // 変更が予定されているもの。破線の枠と、薄い青の背景
  | 'changed'
  // 取り除かれるもの。破線の枠、灰色の背景と文字、取り消し線
  | 'removed'
  // 枠を描かない。座標と親子の線には使う（階層の空きを、出さないときなど）
  | 'hidden'

/** ツリーのノード。画面は、これを継承して、必要な項目を足してよい（イベントでは、渡したオブジェクトがそのまま返る） */
export interface AppDataTreeNode {
  /** 識別子。ツリーの中で一意 */
  id: string
  /** 親の識別子。最上位は null。一覧にない識別子のときも、最上位として置く */
  parentId: string | null
  /** 列の位置。最も小さい値が左端になる。列の数は、この値の幅で決まる */
  column: number
  /** 表示名 */
  label: string
  /** 右寄せの補助表示。省略できる */
  subLabel?: string
  /** 読み上げの名前。状態も含めて、画面が渡す。省略時は label */
  ariaLabel?: string
  /** 見た目の状態。省略時は normal */
  state?: AppDataTreeState
  /** true のとき、ノードの中身（label と subLabel の代わり）を、node スロットで描く。省略時は false */
  customContent?: boolean
}

/** ノードのボタン1つの指定 */
export interface AppDataTreeAction {
  /** 読み上げの名前とツールチップ */
  label: string
}

/**
 * ノードごとの、ボタンの指定。指定したボタンだけを出す。
 * ボタンの種類は、部品がノードの状態から決める（画面は指定しない）
 */
export interface AppDataTreeNodeActions {
  /** 左のボタン。状態が normal なら「－」、changed と removed なら「元に戻す」になる */
  left?: AppDataTreeAction
  /** 右のボタン（＋）。状態が removed のノードには、指定しても出さない */
  plus?: AppDataTreeAction
}
