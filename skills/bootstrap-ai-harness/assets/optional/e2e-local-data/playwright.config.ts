import { defineConfig } from '@playwright/test'

// 初期データを使う画面と空の表で始める画面が、同じDBを同時に変更しないようにする。
const mode = process.env.E2E_DATA_MODE ?? 'all'
if (!['all', 'seeded', 'empty'].includes(mode)) {
    throw new Error('E2E_DATA_MODE は all、seeded、empty のいずれかです。')
}

export default defineConfig({
    testDir: './tests',
    testIgnore: '**/IT/**',
    workers: 1,
    fullyParallel: false,
    projects: [
        // 前の試験が強制終了した場合にも、初期状態から始める。
        { name: 'seed', testMatch: '**/support/restore-seed.setup.ts' },
        {
            name: 'seeded',
            testMatch: '**/*.spec.ts',
            testIgnore: ['**/IT/**', '**/product-catalog/**'],
            dependencies: ['seed'],
        },
        {
            name: 'prepare-empty',
            testMatch: '**/support/empty-tables.setup.ts',
            dependencies: mode === 'empty' ? [] : ['seeded'],
            teardown: 'restore',
        },
        { name: 'restore', testMatch: '**/support/restore-seed.setup.ts' },
        {
            name: 'empty',
            testMatch: '**/product-catalog/**/*.spec.ts',
            dependencies: ['prepare-empty'],
        },
    ].filter(project => {
        if (mode === 'all') return true
        const seeded = ['seed', 'seeded'].includes(project.name)
        return mode === 'seeded' ? seeded : !seeded
    }),
})
