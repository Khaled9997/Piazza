# Piazza API

Piazza is a discussion platform backend. Registered users publish posts under
the topics **Politics, Health, Sport and Tech**, like or dislike other users'
posts and comment on them. Every post has an expiry time: expired posts stay
readable but accept no new reactions or comments.

**Technologies:** Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, SQLite,
JWT bearer authentication (PyJWT, bcrypt), pytest with FastAPI `TestClient`,
Docker / Docker Hub, Google Kubernetes Engine.

Docker Hub image: `khaled9997/piazza:1.0.0` (update with your username, tags and digests)

---

## 1. Prerequisites

- Python 3.12 and `pip`
- Docker (for the container steps)
- Google Cloud SDK (`gcloud`) and `kubectl` (for GKE)

## 2. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt  # runtime + test dependencies
```

## 3. Configuration

| Variable | Required | Default | Purpose |
|----------|----------|---------|---------|
| `PIAZZA_JWT_SECRET` | yes | – | HMAC key for signing JWTs (min. 32 characters) |
| `PIAZZA_DATABASE_PATH` | no | `./data/piazza.db` (container: `/data/piazza.db`) | SQLite database file |
| `PIAZZA_JWT_EXPIRE_MINUTES` | no | `30` | Access-token lifetime |

`.env.example` contains placeholders only. Copy it to `.env` (git-ignored) and
generate a secret:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # paste into .env
```

## 4. Run locally

```bash
set -a; source .env; set +a
uvicorn app.main:create_app --factory --reload
```

- API documentation (Swagger UI): http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- Health: http://127.0.0.1:8000/health

In Swagger UI, call `POST /auth/login`, click **Authorize** and paste the
`access_token`.

## 5. API summary

| Method | Endpoint | Auth | Success |
|--------|----------|------|---------|
| POST | `/auth/register` | – | 201 public user |
| POST | `/auth/login` | – | 200 `{access_token, token_type, expires_in}` |
| POST | `/posts` | Bearer | 201 post |
| GET | `/posts?topic=Tech&status=Live` | Bearer | 200 list of posts |
| GET | `/posts/{post_id}` | Bearer | 200 post |
| PUT | `/posts/{post_id}/reaction` | Bearer | 200 `{post_id, likes, dislikes, your_reaction}` |
| POST | `/posts/{post_id}/comments` | Bearer | 201 comment |
| GET | `/topics/{topic}/most-active` | Bearer | 200 list of 0 or 1 post |
| GET | `/health` | – | 200 health status |

Errors: 401 auth, 403 self-reaction, 404 not found, 409 duplicate email or
expired post, 422 invalid data. Request/response schemas and examples are in `/docs`.

## 6. Tests

```bash
python -m pytest            # everything
python -m pytest -m unit    # unit tests only
python -m pytest -m api     # API integration tests only
```

Tests need no cloud access. Each test uses its own temporary SQLite file and a
controllable clock. Requirement mapping: [`docs/test-matrix.md`](docs/test-matrix.md).

## 7. Docker

```bash
docker build -t khaled9997/piazza:1.0.0 .
docker volume create piazza-data
docker run -d --name piazza -p 8000:8000 \
  -e PIAZZA_JWT_SECRET="$(openssl rand -hex 32)" \
  -v piazza-data:/data \
  khaled9997/piazza:1.0.0
curl http://localhost:8000/health
```

Publish (on Apple Silicon add `--platform linux/amd64` via `docker buildx`, see below):

```bash
docker login
docker push khaled9997/piazza:1.0.0
# or, cross-platform:
docker buildx build --platform linux/amd64 -t khaled9997/piazza:1.0.0 --push .
docker buildx imagetools inspect khaled9997/piazza:1.0.0   # shows the digest
```

### Run on the GCP VM

```bash
# on the VM
docker pull khaled9997/piazza:1.0.0
docker volume create piazza-data
docker run -d --name piazza --restart unless-stopped -p 8000:8000 \
  -e PIAZZA_JWT_SECRET="<your-secret>" -v piazza-data:/data \
  khaled9997/piazza:1.0.0
# from your machine (firewall must allow tcp:8000)
./scripts/smoke_test.sh http://VM_EXTERNAL_IP:8000
```

## 8. Kubernetes (GKE)

```bash
gcloud container clusters create piazza-cluster --zone europe-west2-a \
  --num-nodes 1 --machine-type e2-medium
gcloud container clusters get-credentials piazza-cluster --zone europe-west2-a

kubectl create secret generic piazza-secret \
  --from-literal=PIAZZA_JWT_SECRET="$(openssl rand -hex 32)"
kubectl apply -f k8s/configmap.yaml -f k8s/pvc.yaml -f k8s/service.yaml
sed "s#khaled9997#<your-dockerhub-username>#" k8s/deployment.yaml | kubectl apply -f -
kubectl rollout status deployment/piazza
kubectl get service piazza          # wait for EXTERNAL-IP
./scripts/smoke_test.sh http://EXTERNAL_IP            # note the POST_ID
```

Pod replacement and update:

```bash
kubectl delete pod -l app=piazza
kubectl get pods -w                                   # new Pod appears
./scripts/smoke_test.sh http://EXTERNAL_IP POST_ID     # same post returned

kubectl set image deployment/piazza piazza=khaled9997/piazza:1.1.0
kubectl rollout status deployment/piazza
curl http://EXTERNAL_IP/health                         # shows version 1.1.0
./scripts/smoke_test.sh http://EXTERNAL_IP POST_ID
```

Cleanup:

```bash
kubectl delete -f k8s/service.yaml -f k8s/deployment.yaml -f k8s/pvc.yaml -f k8s/configmap.yaml
kubectl delete secret piazza-secret
gcloud container clusters delete piazza-cluster --zone europe-west2-a
gcloud compute disks list            # confirm no leftover persistent disks
```

The Secret is created from the command line, so no secret value is ever
committed. `k8s/secret.example.yaml` holds a placeholder only.
