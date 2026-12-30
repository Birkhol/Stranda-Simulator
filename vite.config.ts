import { defineConfig } from 'vite';
export default defineConfig({ base: './', /* relative paths: the game also runs in a sub-folder, as on GitHub Pages */ build: { target: 'es2022', chunkSizeWarningLimit: 6000 }, server: { watch: { ignored: ['**/data/**', '**/.venv/**', '**/validation/**'] } } });
