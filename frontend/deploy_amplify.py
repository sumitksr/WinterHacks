"""Build the site and publish it to AWS Amplify Hosting (manual deploy, no Git needed).

    python frontend/deploy_amplify.py

Needs the AWS CLI signed in (aws login). The API URL comes from frontend/.env.production.
"""

import json
import subprocess
import time
import urllib.request
import zipfile
from pathlib import Path

APP_ID = "d1ktoaydr19g9v"
BRANCH = "main"
REGION = "ap-south-1"
HERE = Path(__file__).resolve().parent


def aws(*args):
    out = subprocess.run(["aws", "amplify", *args, "--app-id", APP_ID, "--branch-name", BRANCH,
                          "--region", REGION, "--output", "json"],
                         check=True, capture_output=True, text=True, shell=True).stdout
    return json.loads(out)


subprocess.run("npm run build", cwd=HERE, check=True, shell=True)

zip_path = HERE / "dist.zip"
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for f in (HERE / "dist").rglob("*"):
        if f.is_file():
            z.write(f, f.relative_to(HERE / "dist").as_posix())  # forward slashes, or assets 404

dep = aws("create-deployment")
req = urllib.request.Request(dep["zipUploadUrl"], data=zip_path.read_bytes(), method="PUT",
                             headers={"Content-Type": "application/zip"})
urllib.request.urlopen(req).close()
aws("start-deployment", "--job-id", dep["jobId"])

for _ in range(30):
    status = aws("get-job", "--job-id", dep["jobId"])["job"]["summary"]["status"]
    if status in ("SUCCEED", "FAILED", "CANCELLED"):
        break
    time.sleep(5)
zip_path.unlink()
print(f"{status}: https://{BRANCH}.{APP_ID}.amplifyapp.com")
