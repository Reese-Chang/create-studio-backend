import { Hono } from 'hono';
import { Buffer } from 'node:buffer';
import { ApiError } from './errors';
import { readJson, validate, loginSchema } from './validation';
import { sha256, verifyPassword } from './security';
import type { AppEnv } from './types';

export const authRoutes = new Hono<AppEnv>();

/** 登入：檢查密碼與跨 Worker 共用的 D1 限流，回傳一次性的隨機 Session token。 */
export async function login(c: import('hono').Context<AppEnv>): Promise<Response> {
  const { username, password } = validate(loginSchema, await readJson(c.req.raw));
  // 此標頭只在內部金鑰通過後使用；Next.js BFF 負責提供可信任的來源 IP。
  const ip = c.req.header('X-Forwarded-For')?.split(',')[0].trim() || c.req.header('CF-Connecting-IP') || 'unknown';
  const key = await sha256(`${username.toLowerCase()}\0${ip}`);
  const now = Date.now();
  // 先原子保留嘗試次數，並行登入也不能跳過五次限制。
  const attempt = await c.env.DB.prepare(`INSERT INTO login_attempts (key, failures, expires_at, lock_until)
    VALUES (?, 1, ?, 0) ON CONFLICT(key) DO UPDATE SET
    failures = CASE WHEN expires_at <= ? THEN 1 ELSE failures + 1 END,
    expires_at = CASE WHEN expires_at <= ? THEN ? ELSE expires_at END,
    lock_until = CASE WHEN expires_at <= ? THEN 0 ELSE lock_until END
    RETURNING failures, expires_at, lock_until`).bind(key, now + 900000, now, now, now + 900000, now)
    .first<{ failures: number; expires_at: number; lock_until: number }>();
  if (!attempt) throw new Error('Cannot reserve login attempt');
  if (attempt.failures > 5 || attempt.lock_until > now) {
    const wait = Math.max(1, Math.ceil((Math.max(attempt.expires_at, attempt.lock_until) - now) / 1000));
    throw new ApiError(429, 'throttled', `嘗試次數過多，請於 ${wait} 秒後再試`, {}, wait);
  }
  const user = await c.env.DB.prepare('SELECT id, password, is_active FROM admin_users WHERE username = ?')
    .bind(username).first<{ id: number; password: string; is_active: number }>();
  const valid = verifyPassword(password, user?.password);
  if (!valid || !user?.is_active) {
    if (attempt.failures >= 5) {
      await c.env.DB.prepare('UPDATE login_attempts SET lock_until = ?, expires_at = ? WHERE key = ?')
        .bind(now + 900000, now + 900000, key).run();
    }
    throw new ApiError(400, 'invalid_credentials', '帳號或密碼錯誤');
  }
  const token = Buffer.from(crypto.getRandomValues(new Uint8Array(32))).toString('base64url');
  const tokenHash = await sha256(token);
  const timestamp = new Date().toISOString();
  const expires = new Date(Date.now() + 7 * 86400000).toISOString();
  await c.env.DB.batch([
    c.env.DB.prepare('DELETE FROM login_attempts WHERE key = ?').bind(key),
    c.env.DB.prepare('UPDATE admin_users SET last_login = ? WHERE id = ?').bind(timestamp, user.id),
    c.env.DB.prepare(`INSERT INTO admin_sessions (id, user_id, token_hash, created_at, last_used_at, expires_at)
      VALUES (?, ?, ?, ?, ?, ?)`).bind(crypto.randomUUID(), user.id, tokenHash, timestamp, timestamp, expires),
  ]);
  return c.json({ token, expires_at: expires });
}

/** 登出：將當前 Session 設為已撤銷，使 token 立即失效。 */
export async function logout(c: import('hono').Context<AppEnv>): Promise<Response> {
  await c.env.DB.prepare('UPDATE admin_sessions SET revoked_at = ? WHERE id = ?')
    .bind(new Date().toISOString(), c.get('admin').session_id).run();
  return c.json({ message: '已成功登出' });
}

/** 取得目前登入帳號，永不回傳密碼與 token 雜湊。 */
export function me(c: import('hono').Context<AppEnv>): Response {
  const { session_id: _, ...user } = c.get('admin');
  return c.json(user);
}

authRoutes.post('/login', login);
authRoutes.post('/logout', logout);
authRoutes.get('/me', me);
