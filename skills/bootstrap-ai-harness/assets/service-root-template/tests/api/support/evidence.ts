// 修正履歴
// <YYYY/MM/DD>: <会社の略称><氏名>: 新規作成。APIの通信と証跡の共通処理。

import { createHash } from 'node:crypto'
import type { APIRequestContext, TestStepInfo } from '@playwright/test'

/** 送るリクエスト。 */
export interface ApiRequest {
  /** HTTPメソッド。 */
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' | 'HEAD' | 'OPTIONS'
  /** ベースURLからの相対パス。ステージ名を保つため先頭にスラッシュを付けない。 */
  path: string
  /** 文字列はそのまま送り、それ以外はJSONとして送る本文。 */
  body?: unknown
}

/** 受け取ったレスポンス。 */
export interface ApiResult {
  /** HTTPステータス。 */
  status: number
  /** JSONの値、またはJSON以外の本文の文字列。 */
  body: unknown
  /** レスポンスヘッダー。 */
  headers: Record<string, string>
}

const SENSITIVE_KEYS = new Set([
  'authorization', 'proxyauthorization', 'cookie', 'setcookie', 'password', 'token',
  'accesstoken', 'refreshtoken', 'idtoken', 'secret', 'clientsecret', 'apikey', 'xapikey',
  'totpsecret', 'xamzsecuritytoken', 'xauthtoken',
])

/** 既知の秘密情報の項目名を判定する。大小文字や区切り文字の違いを吸収する。 */
function _isSensitiveKey(key: string): boolean {
  return SENSITIVE_KEYS.has(key.toLowerCase().replace(/[-_]/g, ''))
}

/** JSONの値とヘッダーの既知の秘密情報を証跡用に伏せる。実際の応答は変更しない。 */
function _redact(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(_redact)
  }
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([key, item]) => [
      key, _isSensitiveKey(key) ? '[REDACTED]' : _redact(item),
    ]))
  }
  return value
}

/** クエリパラメータに含まれる既知の秘密情報を証跡用に伏せる。 */
function _redactUrl(url: string): string {
  const query = url.indexOf('?')
  if (query === -1) {
    return url
  }
  const fragment = url.indexOf('#', query)
  const end = fragment === -1 ? url.length : fragment
  const params = new URLSearchParams(url.slice(query + 1, end))
  const sensitive = [...params.keys()].filter(_isSensitiveKey)
  if (sensitive.length === 0) {
    return url
  }
  for (const key of sensitive) {
    params.set(key, '[REDACTED]')
  }
  return `${url.slice(0, query + 1)}${params.toString()}${url.slice(end)}`
}

/** JSONの本文を取得する。JSON以外は送受信した文字列のまま扱う。 */
function _parseBody(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

/** APIを呼び、通信の証跡をステップに添付して実際の応答を返す。 */
export async function callApi(
  api: APIRequestContext,
  step: TestStepInfo,
  request: ApiRequest,
  attachmentName = step.titlePath.at(-1)!,
): Promise<ApiResult> {
  // OACでLambda関数URLへ転送する構成では、送る本文をハッシュの計算に使う。
  const payload = request.body === undefined
    ? undefined
    : Buffer.from(typeof request.body === 'string' ? request.body : JSON.stringify(request.body))
  const response = await api.fetch(request.path, {
    method: request.method,
    ...(payload === undefined
      ? {}
      : {
          data: payload,
          headers: {
            'Content-Type': 'application/json',
            ...(process.env.API_PAYLOAD_SHA256 === 'true'
              ? { 'x-amz-content-sha256': createHash('sha256').update(payload).digest('hex') }
              : {}),
          },
        }),
  })

  const result: ApiResult = {
    status: response.status(),
    body: _parseBody(await response.text()),
    headers: response.headers(),
  }

  const requestBody = typeof request.body === 'string' ? _parseBody(request.body) : request.body
  await step.attach(attachmentName, {
    body: JSON.stringify(
      {
        request: {
          method: request.method,
          path: _redactUrl(request.path),
          url: _redactUrl(response.url()),
          body: _redact(requestBody),
        },
        response: {
          status: result.status,
          headers: _redact(result.headers),
          body: _redact(result.body),
        },
      },
      null,
      4,
    ),
    contentType: 'application/json',
  })
  return result
}
