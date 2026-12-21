"""Explicit code-only Lambda rollout with compare-and-swap, smoke tests and rollback."""
import argparse
import json
import re
import subprocess
import time
from scripts.verify_release import verify, origin

DIGEST = re.compile(r"^([0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/[a-z0-9._/-]+)@sha256:[a-f0-9]{64}$")


def aws(*args):
    # Capture output; never print provider payloads or environment configuration.
    process = subprocess.run(["aws", *args, "--no-cli-pager"], capture_output=True,
                             text=True, timeout=240, check=True)
    return process.stdout.strip()


def describe(function, region):
    return json.loads(aws("lambda", "get-function", "--function-name", function, "--region", region,
                          "--query", "{Image:Code.ResolvedImageUri,Revision:Configuration.RevisionId,State:Configuration.State,Update:Configuration.LastUpdateStatus}",
                          "--output", "json"))


def update(function, region, image, revision):
    return aws("lambda", "update-function-code", "--function-name", function, "--region", region,
               "--image-uri", image, "--revision-id", revision, "--query", "RevisionId", "--output", "text")


def wait(function, region):
    aws("lambda", "wait", "function-updated-v2", "--function-name", function, "--region", region)


def smoke(backend, site, ready):
    for attempt in range(3):
        try:
            verify(backend, site, require_ready=ready)
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(5)


def rollout(function, region, candidate, backend, site):
    origin(backend)
    origin(site)
    before = describe(function, region)
    previous = before.get("Image", "")
    old_match, new_match = DIGEST.fullmatch(previous or ""), DIGEST.fullmatch(candidate or "")
    if (not old_match or not new_match or old_match.group(1) != new_match.group(1)
            or before.get("State") != "Active" or before.get("Update") != "Successful"
            or not before.get("Revision")):
        raise RuntimeError("Unsafe or unstable previous release")
    smoke(backend, site, False)
    if previous == candidate:
        smoke(backend, site, True)
        return True
    # A request with an uncertain outcome is not automatically overwritten.
    revision = update(function, region, candidate, before["Revision"])
    if not revision or revision == "None":
        raise RuntimeError("Unconfirmed candidate revision; inspect manually")
    try:
        wait(function, region)
        current = describe(function, region)
        if current.get("Image") != candidate or current.get("Revision") != revision:
            raise RuntimeError("Candidate revision mismatch")
        smoke(backend, site, True)
        print("Candidate release verified", flush=True)
        return True
    except Exception:
        # Only roll back the exact revision this invocation installed. Never
        # overwrite another operator's subsequent code/configuration update.
        current = describe(function, region)
        if current.get("Image") != candidate or current.get("Revision") != revision:
            raise RuntimeError("Deployment failed; revision changed or uncertain. Manual review required")
        rollback_revision = update(function, region, previous, revision)
        wait(function, region)
        restored = describe(function, region)
        if restored.get("Image") != previous or restored.get("Revision") != rollback_revision:
            raise RuntimeError("Rollback verification failed")
        smoke(backend, site, False)
        print("Candidate failed; previous code restored and verified. DB migration was not reversed.", flush=True)
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--function", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--backend", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--approved", action="store_true", required=True)
    args = parser.parse_args()
    try:
        return 0 if rollout(args.function, args.region, args.image, args.backend, args.site) else 1
    except Exception as exc:
        print("Deployment stopped; inspect the Lambda revision and image:", type(exc).__name__, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
