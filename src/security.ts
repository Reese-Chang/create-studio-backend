import { pbkdf2Sync, timingSafeEqual } from 'node:crypto';
import { Buffer } from 'node:buffer';
import { ApiError } from './errors';
import type { MiddlewareHandler } from 'hono';
import type { AppEnv } from './types';
import passwordPolicy from './password-policy.json';

const DUMMY_SALT = 'dummy-anti-enumeration';
const DUMMY_HASH = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=';

/** 固定長度雜湊後比較，避免直接比較祕密字串的時間差。 */
export async function secureEqual(left: string, right: string): Promise<boolean> {
  const hashes = await Promise.all([sha256(left), sha256(right)]);
  return timingSafeEqual(Buffer.from(hashes[0]), Buffer.from(hashes[1]));
}

/** Session 只存 SHA-256，資料庫不保存能直接登入的明文 token。 */
export async function sha256(value: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(value));
  return Buffer.from(digest).toString('hex');
}

/** 驗證 Django PBKDF2-SHA256 密碼，沿用原有帳號而不搬移明文密碼。 */
export function verifyPassword(password: string, encoded = ''): boolean {
  const parts = encoded.split('$');
  const [algorithm, rounds, salt, expected] = parts;
  const iterations = Number(rounds);
  const supported = parts.length === 4 && algorithm === 'pbkdf2_sha256'
    && Number.isInteger(iterations) && iterations >= 1
    && iterations <= passwordPolicy.maxSupportedIterations && !!salt && !!expected;
  if (iterations > passwordPolicy.maxSupportedIterations) {
    console.warn('Password hash exceeds Workers iteration limit; administrator password reset required');
  }
  // 不存在、格式錯誤或超限的帳號也做一次預設成本驗證，避免立即返回。
  const actual = pbkdf2Sync(password, supported ? salt : DUMMY_SALT,
    supported ? iterations : passwordPolicy.iterations, 32, 'sha256');
  const target = Buffer.from(supported ? expected : DUMMY_HASH, 'base64');
  const matches = actual.length === target.length && timingSafeEqual(actual, target);
  return supported && matches;
}

/** 所有 /api 請求必須由持有內部金鑰的 Next.js 伺服器送出。 */
export const internalAuth: MiddlewareHandler<AppEnv> = async (c, next) => {
  const provided = c.req.header('X-Internal-Token') || '';
  const tokens = (c.env.INTERNAL_API_TOKENS || '').split(',').map(t => t.trim()).filter(Boolean);
  let valid = false;
  for (const token of tokens) valid = (await secureEqual(provided, token)) || valid;
  if (!provided || !valid) throw new ApiError(401, 'unauthorized', '無效的內部通訊金鑰');
  await next();
};

/** 驗證管理員 token、絕對到期時間及兩小時閒置限制。 */
export const adminAuth: MiddlewareHandler<AppEnv> = async (c, next) => {
  if (c.req.path === '/api/admin/auth/login') return next();
  const auth = c.req.header('Authorization') || '';
  const match = /^Bearer ([^\s]+)$/i.exec(auth);
  if (!match) throw new ApiError(401, 'authentication_failed', '請先登入管理後台');
  const hash = await sha256(match[1]);
  const now = new Date().toISOString();
  const idle = new Date(Date.now() - 2 * 3600 * 1000).toISOString();
  // UPDATE ... RETURNING 將驗證與續期放在同一個操作，避免撤銷時的競爭。
  const session = await c.env.DB.prepare(`UPDATE admin_sessions SET last_used_at = ?
    WHERE token_hash = ? AND revoked_at IS NULL AND expires_at > ? AND last_used_at > ?
    AND user_id IN (SELECT id FROM admin_users WHERE is_active = 1)
    RETURNING id, user_id`).bind(now, hash, now, idle).first<{ id: string; user_id: number }>();
  if (!session) throw new ApiError(401, 'authentication_failed', '登入憑證已過期或撤銷，請重新登入');
  const user = await c.env.DB.prepare('SELECT id, username, email, last_login FROM admin_users WHERE id = ?')
    .bind(session.user_id).first<{ id: number; username: string; email: string; last_login: string | null }>();
  if (!user) throw new ApiError(401, 'authentication_failed', '無效的登入憑證');
  c.set('admin', { ...user, session_id: session.id });
  await next();
};
