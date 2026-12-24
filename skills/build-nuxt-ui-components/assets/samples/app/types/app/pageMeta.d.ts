export interface BusinessLink {
  // リンクの文字
  label: string
  // 移動先のパス
  to: string
  // true のときだけ、別のタブで開く専用のリンクにする
  newTab?: boolean
}
