# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found
1. Code cứng API Key bảo mật riêng tư (Dòng 17-18)
2. Không có file riêng quản lý config (Dòng 21-22)
3. Log bằng print thay vì dụng công cụ log riêng (Dòng 33-34, 38)
4. Thiếu health check (Không có trong file)
5. Develop port cố định (Dòng 51-53)

### Exercise 1.2: Chạy basic version

- Chạy `01-localhost-vs-production/develop/app.py` và gọi `POST /ask?question=Hello` → HTTP 200, trả JSON có trường `answer` (mock). Bản này chạy được nhưng vẫn có các anti-pattern ở Exercise 1.1.

### Exercise 1.3: Comparison table
| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config  | hardcode trực tiếp trong file code | có file config.py để cấu hình | Sửa config không trực tiếp động vào code |
| API key  | hardcode trực tiếp trong file code | có file .env đã được gitignore | Tránh lộ key, bảo mật khỏi hacker |
| Log  | print trực tiếp vào terminal | có structure file json và có nơi lưu trữ | Đảm bảo log lưu hành nội bộ không bị lộ secret |
| Health check | không có | có hàm health_check | Có cách kiểm tra nguyên nhân agent crash và cách sửa |
| Shutdown | không xử lý vòng đời | dùng lifespan để hoàn tất shutdown | Giảm nguy cơ cắt ngang request khi deploy lại |
| Bind/port | `localhost:8000` cố định | `0.0.0.0`, port đọc từ env | Container và nền tảng cloud có thể truy cập đúng cổng |

## Part 2: Docker

### Exercise 2.1: Dockerfile questions
1. Base image: python:3.11
2. Working directory: /app
3. Copy requirements.txt trước để Docker cache layer cài dependencies trước. Nếu source code thay đổi mà không đổi dependency thì Docker có thể dùng lại cache.
4. CMD: Đặt lệnh/tham số mặc định khi chạy container. ENTRYPOINT: Đặc chương trình chính mà container sẽ chạy.

### Exercise 2.2: Build và chạy container
- Kết quả test: call http://localhost:8000/health
- Trả về dạng JSON: {"status":"ok","uptime_seconds":164.2,"container":true}
- Kiểm tra lại container `agent-develop`: `POST http://localhost:8000/ask?question=What%20is%20Docker%3F` → HTTP 200, JSON có trường `answer` giải thích container.

### Exercise 2.3: Image size comparison
- Develop: **1,667.8 MB** (`agent-develop`, `docker image inspect .Size` sau khi build từ `02-docker/develop/Dockerfile`).
- Production: **239.8 MB** (`agent-production`, build từ `02-docker/production/Dockerfile`).
- Difference: production nhỏ hơn **85.6%** (còn 14.4% kích thước develop). Stage builder chứa công cụ build và dependencies; stage runtime chỉ nhận packages và code cần chạy.

### Exercise 2.4: Docker Compose stack
- Các service:
  - Nginx: reverse proxy, nhận request từ host trên cổng 8080 và chuyển tiếp tới agent.
  - Agent: FastAPI, chạy một instance với cấu hình Compose hiện tại.
  - Redis: cache/session và rate limiting.
  - Qdrant: vector database cho RAG.
- Sơ đồ luồng giao tiếp:

  ```text
  Client
    │ HTTP :8080
    ▼
  Nginx (:80 trong container)
    │ proxy tới agent:8000
    ▼
  Agent (FastAPI)
    ├── Redis (redis:6379)
    └── Qdrant (qdrant:6333)
  ```

- Các service giao tiếp qua Docker network nội bộ `internal`; Nginx là service duy nhất publish cổng ra host.
- Kiểm tra lại qua cùng cấu hình Nginx trên cổng host 8081: `GET /health` → HTTP 200, `status: ok`; `POST /ask` → HTTP 200. Cổng host 80 trên Windows bị từ chối bind nên lần kiểm tra này dùng `docker run` cho Nginx trên cùng Docker network với stack Compose.
- Trạng thái khi test: agent, Redis, Qdrant đều healthy; Nginx proxy được request. Đã dọn stack sau kiểm tra.

## Part 3: Cloud Deployment

### Exercise 3.1: Railway deployment
- Platform: Railway
- URL: https://redis-production-3fa6b60b.up.railway.app
- Verified: `/health` → HTTP 200; `/ready` → HTTP 200; `POST /ask` without an API key → HTTP 401; `POST /ask` with the Railway API key → HTTP 200.
- Deployment details and safe test commands: [DEPLOYMENT.md](DEPLOYMENT.md)
- Screenshots: [Railway dashboard](screenshots/dashboard.png), [running service](screenshots/running.png), [endpoint test](screenshots/test.png).

### Exercise 3.2: Railway vs Render
- Railway was selected and is configured by `06-lab-complete/railway.toml`, which builds with the Dockerfile and checks `/health`.
- Railway dùng `railway.toml` với `[build] builder = "DOCKERFILE"`, `dockerfilePath`, và `[deploy] healthcheckPath = "/health"`. Render dùng `render.yaml` để khai báo `services`, `type: web`, `healthCheckPath`, cùng `envVars` (giá trị bí mật lấy từ dashboard hoặc `sync: false`). Hai nền tảng khác nhau ở cú pháp cấu hình build/deploy và cách khai báo biến môi trường; không ghi secret vào cả hai file. Render không được dùng cho lần deploy này.

### Exercise 3.3: Cloud Run CI/CD
1. Cloud Build runs the Python tests when the pipeline is triggered.
2. It builds and tags a Docker image with the commit SHA and `latest`, then pushes both tags to Container Registry.
3. It deploys the commit image to Cloud Run in `asia-southeast1`, with 1–10 instances, 1 CPU, and 512 MiB memory.
4. Runtime secrets are injected from Secret Manager; `service.yaml` also defines health probes and resource limits.

## Part 4: API Security

### Exercise 4.1-4.3: Test results
- Test local trên `http://127.0.0.1:8000`.
- **4.1 — API key:**
  - Không gửi `X-API-Key` → HTTP 401, `Missing API key`.
  - Gửi key sai `secret-key-123` → HTTP 403.
  - Gửi key demo mặc định `demo-key-change-in-production` → HTTP 200, agent trả lời `Hello`.
- **4.2 — JWT:**
  - `POST /auth/token` với `student` / `demo123` → HTTP 200, nhận bearer token (đã không ghi token vào file).
  - `POST /ask` không có bearer token → HTTP 401.
  - `POST /ask` có bearer token → HTTP 200, agent trả lời; response cho biết còn 9 request trong window.
- **4.3 — Rate limiting:**
  - Dùng tài khoản `student`, 10 request trong window đều trả HTTP 200.
  - Request thứ 11 → HTTP 429 `Rate limit exceeded`; header `X-RateLimit-Limit: 10`, `X-RateLimit-Remaining: 0`.
  - Cách hoạt động: sliding-window counter, giới hạn 10 request / 60 giây cho user.

Output HTTP kiểm tra lại từ `04-api-gateway/` (không lưu JWT):

```text
develop: missing X-API-Key -> 401; wrong key -> 403; demo key -> 200
production: missing bearer -> 401; POST /auth/token -> 200 (token redacted)
production: POST /ask với bearer, requests 1..11 ->
200, 200, 200, 200, 200, 200, 200, 200, 200, 200, 429
```

### Exercise 4.4: Cost guard implementation
- Sử dụng `CostGuard` (`04-api-gateway/production/cost_guard.py`) để kiểm soát chi phí gọi LLM theo ngày (lưu in-memory theo `user_id` và tổng hệ thống):
  - **Giới hạn ngân sách**: `$1.0/ngày` cho mỗi user (`daily_budget_usd`) và `$10.0/ngày` toàn hệ thống (`global_daily_budget_usd`), tính theo đơn giá token (`$0.15/1M` input, `$0.60/1M` output).
  - **Kiểm tra trước khi gọi (`check_budget`)**: Trả HTTP `503` nếu vượt ngân sách toàn hệ thống, HTTP `402` (`Daily budget exceeded`) nếu user vượt hạn mức ngày, và ghi log cảnh báo khi đạt `80%` (`warn_at_pct`).
  - **Ghi nhận & thống kê (`record_usage`, `get_usage`)**: Cộng dồn số token và chi phí sau mỗi request, tự động reset bản ghi theo ngày cho từng user, và trả về chi tiết ngân sách đã dùng/còn lại.

## Part 5: Scaling & Reliability

### Exercise 5.1-5.5: Implementation notes
- **5.1 — Health/readiness:** `GET /health` kiểm tra agent và kết nối Redis; kết quả test là HTTP 200, `status: ok`, `storage: redis`, `redis_connected: true`. `GET /ready` cũng trả HTTP 200 và `ready: true`. Health phản ánh trạng thái sống; readiness cho biết agent sẵn sàng nhận traffic.
- **5.2 — Graceful shutdown:** app dùng Uvicorn lifespan để log lúc shutdown; cần hoàn tất request đang xử lý trước khi dừng.
- **5.3 — Stateless:** session và conversation history được lưu trong Redis thay vì RAM của từng agent, nên các instance dùng chung được dữ liệu.
- **5.4 — Load balancing:** Compose chạy 3 agent instances sau Nginx; test ghi nhận các request được phục vụ bởi 3 instance khác nhau.
- **5.5 — Stateless test:** `python test_stateless.py` gửi 5 câu trong cùng session; history vẫn có đủ 10 messages (5 user + 5 assistant). Script báo `Session history preserved across all instances via Redis!`. Script không tự dừng instance.

## Part 6: Production Readiness (CP5)

- Full checker command: `python check_production_ready.py --public-url https://redis-production-3fa6b60b.up.railway.app` (run from `06-lab-complete/` in Ubuntu WSL2).
- Result: **PASS 12/12 — 42/42 checks passed**.
- Docker image built successfully at 238 MB; its `/health` check returned HTTP 200.
- Graceful shutdown checks passed: the in-flight request returned HTTP 200 during SIGTERM, the process exited with code 0, and `docker stop` completed in 0.9 seconds.
- Public Railway `/health` check returned HTTP 200.

### Checklist Deliverable
- ✅ Dockerfile (multi-stage, < 500 MB)
- ✅ docker-compose.yml (agent + redis)
- ✅ .dockerignore
- ✅ Health check endpoint (GET /health)
- ✅ Readiness endpoint (GET /ready)
- ✅ API Key authentication
- ✅ Rate limiting
- ✅ Cost guard
- ✅ Config từ environment variables
- ✅ Structured logging
- ✅ Graceful shutdown
- ✅ Public URL ready (Railway / Render config)

> Validation note: WSL2 provides Python 3.14.4, for which the pinned `pydantic==2.9.0` dependency could not build because its `pydantic-core` source build requires a C linker not installed in WSL. The temporary checker environment therefore used Pydantic 2.12.5 for local runtime checks. The Docker build and container checks used the repository's pinned requirements and passed.

## AI log

- **Hỏi:** Tiếp tục CP8 và kiểm tra bài nộp CP1–CP8. **AI hỗ trợ:** đối chiếu checklist, gợi ý cách đo Locust đúng 1/3 agent, đọc trace/alert và chỉ ra các bằng chứng còn thiếu. **Tự sửa/kiểm:** chạy Locust với `--no-deps`, đối chiếu CSV với bảng báo cáo, kiểm tra ảnh hai alert firing và log có cùng `trace_id`, chạy `promtool test rules` (`SUCCESS`).
- **Hỏi:** Kiểm tra toàn bộ bài nộp. **AI hỗ trợ:** phát hiện số MB Part 2 và mô tả ảnh CP6 không khớp bằng chứng, bổ sung kết quả HTTP còn thiếu. **Tự sửa/kiểm:** build lại hai image (1,667.8/239.8 MB), gọi bản develop CP1 và CP3, test Nginx Part 2 qua cổng 8081, chạy `test_stateless.py` qua 3 agent (10 messages), chạy lại `check_production_ready.py --public-url` (`PASS 12/12`, 42/42), kiểm tra URL public `/health` và `/ready` trả 200.
