import time
import requests

URL = "https://documind-api-new.onrender.com/health"

print("DocuMind First Response Time Measurement")
start = time.perf_counter()

try:
    response = requests.get(URL, timeout=180)
    elapsed = (time.perf_counter() - start) * 1000

    print("HTTP Status:", response.status_code)
    print(f"Response Time: {elapsed:.2f} ms")
    print("Response:", response.text)

except requests.RequestException as error:
    elapsed = (time.perf_counter() - start) * 1000
    print("Error:", error)
    print(f"Elapsed Time: {elapsed:.2f} ms")