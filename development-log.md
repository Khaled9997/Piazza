# Development log

One entry per milestone (add more if useful). Fill in as you go and commit
the update with the work it describes. For AI assistance, name the tool and
what it was used for; keep prompts and outputs private.

## Milestone 1 – Initial setup
- **Date (UTC):** 2026-11-24
- **Work completed:** Created the GitHub repository and a Google Cloud Shell
  working environment. Added the project structure, pinned runtime and test
  dependencies (requirements.txt, requirements-dev.txt), .gitignore,
  .env.example with placeholder values, pytest.ini, and an initial README
  covering installation, configuration and running locally. Added the
  configuration module (app/config.py) and the clock module (app/clock.py).
  Created a virtual environment, installed the dependencies and checked that
  both modules import correctly.
- **Key decision or problem:** All settings, including the JWT signing secret,
  are read from environment variables rather than written in the code. This
  keeps the secret out of GitHub and lets the same Docker image run locally,
  on the VM and on GKE with different configuration. The app refuses to start
  if the secret is missing or shorter than 32 characters. Time is read through
  a clock object so that tests can control it instead of waiting for posts to
  expire.
- **Commits:** (link added after pushing)
- **Sources / assistance:** Claude (Anthropic) generated the initial code and
  setup instructions; I reviewed and ran each file before committing. Week 6
  FastAPI container tutorial for project layout and configuration.

## Milestone 2 – Application development
- **Date (UTC):** 2026-12-08
- **Work completed:** Added the SQLAlchemy data model (users, posts, a
  post_topics join table, reactions with a one-per-user constraint, comments),
  bcrypt password hashing, JWT login and a dependency that protects business
  endpoints, then the post, reaction, comment and most-active endpoints.
  Checked registration in /docs (201), and the other endpoints with curl:
  login, post creation (201), self-reaction rejected (403), comment (201),
  request without a token rejected (401).
- **Key decision or problem:** Business rules (expiry, reaction changes,
  ranking) are pure functions in rules.py, separate from the routes, so they
  can be unit-tested directly. Expiry is checked before the self-reaction rule,
  as the brief requires. Problems: Web Preview could not reach the app until it
  listened on 0.0.0.0; the first push failed until I created a new GitHub
  token. The author identity on the first commit was corrected from a
  placeholder name (author time unchanged).
- **Commits:** https://github.com/Khaled9997/Piazza/commit/8d59820 and
  https://github.com/Khaled9997/Piazza/commit/b7b1588
- **Sources / assistance:** Claude (Anthropic) generated the code and guided
  each step; it also ran some of the copy and curl commands in my Cloud Shell
  through its Chrome extension. I ran the /docs checks and reviewed the files.

## Milestone 3 – Automated testing
- **Date (UTC):** 2026-12-08
- **Work completed:** Added unit tests (rules, security, validation) and API
  integration tests through FastAPI TestClient, including one test per
  scenario TC01-TC20, plus the requirement-to-test matrix (docs/test-matrix.md).
  Result: 160 passed (52 unit, 108 API).
- **Key decision or problem:** Each test uses its own temporary SQLite file
  and an injected ManualClock, so tests are isolated and expiry can be tested
  without waiting. To check the tests catch real defects, I changed the expiry
  rule from >= to > in rules.py: 7 tests failed (4 unit, 3 API), all at the
  exact expiry boundary. I reverted the change and the suite passed again.
- **Commits:** https://github.com/Khaled9997/Piazza/commit/77bf06b
- **Sources / assistance:** Claude (Anthropic) generated the tests; I ran
  them and did the boundary experiment myself.

## Milestone 4 – Containerisation
- **Date (UTC):** 2026-12-08
- **Work completed:** Added the Dockerfile (python:3.12.8-slim, cached
  dependency layer, non-root user, database at /data, health check),
  .dockerignore, a smoke-test script and Docker instructions in the README.
  Built the image in Cloud Shell, tested it locally, and pushed
  khaled9997/piazza:1.0.0 to Docker Hub (digest sha256:01692c4d923f54ea1092e
  97ac91c8c624f7ca86517656258a173aa66eee35310). Ran it on a GCP VM (piazza-vm,
  europe-west2-a) with a named volume piazza-data at /data; the smoke test
  passed through the VM's external address. After removing and recreating the
  container on the same volume, post 1 was still returned.
- **Key decision or problem:** The JWT secret has no default in the image and
  is passed at runtime, so no secret is baked into the image. The project's
  original free-trial billing account was closed, so Compute Engine could not
  be enabled; I redeemed the module's education coupon and linked the project
  to the Billing Account for Education. After the demo the VM was stopped and
  the firewall rule deleted to save credit.
- **Commits:** (link added in the next commit)
- **Sources / assistance:** Claude (Anthropic) wrote the Dockerfile and guided
  the build, push and VM steps; I ran the commands and verified the results.
  Week 5 and 6 lab material for the VM and Docker setup.


## Milestone 5 – Kubernetes deployment
- **Date (UTC):** 2026-12-14
- **Work completed:** Added Kubernetes manifests for GKE: a Deployment with
  one replica and the Recreate strategy, a PersistentVolumeClaim mounted at
  /data for the SQLite file, a ConfigMap, a LoadBalancer Service and a Secret
  example with placeholders only (the real secret is created with kubectl).
  Completed the README with deployment, Pod-replacement, update and cleanup
  instructions.
- **Key decision or problem:** One replica and Recreate because SQLite is a
  single file on a ReadWriteOnce disk, so only one Pod can write to it; this
  costs brief downtime on updates and rules out horizontal scaling.
- **Commits:** (see GitHub history)
- **Sources / assistance:** Claude (Anthropic) wrote the manifests and guided
  the steps; Week 7 lab material on Kubernetes on GCP.
