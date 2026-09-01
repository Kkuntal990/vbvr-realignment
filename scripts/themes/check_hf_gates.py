"""Check every HF repo the Cosmos pipeline might pull, by FETCHING A FILE.

The API metadata endpoint returns 200 for gated repos, so it cannot be used to decide
access -- measured on Cosmos-Predict2.5-2B (metadata 200, file 403). Only a real file
request tells the truth, which is what this does.
"""

import base64
import json
import subprocess
import urllib.error
import urllib.request

REPOS = [
    "nvidia/Cosmos-Transfer2.5-2B",
    "nvidia/Cosmos-Predict2.5-2B",
    "nvidia/Cosmos-Guardrail1",
    "nvidia/Cosmos-Reason1-7B",
    "google-t5/t5-11b",
    "meta-llama/Llama-Guard-3-8B",
    "Efficient-Large-Model/Sana_1600M_1024px_diffusers",
]

raw = subprocess.run(
    [
        "kubectl",
        "get",
        "secret",
        "hf-token",
        "-n",
        "svcl-self-improve",
        "-o",
        "jsonpath={.data.token}",
    ],
    capture_output=True,
    text=True,
).stdout
token = base64.b64decode(raw).decode().strip()


def probe(repo: str) -> str:
    """Return the access verdict for one repo, judged on a real file fetch."""
    meta_url = f"https://huggingface.co/api/models/{repo}"
    request = urllib.request.Request(meta_url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            meta = json.loads(response.read())
    except urllib.error.HTTPError as error:
        return f"MISSING ({error.code})"
    gated = meta.get("gated")
    files = [s["rfilename"] for s in meta.get("siblings", [])]
    if not files:
        return f"no files listed (gated={gated})"
    # NOT the README: HuggingFace serves a gated repo's model card PUBLICLY, so probing
    # it returns 200 on a repo whose weights are 403. Measured -- this exact bug reported
    # Cosmos-Predict2.5-2B as accessible while the job got 403 on .gitattributes.
    ignore = {"README.md", "LICENSE", "LICENSE.md", "NOTICE"}
    gated_files = [f for f in files if f not in ignore]
    small = next(
        (f for f in gated_files if f.endswith((".json", ".txt", ".gitattributes"))),
        gated_files[0] if gated_files else files[0],
    )
    file_url = f"https://huggingface.co/{repo}/resolve/main/{small}"
    request = urllib.request.Request(
        file_url, headers={"Authorization": f"Bearer {token}", "Range": "bytes=0-1"}
    )
    try:
        with urllib.request.urlopen(request, timeout=20):
            return f"OK          (gated={gated})"
    except urllib.error.HTTPError as error:
        if error.code == 403:
            return f"*** BLOCKED *** accept at https://huggingface.co/{repo}"
        return f"error {error.code} (gated={gated})"


for repo in REPOS:
    print(f"{repo:52s} {probe(repo)}")
