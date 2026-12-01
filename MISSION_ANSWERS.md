# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns trong `01-localhost-vs-production/develop/app.py`
1. **Hardcode secret / connection string trong code:** `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"` và `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"` — nếu push lên GitHub sẽ lộ secret ngay lập tức.
2. **Không có config management / debug bật sẵn:** `DEBUG = True`, `MAX_TOKENS = 500` viết cứng trong code, khó thay đổi cấu hình theo môi trường (dev/staging/prod) mà không sửa mã nguồn.
3. **Dùng `print()` thay vì structured logging & log cả secret:** `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")` làm lộ thông tin nhạy cảm và log dạng text thô khó lọc, tìm kiếm, phân tích trên production.
4. **Không có health check endpoint:** Thiếu `/health` (liveness) và `/ready` (readiness), nền tảng/orchestrator không biết trạng thái service để giám sát hoặc khởi động lại khi gặp sự cố.
5. **Hardcode host, port và bật `reload=True`:** `host="localhost"`, `port=8000`, `reload=True` không đọc `PORT` từ environment variable (như các nền tảng cloud yêu cầu) và bật auto-reload không an toàn cho production.

### Exercise 1.2 & 1.3: Kết quả chạy bản `develop` và bản `production`
* **Bản `develop`** (`curl -i -X POST "http://localhost:8000/ask?question=Hello"`):
```text
HTTP/1.1 200 OK
date: Sat, 28 Nov 2026 10:37:01 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

* **Bản `production`** (`curl -i -X POST http://localhost:8000/ask -H "Content-Type: application/json" -d '{"question": "Hello"}'`):
```text
HTTP/1.1 200 OK
date: Sat, 28 Nov 2026 10:42:37 GMT
server: uvicorn
content-length: 136
content-type: application/json

{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","model":"gpt-4o-mini"}
```

### Exercise 1.3: So sánh `Develop` vs `Production`
| Feature | Develop | Production | Tại sao quan trọng? |
| --- | --- | --- | --- |
| Config | Hardcode trong code (`DEBUG=True`, key/URL cố định) | Đọc từ environment variables / `.env` | Tách cấu hình khỏi mã nguồn (12-Factor), dễ đổi theo môi trường và tránh lộ secret lên Git. |
| Health check | Không có | Có endpoint kiểm tra sức khỏe (`/health`, `/ready`) | Giúp nền tảng/load balancer biết service còn sống và sẵn sàng nhận traffic để giám sát và tự phục hồi. |
| Logging | `print()` (kèm log cả key) | Structured logging (JSON) | Dễ thu thập, tìm kiếm, phân tích log tập trung và tránh rò rỉ thông tin nhạy cảm. |
| Shutdown | Tắt đột ngột (`Ctrl+C` / kill) | Graceful shutdown | Hoàn tất các request đang xử lý và đóng kết nối tài nguyên an toàn, tránh mất dữ liệu. |

---

## Part 2: Docker

### Exercise 2.1: Câu hỏi về Dockerfile
1. **Base image:** `python:3.11` (ở `02-docker/develop/Dockerfile`).
2. **Working directory:** `/app`.
3. **Tại sao `COPY requirements.txt` trước?** Tận dụng layer cache của Docker: chỉ cài lại dependencies khi `requirements.txt` thay đổi, không phải cài lại mỗi khi sửa code.
4. **Khác nhau giữa `CMD` và `ENTRYPOINT`:** `CMD` đặt lệnh/tham số mặc định và dễ bị ghi đè khi chạy `docker run`; `ENTRYPOINT` cố định file thực thi chính của container.

### Exercise 2.2: Kết quả build & chạy container `develop`
```text
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
my-agent:develop   b1a8b07c5c3c       1.67GB          426MB    U

curl -i -X POST "http://localhost:8000/ask?question=What%20is%20Docker%3F"
HTTP/1.1 200 OK
date: Mon, 30 Nov 2026 04:19:48 GMT
server: uvicorn
content-length: 103
content-type: application/json

{"answer":"Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"}
```

### Exercise 2.3: So sánh dung lượng image (multi-stage)
* `my-agent:develop`: `1.67GB` disk usage (`426MB` content size)
* `my-agent:advanced`: `240MB` disk usage (`57.4MB` content size)
* % chênh lệch: Giảm khoảng `85.6%` theo disk usage (`(1670 - 240) / 1670`, hoặc `~86.0%` theo `1.67 * 1024 MB`) và `86.5%` theo content size. Multi-stage build giảm dung lượng nhờ tách stage cài/build dependencies (`python:3.11-slim` + build tools) và stage runtime chỉ copy thư viện đã cài, mã nguồn và chạy bằng user non-root.

### Exercise 2.4: Architecture diagram & test Docker Compose stack
```text
Client (localhost:80)
  └──► Nginx (nginx:alpine, port 80 -> 8000)
         ├──► Agent (k5-day14-docker-agent, port 8000)
         │      └──► Redis (redis:7-alpine, port 6379)
         └──► Qdrant (qdrant/qdrant:v1.9.0, port 6333-6334)
```
```text
GET http://localhost/health -> HTTP/1.1 200 OK
{"status":"ok","uptime_seconds":35.1,"version":"2.0.0","timestamp":"2026-11-30T04:30:06.342375"}

POST http://localhost/ask -> HTTP/1.1 200 OK
{"answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}
```

---

## Part 3: Cloud Deployment

* **Public URL:** `[Điền URL public sau khi deploy agent Part 6 ở CP6]`
* **So sánh `railway.toml` và `render.yaml`:**
  * `railway.toml` cấu hình theo service đơn lẻ của Railway (`[build]` chọn builder như `NIXPACKS` hoặc `DOCKERFILE`, `[deploy]` khai báo `startCommand`, `healthcheckPath`, `restartPolicyType`), các service phụ trợ (như Redis) và biến môi trường được thêm trực tiếp trên dashboard hoặc qua `railway variables set`.
  * `render.yaml` là file Infrastructure-as-Code (Blueprint) khai báo toàn bộ kiến trúc nhiều service cùng lúc dưới mục `services:` (cả `type: web` lẫn `type: redis`), cho phép nối biến môi trường tự động giữa các service qua `fromService` và sinh secret qua `generateValue: true`.
* **Exercise 3.3 — Pipeline CI/CD Cloud Run (`cloudbuild.yaml` & `service.yaml`):**
  * Pipeline trong `cloudbuild.yaml` chạy tự động trên Google Cloud Build theo 3 bước tuần tự: (1) build Docker image từ mã nguồn gắn tag theo `$COMMIT_SHA`, (2) push image đã build lên Artifact Registry / Container Registry, và (3) triển khai image mới lên Google Cloud Run (hoặc áp dụng cấu hình dịch vụ trong `service.yaml` gồm biến môi trường, giới hạn tài nguyên, auto-scaling và health/readiness probes).

---

## Part 4: API Security

### Exercise 4.1–4.3: Kết quả test (`401`, `200`, `429`)
* **401 (không có key):**
```text
HTTP/1.1 401 Unauthorized
date: Mon, 30 Nov 2026 04:35:57 GMT
server: uvicorn
content-length: 67
content-type: application/json
```
* **200 (có key / token hợp lệ):**
```text
# Bản develop (X-API-Key):
HTTP/1.1 200 OK
date: Mon, 30 Nov 2026 04:36:06 GMT
server: uvicorn
content-length: 122
content-type: application/json

{"question":"Hello","answer":"Tôi là AI agent được deploy lên cloud. Câu hỏi của bạn đã được nhận."}

# Bản production (Authorization: Bearer <TOKEN_REDACTED>): 200 OK cho các request trong giới hạn 10 req/phút.
```
* **429 (vượt rate limit):**
```text
HTTP/1.1 429 Too Many Requests
{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

### Exercise 4.4: Cost guard
* **Cách hoạt động & lưu trạng thái ngân sách trên Redis:** Rate limit giới hạn tốc độ gọi (số request theo khung thời gian), còn cost guard kiểm soát chi phí/ngân sách tích lũy (ví dụ hạn mức tháng/ngày) để chặn khi vượt ngưỡng (`402`). Trạng thái chi tiêu được lưu trên Redis theo khóa định danh người dùng và chu kỳ thời gian (dùng `INCRBYFLOAT` / đọc số hiện tại cộng chi phí ước tính trước khi cho gọi tiếp và đặt TTL/reset theo chu kỳ) để nhiều instance cùng chia sẻ chính xác.

---

## Part 5: Scaling & Reliability

### Exercise 5.1–5.5: Ghi chú & kết quả kiểm tra
* **`/health` vs `/ready`:** `/health` là liveness probe kiểm tra tiến trình/service còn sống hay không (thường trả `200` nếu process chạy ổn để tránh restart oan); `/ready` là readiness probe kiểm tra service đã sẵn sàng nhận traffic chưa (ví dụ ping Redis / kiểm tra dependency, trả `503` nếu chưa sẵn sàng để load balancer không gửi traffic tới).
* **Graceful shutdown (`SIGTERM`):** Khi nhận `SIGTERM`, tiến trình dừng nhận request mới, hoàn tất các request đang xử lý dở và đóng kết nối tài nguyên an toàn trước khi thoát thay vì bị cắt ngang đột ngột.
* **Stateless với Redis & load balancing (`--scale agent=3` + `test_stateless.py`):**
```text
Session ID: f35bf29b-f9b5-4ec9-9002-0a7438266f5d
Total requests: 5
Instances used: {'instance-3cfec3', 'instance-f521c0', 'instance-e3680c'}
✅ All requests served despite different instances!
Total messages: 10
✅ Session history preserved across all instances via Redis!
```
Khi chạy 3 instance qua Nginx load balancer, các request phân tán sang nhiều instance khác nhau; nếu lưu state trong RAM của từng instance thì các instance sau sẽ không thấy dữ liệu hội thoại của instance trước, còn lưu trong Redis giúp agent stateless và giữ xuyên suốt lịch sử hội thoại.

---

## Part 6: Checklist Deliverable (`check_production_ready.py`)
```text
  📋 Checklist Deliverable
     ✅ Dockerfile (multi-stage, < 500 MB)
     ✅ docker-compose.yml (agent + redis)
     ✅ .dockerignore
     ✅ Health check endpoint (GET /health)
     ✅ Readiness endpoint (GET /ready)
     ✅ API Key authentication
     ✅ Rate limiting
     ✅ Cost guard
     ✅ Config từ environment variables
     ✅ Structured logging
     ✅ Graceful shutdown
     ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
  Result: 12/12 tiêu chí đạt · 41/41 checks passed
  🎉 PASS 12/12 — PRODUCTION READY! Deploy nào!
```

---

## AI log
* **Lần 1 (Khởi tạo môi trường & Part 1):** Hỏi cách chuyển sang WSL2/Ubuntu, xử lý lỗi `externally-managed-environment` của `pip` bằng `venv`, và tạo khung `MISSION_ANSWERS.md`. Tự chạy lệnh trên máy, đối chiếu code thực tế và tự điền toàn bộ số đo/output thật sau khi chạy từng bài.
* **Lần 2 (Part 2, Part 4 & Part 5):** Xử lý sự cố Docker Desktop bị crash (`SIGBUS`) bằng cách restart máy, build `my-agent:develop` và `my-agent:advanced` từ gốc repo để đo dung lượng thật, chạy Docker Compose stack qua Nginx (cổng `80`), test xác thực & rate limit (`401` / `200` / `429`), và chạy `docker compose -p k5-day14-scaling up -d --build --scale agent=3` cùng `python test_stateless.py`.