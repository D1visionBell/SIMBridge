import http from 'node:http';
import http2 from 'node:http2';
import fs from 'node:fs';
import crypto from 'node:crypto';

const required = ['SIMBRIDGE_API_KEY', 'APNS_KEY_ID', 'APNS_TEAM_ID', 'APNS_BUNDLE_ID', 'APNS_PRIVATE_KEY_PATH'];
for (const key of required) if (!process.env[key]) throw new Error(`Missing environment variable: ${key}`);
const apiKey = process.env.SIMBRIDGE_API_KEY;
const keyId = process.env.APNS_KEY_ID;
const teamId = process.env.APNS_TEAM_ID;
const bundleId = process.env.APNS_BUNDLE_ID;
const privateKey = fs.readFileSync(process.env.APNS_PRIVATE_KEY_PATH, 'utf8');
const environment = (process.env.APNS_ENVIRONMENT || 'sandbox').toLowerCase();
if (!['sandbox', 'production'].includes(environment)) throw new Error('APNS_ENVIRONMENT must be sandbox or production');
const apnsOrigin = environment === 'production' ? 'https://api.push.apple.com' : 'https://api.sandbox.push.apple.com';
const port = Number(process.env.PORT || 8787);
let cachedJwt = '';
let jwtCreatedAt = 0;

function b64url(value) { return Buffer.from(value).toString('base64').replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_'); }
function providerJwt() {
  const now = Math.floor(Date.now() / 1000);
  if (cachedJwt && now - jwtCreatedAt < 45 * 60) return cachedJwt;
  const header = b64url(JSON.stringify({ alg: 'ES256', kid: keyId }));
  const claims = b64url(JSON.stringify({ iss: teamId, iat: now }));
  const signingInput = `${header}.${claims}`;
  const signature = crypto.sign('sha256', Buffer.from(signingInput), { key: privateKey, dsaEncoding: 'ieee-p1363' });
  cachedJwt = `${signingInput}.${b64url(signature)}`;
  jwtCreatedAt = now;
  return cachedJwt;
}
function sendApns(deviceToken, title, body) {
  return new Promise((resolve, reject) => {
    const client = http2.connect(apnsOrigin);
    client.on('error', reject);
    const req = client.request({
      ':method': 'POST',
      ':path': `/3/device/${deviceToken}`,
      authorization: `bearer ${providerJwt()}`,
      'apns-topic': bundleId,
      'apns-push-type': 'alert',
      'apns-priority': '10',
      'content-type': 'application/json'
    });
    let responseBody = '';
    let status = 0;
    req.on('response', headers => { status = Number(headers[':status'] || 0); });
    req.setEncoding('utf8');
    req.on('data', chunk => { responseBody += chunk; });
    req.on('end', () => { client.close(); if (status >= 200 && status < 300) resolve({ status }); else reject(new Error(`APNs ${status}: ${responseBody}`)); });
    req.on('error', error => { client.close(); reject(error); });
    req.end(JSON.stringify({ aps: { alert: { title, body }, sound: 'default' } }));
  });
}
const server = http.createServer(async (req, res) => {
  res.setHeader('content-type', 'application/json; charset=utf-8');
  if (req.method === 'GET' && req.url === '/health') { res.writeHead(200); return res.end(JSON.stringify({ ok: true, environment })); }
  if (req.method !== 'POST' || req.url !== '/v1/notify') { res.writeHead(404); return res.end(JSON.stringify({ error: 'not_found' })); }
  const auth = req.headers.authorization || '';
  const supplied = auth.startsWith('Bearer ') ? auth.slice(7) : '';
  const a = Buffer.from(supplied); const b = Buffer.from(apiKey);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) { res.writeHead(401); return res.end(JSON.stringify({ error: 'unauthorized' })); }
  let raw = '';
  for await (const chunk of req) { raw += chunk; if (raw.length > 16_384) { res.writeHead(413); return res.end(JSON.stringify({ error: 'payload_too_large' })); } }
  try {
    const payload = JSON.parse(raw);
    const token = String(payload.deviceToken || '').toLowerCase();
    if (!/^[0-9a-f]{64,256}$/.test(token)) throw new Error('invalid_device_token');
    const title = String(payload.title || 'SIMBridge').slice(0, 80);
    const body = String(payload.body || 'پیام جدید').slice(0, 180);
    const result = await sendApns(token, title, body);
    res.writeHead(200); res.end(JSON.stringify({ ok: true, apnsStatus: result.status }));
  } catch (error) {
    console.error('APNS_SEND_FAILED', error.message);
    res.writeHead(502); res.end(JSON.stringify({ error: 'apns_delivery_failed', detail: error.message.slice(0, 300) }));
  }
});
server.listen(port, '0.0.0.0', () => console.log(`SIMBridge APNs Provider listening on :${port}; environment=${environment}; bundle=${bundleId}`));
