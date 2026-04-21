import http from 'k6/http';
import {check, sleep} from 'k6';
import {Trend} from 'k6/metrics';

// Tùy chỉnh từ ENV hoặc hardcode
const BASE_URL = __ENV.BASE_URL || 'https://dev-user.glow-ewallet.com';
const TOKEN = __ENV.AUTH_TOKEN || 'Bearer 19987|tu4YNlUz3RDf0qe8RX11lZCYRL6S8Nzdo6A53D83';

// Metric custom
let responseTime = new Trend('response_time');

export const options = {
    scenarios: {
        soak_test: {
            executor: 'constant-arrival-rate', // giữ RPS ổn định
            rate: 100, // 100 request/giây
            timeUnit: '1s',
            duration: '30m', // chạy 30 phút
            preAllocatedVUs: 50, // số lượng VU tối thiểu
            maxVUs: 200, // tối đa khi cần tăng
        },
    },
    thresholds: {
        http_req_duration: ['p(95)<500'], // 95% req dưới 500ms
        http_req_failed: ['rate<0.01'],   // <1% lỗi
    },
};

export default function () {
    const res = http.get('https://dev-api.glow-ewallet.com/api/deposits/fiat', {
        headers: {
            Authorization: TOKEN,
            'Content-Type': 'application/json',
        },
    });


    check(res, {
        'status 200': (r) => r.status === 200,
    });

    responseTime.add(res.timings.duration);
    sleep(0.1); // giữ nhịp ổn định
}