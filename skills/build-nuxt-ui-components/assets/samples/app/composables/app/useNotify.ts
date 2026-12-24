// 画面をまたいで通知を共有する。
export function useNotify() {
  const message = useState('notification-message', () => '')
  const visible = useState('notification-visible', () => false)

  // 通知の内容を設定して表示する。
  function notify(text: string) {
    message.value = text
    visible.value = true
  }

  return { message, visible, notify }
}
