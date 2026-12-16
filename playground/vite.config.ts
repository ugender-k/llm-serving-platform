import { defineConfig } from 'vite'

const target = process.env.DEMO_TARGET === 'aws'
  ? 'http://127.0.0.1:18000'
  : 'http://127.0.0.1:8000'

export default defineConfig({ define: { __LAB_TRACING__: JSON.stringify(process.env.VITE_TRACING === 'true') }, server: { proxy: { '/v1': target } } })
