import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend } from 'k6/metrics';
import { uuidv4 } from 'https://jslib.k6.io/k6-utils/1.2.0/index.js';

// ---------- CONFIG ----------
const ENDPOINT = __ENV.ENDPOINT || 'https://dev-api.glow-ewallet.com/api/deposits/fiat';
const TOKEN = __ENV.AUTH_TOKEN || '19968|EEvC1YUYE8USXYn9zEwP8GKwDPcvm0X78thbehkk';
const ORIGIN = __ENV.ORIGIN || 'https://dev-user.glow-ewallet.com/';
const RPS_TARGET = __ENV.RPS ? parseInt(__ENV.RPS) : 500; // khi dùng arrival-rate
const DURATION = __ENV.DURATION || '30s'; // ví dụ '30s' hoặc '10m'
const PAYLOAD_TEMPLATE = {
  "is_include_fee": false,
  "bank_type": "LOCAL",
  "currency": "USD",
  "amount": 2,
  "payment": "BANK_TRANSFER",
  "data_fee": {
    "currency": "USD",
    "minimum": "12",
    "percent": "2",
    "fixed_fee": "1",
    "method_active": "FIXED_FEE"
  }
};
// ---------- METRICS ----------
const reqTrend = new Trend('req_duration_ms');

// ---------- k6 OPTIONS ----------
export let options = {
  // Example: spike using constant-arrival-rate
  // Use this mode to control RPS precisely
  scenarios: {
    spike: {
      executor: 'constant-arrival-rate',
      rate: RPS_TARGET,         // iterations per second (RPS)
      timeUnit: '1s',
      duration: DURATION,
      preAllocatedVUs: 200,    // tune: number of VUs to pre-allocate
      maxVUs: 2000,
    }
  },
  thresholds: {
    // fail test if > 5% requests are errors
    'http_req_failed': ['rate<0.05'],
    // warn if p95 latency > 2000ms
    'http_req_duration': ['p(95)<2000'],
  },
  // Increase timeout for slower envs if needed
  noConnectionReuse: false,
};

// ---------- HELPERS ----------
function buildPayload() {
  // clone template then add randomness / idempotency if needed
  const p = JSON.parse(JSON.stringify(PAYLOAD_TEMPLATE));
  // optionally randomize amount slightly to avoid dedupe
  // p.amount = 1 + Math.floor(Math.random() * 3);
  p.client_request_id = uuidv4(); // idempotency/dedup key
  return p;
}

// ---------- TEST ----------
export default function () {
  const headers = {
    'Authorization': 'Bearer ' + TOKEN,
    'Content-Type': 'application/json',
    'Origin': ORIGIN,
    // add X-Request-ID to correlate on server logs
    'X-Request-ID': uuidv4(),
  };

  const payload = JSON.stringify(buildPayload());
  const res = http.post(ENDPOINT, payload, { headers: headers, timeout: '60s' });

  reqTrend.add(res.timings.duration);

  // basic checks - adjust based on actual success response
  const result = check(res, {
    'status is 2xx': (r) => r.status >= 200 && r.status < 300,
    'body success true': (r) => {
      try {
        const j = r.json();
        return j && j.success === true;
      } catch (e) {
        return false;
      }
    }
  });

  // If server is overloaded, log a short sleep to avoid hot loops
  if (!result) {
    // optional short backoff for this virtual user
    sleep(0.01);
  }
}
