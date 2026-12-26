import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

// ローカルの試験用コンテナ、DB、再作成可能な表だけを指定する。
const container = 'sample-e2e-db'
const database = 'sample_e2e'
const clearSql = 'TRUNCATE TABLE public.sample_products RESTART IDENTITY;'

/** 初期データの読み込みと実行先の確認を済ませてから、1トランザクションで切り替える。 */
export function resetLocalData(state: 'empty' | 'seeded'): void {
    if (process.env.E2E_LOCAL_RESET !== database) {
        throw new Error('ローカル試験用DBの初期化が有効になっていません。')
    }
    // 空にする前にも、復元に必要なファイルを読めることを確認する。
    const seed = readFileSync(resolve(__dirname, '../../sql/seed.sql'), 'utf8').trim()
    if (!seed) throw new Error('初期データのSQLが空です。')

    // Dockerの接続先をローカルに固定し、コンテナ内部のソケットから接続する。
    const socket = process.platform === 'win32'
        ? 'npipe:////./pipe/docker_engine'
        : 'unix:///var/run/docker.sock'
    execFileSync('docker', [
        '--host', socket, 'exec', '-i', container,
        'psql', '-X', '-h', '/var/run/postgresql', '-U', 'sample_test', '-d', database,
        '-v', 'ON_ERROR_STOP=1', '--single-transaction', '-f', '-',
    ], {
        input: state === 'seeded' ? clearSql + '\n' + seed : clearSql,
        stdio: ['pipe', 'inherit', 'inherit'],
    })
}
