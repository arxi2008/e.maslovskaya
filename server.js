/**
 * Мини-сервер для сайта Елены Масловской.
 *  • отдаёт статику из папки проекта (index.html, css, js, images, assets);
 *  • POST /api/lead — принимает заявку из плавающего окна и пересылает её в Telegram;
 *  • GET  /api/health — проверка живости.
 *
 * Запуск:  node server.js
 * Настройки берутся из переменных окружения (см. .env.example) или из файла .env рядом.
 * Зависимостей нет — только встроенный Node 18+.
 */
'use strict';

const http = require('node:http');
const fs = require('node:fs');
const fsp = require('node:fs/promises');
const path = require('node:path');
const { URL } = require('node:url');
const zlib = require('node:zlib');

const ROOT = __dirname;

/* ---------- .env без зависимостей ---------- */
function loadEnv() {
  const file = path.join(ROOT, '.env');
  if (!fs.existsSync(file)) return;
  for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eq = trimmed.indexOf('=');
    if (eq === -1) continue;
    const key = trimmed.slice(0, eq).trim();
    let value = trimmed.slice(eq + 1).trim();
    if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
      value = value.slice(1, -1);
    }
    if (!(key in process.env)) process.env[key] = value;
  }
}
loadEnv();

const PORT = Number(process.env.PORT || 3000);
const HOST = process.env.HOST || '0.0.0.0';
const TG_TOKEN = process.env.TELEGRAM_BOT_TOKEN || '';
const TG_CHAT = process.env.TELEGRAM_OWNER_CHAT_ID || '';
const TG_GROUP = process.env.TELEGRAM_GROUP_CHAT_ID || '';
const LEADS_FILE = path.join(ROOT, process.env.LEADS_FILE || 'leads.jsonl');

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.webmanifest': 'application/manifest+json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.avif': 'image/avif',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
  '.txt': 'text/plain; charset=utf-8',
  '.xml': 'application/xml; charset=utf-8'
};

const SECURITY_HEADERS = {
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'X-Frame-Options': 'SAMEORIGIN',
  'Permissions-Policy': 'geolocation=(), microphone=(), camera=()'
};

/* ---------- helpers ---------- */
const clean = (value, max) => String(value == null ? '' : value).replace(/[\u0000-\u001F\u007F]/g, ' ').trim().slice(0, max);

function json(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body),
    'Cache-Control': 'no-store',
    ...SECURITY_HEADERS
  });
  res.end(body);
}

function readBody(req, limit) {
  return new Promise((resolve, reject) => {
    let size = 0;
    const chunks = [];
    req.on('data', (chunk) => {
      size += chunk.length;
      if (size > limit) {
        reject(new Error('payload too large'));
        req.destroy();
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => resolve(Buffer.concat(chunks).toString('utf8')));
    req.on('error', reject);
  });
}

async function sendTelegram(chatId, text) {
  if (!TG_TOKEN || !chatId) return false;
  try {
    const response = await fetch('https://api.telegram.org/bot' + TG_TOKEN + '/sendMessage', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chat_id: chatId,
        text,
        parse_mode: 'HTML',
        disable_web_page_preview: true
      }),
      signal: AbortSignal.timeout(8000)
    });
    return response.ok;
  } catch (error) {
    console.error('[lead] Telegram error:', error.message);
    return false;
  }
}

const escapeHtml = (s) => s.replace(/[&<>"]/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));

function formatLead(lead, ua) {
  const lines = [
    '<b>Новая заявка с сайта</b>',
    '',
    '<b>Имя:</b> ' + escapeHtml(lead.name),
    '<b>Telegram:</b> ' + escapeHtml(lead.telegram)
  ];
  if (lead.topic) lines.push('<b>Тема:</b> ' + escapeHtml(lead.topic));
  lines.push('<b>Задача:</b> ' + escapeHtml(lead.task));
  if (lead.extra) lines.push('<b>Другие способы связи:</b> ' + escapeHtml(lead.extra));
  lines.push('', '<i>' + new Date().toLocaleString('ru-RU', { timeZone: 'Europe/Minsk' }) + ' (Минск)</i>');
  if (ua) lines.push('<i>' + escapeHtml(ua.slice(0, 120)) + '</i>');
  return lines.join('\n');
}

/* ---------- сжатие: считаем brotli/gzip один раз и кэшируем в памяти ---------- */
const COMPRESSIBLE = /\.(html|css|js|json|webmanifest|svg|txt|xml)$/;
const compressed = new Map();
const MAX_CACHE_ENTRIES = 60;

function compressBuffer(buffer, ext) {
  const key = ext + ':' + buffer.length + ':' + require('node:crypto').createHash('sha1').update(buffer).digest('hex').slice(0, 12);
  const hit = compressed.get(key);
  if (hit) return hit;
  const br = zlib.brotliCompressSync(buffer, {
    params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11, [zlib.constants.BROTLI_PARAM_SIZE_HINT]: buffer.length }
  });
  const gz = zlib.gzipSync(buffer, { level: 9 });
  const entry = { br, gz };
  if (compressed.size >= MAX_CACHE_ENTRIES) compressed.clear();
  compressed.set(key, entry);
  return entry;
}

function pickEncoding(req) {
  const accept = String(req.headers['accept-encoding'] || '');
  if (/\bbr\b/.test(accept)) return 'br';
  if (/\bgzip\b/.test(accept)) return 'gz';
  return null;
}

/* ---------- статика ---------- */
async function serveStatic(req, res, pathname) {
  let relative = decodeURIComponent(pathname);
  if (relative.endsWith('/')) relative += 'index.html';
  const filePath = path.join(ROOT, path.normalize(relative).replace(/^(\.\.[/\\])+/, ''));
  if (!filePath.startsWith(ROOT)) return notFound(res);

  let stat;
  try {
    stat = await fsp.stat(filePath);
  } catch {
    return notFound(res);
  }
  if (stat.isDirectory()) return serveStatic(req, res, pathname.replace(/\/?$/, '/'));

  const ext = path.extname(filePath).toLowerCase();
  const isAsset = /\.(webp|jpg|jpeg|png|svg|woff2|ico|avif)$/.test(ext);
  const cache = isAsset ? 'public, max-age=31536000, immutable' : 'public, max-age=600, must-revalidate';

  const headers = {
    'Content-Type': MIME[ext] || 'application/octet-stream',
    'Cache-Control': cache,
    'Last-Modified': stat.mtime.toUTCString(),
    Vary: 'Accept-Encoding',
    ...SECURITY_HEADERS
  };

  // Текстовые файлы отдаём сжатыми — это главный резерв скорости на медленной сети
  const encoding = COMPRESSIBLE.test(ext) && stat.size < 3 * 1024 * 1024 ? pickEncoding(req) : null;

  if (encoding) {
    const buffer = await fsp.readFile(filePath);
    const entry = compressBuffer(buffer, ext);
    const body = encoding === 'br' ? entry.br : entry.gz;
    headers['Content-Encoding'] = encoding;
    headers['Content-Length'] = body.length;
    res.writeHead(200, headers);
    if (req.method === 'HEAD') return res.end();
    return res.end(body);
  }

  headers['Content-Length'] = stat.size;
  res.writeHead(200, headers);
  if (req.method === 'HEAD') return res.end();
  fs.createReadStream(filePath).pipe(res);
}

async function notFound(res) {
  try {
    const body = await fsp.readFile(path.join(ROOT, '404.html'));
    res.writeHead(404, { 'Content-Type': 'text/html; charset=utf-8', 'Content-Length': body.length, ...SECURITY_HEADERS });
    res.end(body);
  } catch {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8', ...SECURITY_HEADERS });
    res.end('404');
  }
}

/* ---------- API ---------- */
async function handleLead(req, res) {
  let raw;
  try {
    raw = await readBody(req, 16 * 1024);
  } catch {
    return json(res, 413, { ok: false, error: 'too_large' });
  }

  let data;
  try {
    data = JSON.parse(raw || '{}');
  } catch {
    return json(res, 400, { ok: false, error: 'bad_json' });
  }

  // антиспам: слишком быстрая отправка или скрытое поле-приманка
  if (data.honey) return json(res, 200, { ok: true, delivered: false });

  const lead = {
    name: clean(data.name, 60),
    telegram: clean(data.telegram, 64),
    task: clean(data.task, 1200),
    extra: clean(data.extra, 120),
    topic: clean(data.topic, 60),
    page: clean(data.page, 300),
    receivedAt: new Date().toISOString(),
    ip: (req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').toString().split(',')[0].trim()
  };

  if (lead.name.length < 2 || lead.task.length < 5 || !/^@?[a-zA-Z0-9_]{4,33}$/.test(lead.telegram)) {
    return json(res, 422, { ok: false, error: 'validation' });
  }

  // всегда сохраняем локально — заявка не должна потеряться
  try {
    await fsp.appendFile(LEADS_FILE, JSON.stringify(lead) + '\n', 'utf8');
  } catch (error) {
    console.error('[lead] cannot write leads file:', error.message);
  }

  const ua = req.headers['user-agent'] || '';
  const text = formatLead(lead, ua);
  const results = await Promise.all([sendTelegram(TG_CHAT, text), TG_GROUP ? sendTelegram(TG_GROUP, text) : Promise.resolve(false)]);
  const delivered = results.some(Boolean);

  console.log('[lead]', lead.name, lead.telegram, delivered ? '(в Telegram)' : '(только файл)');
  return json(res, 200, { ok: true, delivered });
}

/* ---------- сервер ---------- */
const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://' + (req.headers.host || 'localhost'));
  const pathname = url.pathname;

  if (req.method === 'OPTIONS') {
    res.writeHead(204, { Allow: 'GET, HEAD, POST, OPTIONS', ...SECURITY_HEADERS });
    return res.end();
  }

  try {
    if (pathname === '/api/lead') {
      if (req.method !== 'POST') return json(res, 405, { ok: false, error: 'method' });
      return await handleLead(req, res);
    }
    if (pathname === '/api/health') {
      return json(res, 200, { ok: true, telegram: Boolean(TG_TOKEN && TG_CHAT), uptime: Math.round(process.uptime()) });
    }
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      return json(res, 405, { ok: false, error: 'method' });
    }
    if (pathname === '/') return serveStatic(req, res, '/index.html');
    return await serveStatic(req, res, pathname);
  } catch (error) {
    console.error('[server]', error);
    if (!res.headersSent) json(res, 500, { ok: false, error: 'server' });
    else res.end();
  }
});

server.listen(PORT, HOST, () => {
  console.log('\n  Сайт Елены Масловской запущен');
  console.log('  → http://localhost:' + PORT);
  console.log('  Telegram-заявки: ' + (TG_TOKEN && TG_CHAT ? 'включены' : 'выключены (добавьте TELEGRAM_BOT_TOKEN и TELEGRAM_OWNER_CHAT_ID)'));
  console.log('  Заявки сохраняются в ' + path.basename(LEADS_FILE) + '\n');
});
