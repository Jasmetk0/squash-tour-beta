"""Report real HTTP response transfer and decoding, keeping both original gates."""
import json
import sys
import time
from urllib.request import Request, urlopen
from unittest.mock import patch

from tools import gen2_fax_boundary as boundary


def measure(url, expected, *, timeout):
    request = Request(url, headers={"Content-Type": "application/json"})
    start = time.perf_counter()
    with urlopen(request, timeout=timeout) as response:
        headers = time.perf_counter()
        assert response.status == expected
        data = response.read()
    end = time.perf_counter()
    result = json.loads(data)
    metrics.append(dict(headers=headers - start, transfer=end - headers,
                        decode=time.perf_counter() - end, bytes=len(data)))
    return result


if __name__ == "__main__":
    week = int(sys.argv[1])
    metrics = []
    with patch.object(boundary, "request", measure):
        boundary.checkpoint(week)
    assert len(metrics) == 2
    print("PHASE4_WIRE", week, json.dumps(metrics))
    (boundary.ROOT / f"wire-{week:02}.json").write_text(json.dumps(metrics, indent=2))
