import { beforeEach, expect, it, vi } from 'vitest';
import { pbkdf2Sync } from 'node:crypto';
import { verifyPassword } from '../src/security';
import policy from '../src/password-policy.json';

// 本機 workerd 不強制雲端上限；明確模擬限制，避免本機通過而部署失敗。
vi.mock('node:crypto', async importOriginal => {
  const original = await importOriginal<typeof import('node:crypto')>();
  return { ...original, pbkdf2Sync: vi.fn((...args: Parameters<typeof original.pbkdf2Sync>) => {
    if (args[2] > 100_000) throw new DOMException('PBKDF2 iteration limit', 'NotSupportedError');
    return original.pbkdf2Sync(...args);
  }) };
});

beforeEach(() => { vi.mocked(pbkdf2Sync).mockClear(); });

it('密碼政策符合已確認的雲端上限', () => {
  expect(policy.iterations).toBe(100_000);
  expect(policy.iterations).toBeLessThanOrEqual(policy.maxSupportedIterations);
  expect(policy.maxSupportedIterations).toBe(100_000);
});

it.each([100_000, 50_000])('按雜湊內的 %i 次驗證，正確密碼通過、錯誤密碼拒絕', iterations => {
  const hash = pbkdf2Sync('test-password', 'test-salt', iterations, 32, 'sha256').toString('base64');
  const encoded = `pbkdf2_sha256$${iterations}$test-salt$${hash}`;
  expect(verifyPassword('test-password', encoded)).toBe(true);
  expect(verifyPassword('wrong-password', encoded)).toBe(false);
});

it.each([
  '', 'malformed',
  'pbkdf2_sha256$100001$salt$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',
  'pbkdf2_sha256$1000000$salt$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',
  'pbkdf2_sha256$0$salt$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',
  'pbkdf2_sha256$NaN$salt$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=',
])('不支援的雜湊跑一次預設成本模擬驗證後拒絕：%s', encoded => {
  expect(verifyPassword('test-password', encoded)).toBe(false);
  expect(pbkdf2Sync).toHaveBeenCalledTimes(1);
  expect(vi.mocked(pbkdf2Sync).mock.calls[0][2]).toBe(policy.iterations);
});
