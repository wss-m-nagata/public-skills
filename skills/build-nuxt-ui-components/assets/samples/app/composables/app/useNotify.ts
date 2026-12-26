import type { NotificationKind } from '~/types/app/notification'

// 画面をまたいで通知を共有する。
export function useNotify() {
  const message = useState('notification-message', () => '')
  const visible = useState('notification-visible', () => false)
  const kind = useState<NotificationKind>('notification-kind', () => 'info')
  const notificationId = useState('notification-id', () => 0)

  // 通知の内容を設定して表示する。
  function notify(text: string, notificationKind: NotificationKind = 'info') {
    message.value = text
    kind.value = notificationKind
    notificationId.value += 1
    visible.value = true
  }

  return { message, visible, kind, notificationId, notify }
}
