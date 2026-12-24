"""Explicit code-only Lambda rollout with compare-and-swap, smoke tests and rollback."""
import argparse
import json
import re
import subprocess
import time
from scripts.verify_release import verify, origin

DIGEST = re.compile(r"^([0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/[a-z0-9._/-]+)@sha256:[a-f0-9]{64}$")


class DeploymentStopped(RuntimeError):
    """Only fixed, non-sensitive diagnostic messages belong in this exception."""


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


def stable(state, image):
    return (state.get("Image") == image and state.get("State") == "Active"
            and state.get("Update") == "Successful" and bool(state.get("Revision"))
            and state.get("Revision") != "None")


def unchanged(function, region, observed):
    final = describe(function, region)
    if not stable(final, observed["Image"]) or final.get("Revision") != observed["Revision"]:
        raise DeploymentStopped("Lambda changed during health verification. Manual review required.")


def verify_existing(function, region, observed, backend, site):
    # This proves the desired live state, not ownership of a revision. Never
    # use an observed (rather than returned) revision to authorize rollback.
    try:
        smoke(backend, site, True)
        unchanged(function, region, observed)
    except Exception:
        raise DeploymentStopped("Read-only candidate verification failed. Manual review required; no rollback attempted.") from None


def rollout(function, region, candidate, backend, site):
    origin(backend)
    origin(site)
    before = describe(function, region)
    previous = before.get("Image", "")
    old_match, new_match = DIGEST.fullmatch(previous or ""), DIGEST.fullmatch(candidate or "")
    if (not old_match or not new_match or old_match.group(1) != new_match.group(1)
            or not stable(before, previous)):
        raise DeploymentStopped("Unsafe or unstable previous release")
    print("Verifying previous release", flush=True)
    smoke(backend, site, False)
    if previous == candidate:
        verify_existing(function, region, before, backend, site)
        print("Candidate already active and verified; no update performed", flush=True)
        return True
    # A request with an uncertain outcome is not automatically overwritten.
    print("Submitting candidate code update with revision precondition", flush=True)
    revision = update(function, region, candidate, before["Revision"])
    if not revision or revision == "None":
        raise DeploymentStopped("Unconfirmed candidate revision; inspect manually")
    # An unchanged response revision does not establish a new revision owned
    # by this invocation either, even if the desired digest becomes active.
    owns_revision = revision != before["Revision"]
    try:
        print("Waiting for Lambda update to complete", flush=True)
        wait(function, region)
        current = describe(function, region)
        if not owns_revision or current.get("Image") != candidate or current.get("Revision") != revision:
            owns_revision = False
            if not stable(current, candidate):
                raise DeploymentStopped("Candidate image or state mismatch. Manual review required; no rollback attempted.")
            print("Candidate digest active but revision ownership uncertain; verifying read-only, rollback disabled", flush=True)
            verify_existing(function, region, current, backend, site)
            print("Desired candidate verified at stable observed revision; update ownership unconfirmed", flush=True)
            return True
        if not stable(current, candidate):
            raise DeploymentStopped("Candidate update did not reach a successful active state")
        print("Verifying candidate readiness", flush=True)
        smoke(backend, site, True)
        try:
            unchanged(function, region, current)
        except Exception:
            # Cannot establish what was serving during the health checks.
            owns_revision = False
            raise
        print("Candidate release verified", flush=True)
        return True
    except Exception as exc:
        if not owns_revision:
            if isinstance(exc, DeploymentStopped):
                raise
            raise DeploymentStopped("Candidate revision or verification uncertain. Manual review required; no rollback attempted.") from None
        # Only roll back the exact revision this invocation installed. Never
        # overwrite another operator's subsequent code/configuration update.
        current = describe(function, region)
        if (current.get("Image") != candidate or current.get("Revision") != revision
                or current.get("State") != "Active" or current.get("Update") not in ("Successful", "Failed")):
            raise DeploymentStopped("Deployment failed; revision or update state uncertain. Manual review required; no rollback attempted.") from None
        print("Candidate verification failed; reverting exact owned revision", flush=True)
        rollback_revision = update(function, region, previous, revision)
        if not rollback_revision or rollback_revision == "None":
            raise DeploymentStopped("Rollback revision unconfirmed. Manual review required.")
        wait(function, region)
        restored = describe(function, region)
        if not stable(restored, previous) or restored.get("Revision") != rollback_revision:
            raise DeploymentStopped("Rollback verification failed. Manual review required.")
        smoke(backend, site, False)
        unchanged(function, region, restored)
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
    except DeploymentStopped as exc:
        print("Deployment stopped:", str(exc), flush=True)
        return 1
    except Exception as exc:
        print("Deployment stopped; inspect the Lambda revision and image:", type(exc).__name__, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
