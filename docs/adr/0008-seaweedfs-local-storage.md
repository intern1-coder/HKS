# ADR 0008: SeaweedFS instead of MinIO for local S3 storage

- Status: Accepted (D53, devvvv, 2026-12-08)
- Date: 2026-12-08
- Amends: ADR 0005 ("S3, MinIO locally")

## Context
ADR 0005 picked MinIO as the local S3-compatible server. MinIO stopped publishing community
Docker images and binaries in October 2025, marked the project unmaintained in February 2026 and
archived its repository in April 2026. During P0, `docker pull minio/minio` failed with
`pull access denied for minio/minio, repository does not exist` (L-002). A server that gets no
security fixes should not be the base of a new project, even locally.

## Options
1. **SeaweedFS** (`chrislusf/seaweedfs`): Apache-2.0, Go, maintained since 2012, S3 API on one
   port, single container with `weed server -s3`.
2. **RustFS**: Apache-2.0, Rust, closest to MinIO in feel, but still a 1.0 release candidate.
3. Build MinIO from the archived source: no further fixes.
4. LocalStack: heavier, aimed at emulating AWS as a whole.

## Decision
Use SeaweedFS for the local Docker Compose stack and CI. The application talks plain S3 through
boto3 with `S3_ENDPOINT_URL`, so nothing in `backend/app` depends on the server, and the
hosted provider is chosen in the deployment phase (D33).

## Consequences
- `infra/docker-compose.yml` runs `s3` (SeaweedFS, S3 API on :8333, master UI on :9333) and a
  one-shot `s3-init` that creates the `lakshmi-catalog` and `lakshmi-private` buckets.
- `s3` is healthy only when the master, the filer and the S3 port all answer; `s3-init` retries
  until both buckets are listed and exits non-zero if they never appear (a first version that
  created them once, ignored errors and ran too early failed CI, L-007).
- Bucket existence is checked with `head_bucket`: `list_buckets` is empty for buckets made by
  `weed shell` because SeaweedFS lists only buckets owned by the calling identity (L-007).
- Locally SeaweedFS runs without identities and accepts any key pair (`local`/`local`). Staging
  and production use real keys from the host environment, never from git.
- Public-read on the catalog bucket and image resizing are checked in A3 against SeaweedFS.
  (2026-12-09: product images were removed, D57; the catalog bucket is unused for now.)
- Docs that said "MinIO" now say "SeaweedFS". If another server is ever needed, only the Compose
  file and these docs change.
