
import time
import statistics
import requests

BASE_URL = "https://documind-1-7rm6.onrender.com"
ENDPOINTS = ["/", "/health", "/stats"]

WARMUP_REQUESTS = 5
TOTAL_REQUESTS = 50
TIMEOUT = 60


def benchmark_endpoint(endpoint):
    url = BASE_URL + endpoint
    timings = []
    errors = 0

    print(f"\nTesting: {endpoint}")

    with requests.Session() as session:

        # Warm-up using persistent connection
        for _ in range(WARMUP_REQUESTS):
            try:
                response = session.get(url, timeout=TIMEOUT)
                response.raise_for_status()
            except requests.RequestException as error:
                print(f"Warm-up warning: {error}")

        # Measured requests
        start_total = time.perf_counter()

        for i in range(TOTAL_REQUESTS):
            start = time.perf_counter()

            try:
                response = session.get(url, timeout=TIMEOUT)
                elapsed = (time.perf_counter() - start) * 1000

                if response.status_code == 200:
                    timings.append(elapsed)
                else:
                    errors += 1

            except requests.RequestException as error:
                errors += 1
                print(f"Request error: {error}")

            print(f"Request {i + 1}/{TOTAL_REQUESTS} completed")

        total_time = time.perf_counter() - start_total

    if not timings:
        print("No successful requests.")
        return

    sorted_timings = sorted(timings)
    p95_index = min(
        len(sorted_timings) - 1,
        int(0.95 * len(sorted_timings))
    )

    print(f"\nResults for {endpoint}")
    print("-" * 40)
    print(f"Successful requests : {len(timings)}")
    print(f"Failed requests     : {errors}")
    print(f"Error rate          : {errors / TOTAL_REQUESTS * 100:.2f}%")
    print(f"Average latency     : {statistics.mean(timings):.2f} ms")
    print(f"P50 latency         : {statistics.median(timings):.2f} ms")
    print(f"P95 latency         : {sorted_timings[p95_index]:.2f} ms")
    print(f"Minimum latency     : {min(timings):.2f} ms")
    print(f"Maximum latency     : {max(timings):.2f} ms")
    print(f"Throughput          : {len(timings) / total_time:.2f} req/sec")


if __name__ == "__main__":
    print("DocuMind Singapore DB - Session Benchmark")
    print("=" * 45)

    for endpoint in ENDPOINTS:
        benchmark_endpoint(endpoint)

    print("\nBenchmark completed.")
