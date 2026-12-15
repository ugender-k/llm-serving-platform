import { defineConfig } from 'vite'

const target = process.env.DEMO_TARGET === 'aws'
  ? 'http://127.0.0.1:18000'
  : 'http://127.0.0.1:8000'

export default defineConfig({ server: { proxy: { '/v1': target } } })
