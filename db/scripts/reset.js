import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

// TRUNCATE ... RESTART IDENTITY CASCADE 已內含於 001_seed.sql 開頭，
// 因此重置只需依序重跑 migrate（冪等）與 seed 即可，不另寫第二份清空邏輯。
const args = process.argv.includes('--test') ? ['--test'] : [];

console.log('開始重置資料庫...');

execFileSync('node', [path.join(__dirname, 'migrate.js'), ...args], { stdio: 'inherit' });
execFileSync('node', [path.join(__dirname, 'seed.js'), ...args], { stdio: 'inherit' });

console.log('資料庫重置完成。');
