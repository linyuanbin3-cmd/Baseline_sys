import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app


app = create_app()

valid_urls = [
    "/home",
    "/maintain",
    "/chemical/",
    "/machine/baseline",
    "/baseline/offline-inline/az6112",
    "/baseline/mla150/cd",
    "/baseline/mla150/intensity",
    "/baseline/mla150/overlay",
    "/baseline/mla150/focus",
    "/baseline/dwl66-1/cd",
    "/baseline/dwl66-1/intensity",
    "/baseline/dwl66-1/overlay-points",
    "/baseline/dwl66-1/overlay-range",
    "/baseline/dwl66-1/focus",
    "/baseline/dwl66-2/cd",
    "/baseline/dwl66-2/intensity",
    "/baseline/dwl66-2/overlay-points",
    "/baseline/dwl66-2/overlay-range",
    "/baseline/dwl66-2/focus",
    "/baseline/duv/focus",
    "/baseline/duv/intensity",
    "/baseline/duv/intensity-uni",
    "/baseline/particle-size/default",
    "/baseline/ma8/default",
    "/baseline/la200/default",
    "/baseline/ellipsometer/default",
]

redirect_urls = [
    "/baseline/mla150/default",
    "/baseline/dwl66-1/default",
    "/baseline/dwl66-2/default",
    "/baseline/duv/default",
]

results = []
with app.test_client() as c:
    for url in valid_urls:
        rv = c.get(url)
        results.append((url, rv.status_code, "valid"))

    for url in redirect_urls:
        rv = c.get(url)
        results.append((url, rv.status_code, "redirect"))

for result in results:
    print(result)

if any(kind == "valid" and status != 200 for _, status, kind in results):
    sys.exit(2)

if any(kind == "redirect" and status not in (301, 302, 303, 307, 308) for _, status, kind in results):
    sys.exit(4)
