# DocuMind Performance Benchmarks

## Automated Tests
- Tests Passed: 128
- Backend Test Coverage: 82%
- Ruff: All checks passed

## API Performance Benchmark

- Base URL: https://documind-api-new.onrender.com
- Endpoints: /, /health, /stats
- Requests per endpoint: 50
- Total measured requests: 150
- Successful requests (second run): 150/150
- Error rate (second run): 0%

### P95 Latency (Second Run)
- Root (/): 151.82 ms
- Health (/health): 388.71 ms
- Stats (/stats): 139.58 ms

### Average Latency (Second Run)
- Root (/): 130.83 ms
- Health (/health): 152.18 ms
- Stats (/stats): 114.07 ms

Note: Requests were sent sequentially using a persistent
HTTP session. This is an API response-time benchmark,
not a concurrent load test or isolated database benchmark.

## First-Response Measurements

- Measurement 1: 4547.65 ms
- Measurement 2: 882.68 ms
- HTTP Status: 200
- Database Status: Connected

Note: These are observed first-response timings.
Neither measurement independently confirms a Render
cold start.