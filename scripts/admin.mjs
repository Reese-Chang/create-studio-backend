import { pbkdf2Sync, randomBytes } from 'node:crypto';
import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import passwordPolicy from '../src/password-policy.json' with { type: 'json' };

/** 從終端機讀取密碼，不顯示字元，也不經過 shell 參數或歷史紀錄。 */
export function promptSecret(label) {
  if (!process.stdin.isTTY) throw new Error('請在互動式終端機執行，密碼不可放在命令列參數');
  process.stdout.write(label);
  process.stdin.setRawMode(true);
  process.stdin.resume();
  return new Promise((resolve, reject) => {
    let value = '';
    function finish(error) {
      process.stdin.setRawMode(false);
      process.stdin.pause();
      process.stdin.off('data', onData);
      process.stdout.write('\n');
      if (error) reject(error); else resolve(value);
    }
    function onData(chunk) {
      for (const char of chunk.toString()) {
        if (char === '\u0003') return finish(new Error('已取消'));
        if (char === '\r' || char === '\n') return finish();
        if (char === '\u007f' || char === '\b') value = value.slice(0, -1);
        else if (char >= ' ') value += char;
      }
    }
    process.stdin.on('data', onData);
  });
}

/** 產生與 Django 相容的 PBKDF2-SHA256 格式；每個密碼有不同隨機 salt。 */
export function hashPassword(password) {
  const salt = randomBytes(18).toString('base64url');
  return `pbkdf2_sha256$${passwordPolicy.iterations}$${salt}$${pbkdf2Sync(password, salt, passwordPolicy.iterations, 32, 'sha256').toString('base64')}`;
}

/** 將文字安全地轉成 SQLite 字串常值，單引號會被跳脫。 */
export function quote(value) { return `'${String(value).replaceAll("'", "''")}'`; }

/** 建立或重設帳號；重設時同時撤銷該帳號所有舊登入。 */
async function main() {
  const args = process.argv.slice(2);
  const [action, username] = args;
  if (!['create', 'reset'].includes(action) || !username || username.length > 150 || args.slice(2).some(arg => !['--local', '--remote'].includes(arg)) || (args.includes('--local') && args.includes('--remote'))) {
    throw new Error('用法：npm run admin -- create|reset 帳號 [--local|--remote]');
  }
  const password = await promptSecret('請輸入密碼（至少 12 字元，不顯示）：');
  const confirmation = await promptSecret('請再次輸入密碼：');
  if (password !== confirmation) throw new Error('兩次密碼不一致');
  if (password.length < 12 || password.length > 4096) throw new Error('密碼必須介於 12 至 4096 字元');
  const encoded = hashPassword(password);
  const location = args.includes('--remote') ? '--remote' : '--local';
  if (action === 'reset') {
    const check = spawnSync(process.execPath, ['node_modules/wrangler/bin/wrangler.js', 'd1', 'execute', 'DB', location,
      '--command', `SELECT id FROM admin_users WHERE username = ${quote(username)}`, '--json'], { encoding: 'utf8' });
    if (check.status !== 0) throw new Error('無法確認帳號是否存在，請檢查 D1 設定');
    const result = JSON.parse(check.stdout);
    if (!result[0]?.results?.length) throw new Error('此帳號不存在，請使用 create 建立');
  }
  const sql = action === 'create'
    ? `INSERT INTO admin_users (username, password) VALUES (${quote(username)}, ${quote(encoded)});`
    : `DELETE FROM admin_sessions WHERE user_id IN (SELECT id FROM admin_users WHERE username = ${quote(username)});
UPDATE admin_users SET password = ${quote(encoded)} WHERE username = ${quote(username)};`;
  const directory = await mkdtemp(join(tmpdir(), 'create-studio-admin-'));
  try {
    const path = join(directory, 'admin.sql');
    await writeFile(path, sql, { mode: 0o600 });
    const result = spawnSync(process.execPath, ['node_modules/wrangler/bin/wrangler.js', 'd1', 'execute', 'DB',
      location, '--file', path], { stdio: 'inherit' });
    if (result.status !== 0) throw new Error('帳號操作未完成，請檢查上方錯誤');
    console.log('帳號操作已完成。');
  } finally { await rm(directory, { recursive: true, force: true }); }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
