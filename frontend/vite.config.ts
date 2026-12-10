import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  preview: { host: '127.0.0.1' },
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api/monitoring': { target: 'http://127.0.0.1:5080' },
      '/hubs/monitoring': { target: 'http://127.0.0.1:5080', ws: true },
    },
  },
});
