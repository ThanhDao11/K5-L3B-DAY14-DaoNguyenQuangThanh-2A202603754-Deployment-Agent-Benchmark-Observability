# Benchmark & Observability Report — Day 14

**Họ tên:** Dao Nguyen Quang Thanh  
**Ngày chạy:** 2026-11-26  
**Môi trường:** Ubuntu WSL2, Python 3.14.4; local loopback; mock LLM. CP7 ran in a temporary venv with FastAPI 0.115.0, Uvicorn 0.30.0, Pydantic 2.12.5, Prometheus Client 0.26.0, and HTTPX 0.27.2.

> The repository pins Pydantic 2.9.0, whose `pydantic-core` dependency could not build under this WSL Python 3.14 installation because no C linker is installed. The temporary venv used Pydantic 2.12.5 for the local CP7 runtime. All benchmark and evaluation results below are from the actual commands and are saved as JSON in `06-lab-complete/benchmark-observability/develop/reports/`.

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---:|---|
| p95 latency `/ask` | ≤ 500 ms | Ngưỡng mặc định của load-test lab; theo dõi trải nghiệm của phần lớn request thay vì chỉ average. |
| Error rate `/ask` | ≤ 2% | Ngưỡng mặc định của load-test lab; cho phép một lượng nhỏ lỗi upstream mock nhưng vẫn kiểm soát được độ tin cậy. |
| Accuracy trên golden dataset | 100% sau khi sửa KB | Dataset chỉ có 23 câu cố định; dùng strict quality gate cho bản đã sửa để phát hiện mọi regression trong bộ câu hỏi này. |

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

Mỗi mức gửi 300 request. Mock giữ `MOCK_SLOW_RATE=0.03` mặc định và `MOCK_ERROR_RATE=0.01`.

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 4.37 | 194.4 | 225.3 | 1695.7 | 0.33% | PASS |
| 10 | 39.11 | 191.9 | 221.2 | 1694.4 | 0.00% | PASS |
| 50 | 106.00 | 206.5 | 296.6 | 1700.4 | 1.00% | PASS |
| 100 | 61.07 | 474.5 | 2925.1 | 3225.5 | 1.33% | FAIL — p95 |

**Nhận xét:** RPS tăng đến concurrency 50 nhưng giảm ở 100; throughput không tăng tuyến tính. Ở concurrency 100, p95 vượt SLO rõ rệt dù error rate vẫn trong ngưỡng. Tail latency do slow requests và giới hạn tài nguyên của môi trường local làm tăng p95/p99; cần benchmark lại trên hạ tầng cố định trước khi dùng làm capacity target.

### 2.2 Tail latency

300 request mỗi lần, concurrency 20. `MOCK_ERROR_RATE` giữ mặc định 1%.

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 191.4 | 219.9 | 225.0 |
| 0.03 (mặc định) | 252.8 | 226.6 | 1713.7 |
| 0.1 | 344.0 | 1686.8 | 1717.2 |

**Nhận xét:** Khi slow rate là 3%, p95 vẫn gần mức bình thường nhưng p99 tăng lên khoảng 1.7 giây. Khi slow rate đạt 10%, p95 cũng vượt 1.6 giây. Average ít thể hiện được trải nghiệm của nhóm request chậm, nên SLO cần theo dõi percentile.

Raw results: `load_v2_c1.json`, `load_v2_c10.json`, `load_v2_c50.json`, `load_v2_c100.json`, `load_v2_slow_0.json`, `load_v2_slow_0.03.json`, `load_v2_slow_0.1.json` trong `06-lab-complete/benchmark-observability/develop/reports/`.

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 ban đầu | Agent v2 sau khi sửa KB |
|---|---:|---:|---:|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 56.7 | 109.1 | 112.8 |
| Tổng cost (USD) | 0.000399 | 0.000762 | 0.000783 |
| Cost / câu đúng (USD) | 0.00039915 | 0.00003627 | 0.00003406 |
| Quality gate | FAIL (<80%) | PASS (≥80%, không regression) | PASS (≥100%, không regression) |

**Những câu v2 trả lời sai ban đầu và cách sửa:**

| ID | Keyword bị thiếu | Đã sửa |
|---|---|---|
| `security-02` | `token`, `hết hạn`, `chữ ký` | Thêm KB giải thích JWT là token có chữ ký và thời hạn hết hạn, phân biệt với API key. |
| `scaling-03` | `cpu`, `memory`, `custom metrics` | Thêm KB về các chỉ số Kubernetes HPA dùng để scale pod. |

Sau khi cập nhật `develop/utils/mock_llm.py`, lần eval cuối đạt **23/23**, quality gate với `--min-accuracy 1.0` PASS và không có regression so với `eval_v2.json`.

**Trade-off:** v2 ban đầu cải thiện accuracy 87 điểm phần trăm so với v1, nhưng gần gấp đôi tổng chi phí và dùng nhiều token hơn. Do trả lời đúng nhiều hơn, cost/câu đúng giảm từ `$0.00039915` xuống `$0.00003627`. Sau khi bổ sung KB, v2 đạt 100% trên golden dataset; đây là kết quả của bộ 23 câu này, không đại diện cho mọi câu hỏi ngoài dataset.

**Quality gate trong CI:** chạy eval sau khi agent sẵn sàng; dùng exit code của lệnh để quyết định job. `run_eval.py` trả exit code 1 nếu accuracy thấp hơn ngưỡng hoặc có regression, nhờ đó CI có thể fail và chặn merge:

```bash
python eval/run_eval.py --url http://localhost:8002 \
  --min-accuracy 1.0 \
  --baseline reports/eval_v2.json \
  --out reports/eval_v2_fixed.json
```

Raw evals: `eval_v1.json`, `eval_v2.json`, `eval_v2_fixed.json` trong `06-lab-complete/benchmark-observability/develop/reports/`.

## 4. Observability stack (production)

### 4.1 Dashboard và tracing

- [Grafana khi có tải](screenshots/grafana-dashboard.png): ở thí nghiệm lỗi/chậm, traffic khoảng 9.9 req/s, error rate 20.60%, p95 khoảng 1.90 s, avg trên biểu đồ khoảng 0.55 s. Khoảng cách giữa avg và p95 cho thấy nhóm request chậm bị che bởi trung bình. Panel theo instance cho thấy Nginx chia traffic tương đối đều cho 2 agent. Input tokens/s lớn hơn output tokens/s vì prompt chứa câu hỏi và context, còn câu trả lời ngắn hơn. `GET /metrics` qua Nginx trả 404 để không công khai metrics; Prometheus scrape trực tiếp agent trong mạng Docker.
- [Jaeger trace chậm](screenshots/jaeger-slow-trace.png): `989a951a9d5f660da32af233f1b5c561`, tổng 1713.1 ms. Span `chat mock-llm-small` mất 1694.8 ms (~98.9%); retrieval chỉ 16.3 ms. Nút thắt nằm ở mock LLM.
- [Jaeger trace lỗi](screenshots/jaeger-error-trace.png): `5b75b30986affa64e64538c9053b8341`, HTTP 503; span `chat mock-llm-small` có event `exception` với lỗi upstream giả lập.

Log JSON đối chiếu với trace chậm:

```json
{"ts":"2026-11-26T13:51:21.172492+00:00","level":"INFO","service":"observable-agent","instance":"9367611a9062","event":"llm_call","trace_id":"989a951a9d5f660da32af233f1b5c561","span_id":"cc0cae4238dbb808","request_id":"388ef8fe7774","model":"mock-llm-small","agent_version":"v2","input_tokens":95,"output_tokens":55,"cost_usd":4.7e-05,"llm_ms":1694.4}
```

Log JSON đối chiếu với trace lỗi:

```json
{"ts":"2026-11-26T13:50:38.546092+00:00","level":"INFO","service":"observable-agent","instance":"be1a55100853","event":"llm_error","trace_id":"5b75b30986affa64e64538c9053b8341","span_id":"adaad2610af3cfcc","request_id":"87d17d0f76f6","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
```

### 4.2 Alerts và chaos

`promtool test rules` báo `SUCCESS`. [Ảnh Prometheus Alerts](screenshots/prometheus-alert-firing.png) cho thấy **AgentHighErrorRate** và **AgentHighLatencyP95** cùng firing khi chạy Locust 30 users, ramp-up 5 users/s, với hai fault injection sau:

| Thay đổi | Alert firing | Từ lúc áp dụng cấu hình đến firing | Panel phản ánh |
|---|---|---:|---|
| `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` | 114.2 s | Error rate 20.60% |
| `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` | 170.2 s | p95 1.90 s |

Lần đo thời gian sạch bắt đầu khi cả hai alert đã `inactive`: áp dụng cấu hình lúc **14:06:52.576 UTC** ngày 26/11/2026, quan sát `AgentHighErrorRate` firing lúc **14:08:46.813 UTC** và `AgentHighLatencyP95` lúc **14:09:42.783 UTC**. Prometheus ghi `activeAt` của cả hai là **14:07:42.402 UTC**; thời gian từ lúc điều kiện bắt đầu đúng đến firing lần lượt là khoảng 64.4 s và 120.4 s, phù hợp `for: 1m` và `for: 2m`. Chênh lệch còn lại gồm thời gian khởi động agent/Locust, tạo đủ tải và chu kỳ scrape/đánh giá. Mốc thời gian và [CSV của lần chaos](benchmark-results/chaos_clean_stats.csv) được lưu cùng [thời điểm áp dụng](benchmark-results/chaos_clean_applied_at_utc.txt) và [thời điểm firing](benchmark-results/chaos_clean_firing_utc.json). Hai alert cùng firing đã được xác nhận qua API và ảnh. Benchmark scaling trước đó dùng `MOCK_ERROR_RATE=0.01` và `MOCK_SLOW_RATE=0.03`.

Nếu chuyển `AGENT_VERSION=v1`, các chỉ số hạ tầng có thể vẫn xanh dù chất lượng câu trả lời giảm. Cần chạy eval trên golden dataset và dùng quality gate để phát hiện kiểu regression này.

## 5. Benchmark scaling (production, Locust headless)

Chạy 100 users, ramp-up 10 users/s, mỗi lần 2 phút, cùng cấu hình mock mặc định. Dùng `docker compose run --no-deps` để Compose không tự tạo thêm agent ngoài số instance cần đo.

| Số instance | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---:|---:|---:|---:|---:|---:|
| 1 | 64.19 | 190 | 280 | 1700 | 76/7644 (0.99%) |
| 3 | 62.05 | 190 | 1500 | 2500 | 68/7379 (0.92%) |

Số liệu là dòng `Aggregated` trong [scale_1_stats.csv](benchmark-results/scale_1_stats.csv) và [scale_3_stats.csv](benchmark-results/scale_3_stats.csv). Riêng `/ask`, p95 là 290 ms ở 1 agent và 1700 ms ở 3 agent. Trong phép đo này, scale lên 3 không tăng RPS và p95 xấu đi. Mock LLM có tail latency riêng, còn CPU/memory/điều phối Docker trên cùng máy local có thể tạo tranh chấp tài nguyên; chưa có phép đo tài nguyên đủ để quy nguyên nhân chính xác. Không dùng hai lần chạy này làm capacity target cho production.

## 6. Kết luận

CP7 cho thấy p95/p99 phản ánh tail latency rõ hơn average, v2 tăng chất lượng nhờ retrieval/KB, và quality gate chặn được regression trên golden dataset. CP8 xác định mock LLM là nguồn chính của trace chậm; metrics, trace và log cùng `trace_id` giúp lần từ tín hiệu tổng hợp đến request cụ thể. Khi triển khai thật, nên bổ sung metric và alert cho lỗi Nginx/load balancer để nhìn thấy cả lỗi 502/504 chưa đi vào agent, cùng eval định kỳ để theo dõi chất lượng câu trả lời.
