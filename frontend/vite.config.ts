import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
export default defineConfig(({mode}) => {
  const env = loadEnv(mode, process.cwd(), '');
  const target = env.BACKEND_URL || 'http://127.0.0.1:8000';
  const proxy = Object.fromEntries(['/api','/health','/openapi.json'].map(path => [path,{target,changeOrigin:true}]));
  return {plugins:[react()],build:{rollupOptions:{output:{manualChunks:{charts:['recharts']}}}},server:{host:'127.0.0.1',port:5173,strictPort:true,proxy},preview:{host:'127.0.0.1',port:4173,proxy}};
});
