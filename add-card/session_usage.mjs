#!/usr/bin/env node
// 会话花费自查：解出 DSH 会话日志（zstd 多帧），统计每轮 cacheRead / 输出 / 工具分布。
//
// 用法（在养成版根目录）：
//   node work\ef27-add-card\session_usage.mjs                 # 最近一个会话
//   node work\ef27-add-card\session_usage.mjs <会话目录>       # 指定会话
//   node work\ef27-add-card\session_usage.mjs "" 20           # 每轮表只打印后 20 轮
//
// 判读：cacheRead ≈ 每步把整段上下文重算一遍的量，涨得快 = 会话太长 / 上下文太重。
// 省钱的招都在 ef27-growth-modding 的「成本纪律」里。

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

function newestSession() {
  const root = path.join(os.homedir(), '.dsh', 'sessions');
  let best = null;
  for (const ws of fs.readdirSync(root)) {
    const wsDir = path.join(root, ws);
    if (!fs.statSync(wsDir).isDirectory()) continue;
    for (const s of fs.readdirSync(wsDir)) {
      const f = path.join(wsDir, s, 'session.v4.jsonl.zstd');
      if (!fs.existsSync(f)) continue;
      const m = fs.statSync(f).mtimeMs;
      if (!best || m > best.m) best = { file: f, m };
    }
  }
  return best && best.file;
}

function loadJsonl(file) {
  const buf = fs.readFileSync(file);
  const MAGIC = Buffer.from([0x28, 0xb5, 0x2f, 0xfd]);
  const offs = [];
  let i = 0;
  for (;;) {
    const idx = buf.indexOf(MAGIC, i);
    if (idx < 0) break;
    offs.push(idx);
    i = idx + 4;
  }
  const chunks = [];
  for (let k = 0; k < offs.length; k++) {
    const end = k + 1 < offs.length ? offs[k + 1] : buf.length;
    try { chunks.push(zlib.zstdDecompressSync(buf.subarray(offs[k], end))); } catch {}
  }
  return Buffer.concat(chunks).toString('utf8').split('\n').filter(Boolean).map((l) => {
    try { return JSON.parse(l); } catch { return null; }
  }).filter(Boolean);
}

const arg = process.argv[2] || '';
const tail = Number(process.argv[3] || 0) || 0;
const file = arg ? path.join(arg, 'session.v4.jsonl.zstd') : newestSession();
if (!file || !fs.existsSync(file)) {
  console.error('找不到会话日志：', file || '(没有会话)');
  process.exit(1);
}
const recs = loadJsonl(file);
const fmt = (n) => (n >= 1e6 ? (n / 1e6).toFixed(2) + 'M' : n >= 1e3 ? (n / 1e3).toFixed(1) + 'k' : String(n ?? 0));

const msgs = recs.filter((r) => r.type === 'assistant/message' && r.data?.usage);
const sum = (f) => msgs.reduce((s, m) => s + (f(m.data.usage) || 0), 0);
console.log(`会话: ${file}`);
console.log(`轮 ${recs.filter((r) => r.type === 'turn/start').length} · 步 ${msgs.length} · ` +
  `input ${fmt(sum((u) => u.inputTokens))} · output ${fmt(sum((u) => u.outputTokens))} · ` +
  `cacheRead ${fmt(sum((u) => u.cacheReadTokens))}`);

const byTurn = new Map();
for (const m of msgs) {
  const t = m.data.turn || 0;
  const cur = byTurn.get(t) || { steps: 0, input: 0, output: 0, cache: 0 };
  cur.steps++;
  cur.input += m.data.usage.inputTokens || 0;
  cur.output += m.data.usage.outputTokens || 0;
  cur.cache += m.data.usage.cacheReadTokens || 0;
  byTurn.set(t, cur);
}
const rows = [...byTurn.entries()].sort((a, b) => a[0] - b[0]);
const shown = tail ? rows.slice(-tail) : rows;
console.log('\n轮   步   cacheRead   output   末步上下文');
for (const [t, v] of shown) {
  console.log(String(t).padStart(5), String(v.steps).padStart(4), fmt(v.cache).padStart(10),
    fmt(v.output).padStart(9), fmt(v.cache / Math.max(1, v.steps)).padStart(11));
}
const totalCache = rows.reduce((s, [, v]) => s + v.cache, 0);
const half = rows.slice(-Math.ceil(rows.length / 3));
console.log(`\n后 1/3 的轮次占 cacheRead ${fmt(half.reduce((s, [, v]) => s + v.cache, 0))} / ${fmt(totalCache)}`);

const counts = new Map();
for (const c of recs.filter((r) => r.type === 'tool/call')) {
  const n = c.data?.name || '?';
  counts.set(n, (counts.get(n) || 0) + 1);
}
console.log('\n工具调用:', [...counts.entries()].sort((a, b) => b[1] - a[1])
  .map(([k, v]) => `${k}×${v}`).join('  '));
