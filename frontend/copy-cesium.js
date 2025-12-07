import { existsSync, mkdirSync, cpSync, rmSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

const src = join(__dirname, 'node_modules/cesium/Build/Cesium');
const dest = join(__dirname, 'public/cesium');

if (existsSync(src)) {
  if (!existsSync(join(__dirname, 'public'))) {
    mkdirSync(join(__dirname, 'public'), { recursive: true });
  }
  if (existsSync(dest)) {
    rmSync(dest, { recursive: true });
  }
  cpSync(src, dest, { recursive: true });
  console.log('✓ Cesium assets copied to public/cesium');
} else {
  console.warn('⚠ Cesium not found in node_modules. Run npm install first.');
}




