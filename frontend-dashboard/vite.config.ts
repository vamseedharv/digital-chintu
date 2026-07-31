/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { viteStaticCopy } from 'vite-plugin-static-copy'

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
    // 051_Browser_Wake_Word: onnxruntime-web's WASM binaries must be
    // self-hosted (not CDN-loaded) to match this project's offline-first,
    // no-third-party-runtime-dependency posture — see
    // docs/features/051_Browser_Wake_Word.md. Served from /ort/ in both
    // dev and build (this plugin handles both), matched by
    // `ort.env.wasm.wasmPaths` in src/voice/wakeWordPipeline.ts.
    viteStaticCopy({
      targets: [
        {
          src: 'node_modules/onnxruntime-web/dist/*.wasm',
          dest: 'ort',
        },
      ],
    }),
  ],
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/setupTests.ts',
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
    },
  },
})
