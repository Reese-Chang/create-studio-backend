import type { Env } from './types';

/** 與內容更新一起寫入的快取更新工作；確保服務短暫故障時不會遺失通知。 */
export function revalidationJob(env: Env, tags: string[]): D1PreparedStatement {
  return env.DB.prepare('INSERT INTO revalidation_jobs (id, tags, created_at) VALUES (?, ?, ?)')
    .bind(crypto.randomUUID(), JSON.stringify(tags), new Date().toISOString());
}

/** 通知 Next.js 清除快取；失敗保留工作，由排程重試。 */
export async function flushRevalidation(env: Env): Promise<void> {
  if (!env.NEXT_REVALIDATE_URL || !env.REVALIDATE_SECRET) return;
  const jobs = await env.DB.prepare('SELECT id, tags FROM revalidation_jobs ORDER BY created_at LIMIT 25')
    .all<{ id: string; tags: string }>();
  if (!jobs.results.length) return;
  const tags = [...new Set(jobs.results.flatMap(job => JSON.parse(job.tags) as string[]))];
  try {
    const response = await fetch(env.NEXT_REVALIDATE_URL, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Revalidate-Secret': env.REVALIDATE_SECRET,
        Authorization: `Bearer ${env.REVALIDATE_SECRET}` },
      body: JSON.stringify({ tags }), signal: AbortSignal.timeout(5000),
    });
    await response.body?.cancel();
    if (!response.ok) throw new Error('Revalidation failed');
    await env.DB.batch(jobs.results.map(job => env.DB.prepare('DELETE FROM revalidation_jobs WHERE id = ?').bind(job.id)));
  } catch {
    console.warn('Next.js 快取更新失敗，已保留工作供重試');
    await env.DB.batch(jobs.results.map(job => env.DB.prepare('UPDATE revalidation_jobs SET attempts = attempts + 1 WHERE id = ?').bind(job.id)));
  }
}

/** 每五分鐘補送快取通知，並清除過期的登入與限流紀錄。 */
export async function scheduledMaintenance(env: Env): Promise<void> {
  await flushRevalidation(env);
  await env.DB.batch([
    env.DB.prepare('DELETE FROM login_attempts WHERE expires_at < ?').bind(Date.now()),
    env.DB.prepare('DELETE FROM admin_sessions WHERE expires_at < ? OR revoked_at IS NOT NULL').bind(new Date().toISOString()),
  ]);
}
