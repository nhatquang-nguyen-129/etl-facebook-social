# CLAUDE.md — ETL Facebook Social (Page organic)

> Giao tiếp với người dùng bằng **tiếng Việt**. Code, tên biến, docstring, log, commit message và `docs/` bằng tiếng Anh.

## Mục tiêu

Pipeline ETL **khép kín trên GCP** lấy dữ liệu **organic của Facebook Page** (Page insights, bài đăng, post insights) qua Graph API, ghi vào BigQuery và materialize bằng dbt thành các bảng **mart** — làm nguồn dữ liệu cho SaaS dashboard nội bộ.

Repo này là **một trong nhiều repo ETL** (mỗi nguồn dữ liệu một repo: `etl-facebook-ads`, `etl-tiktok-ads`, …) và **dùng chung khung cấu trúc với `etl-facebook-ads`**. Khi sửa cấu trúc, ưu tiên giữ đồng bộ với repo đó.

## Vị trí trong hệ thống

```
Cloud Scheduler → Cloud Run Job (repo này) → Graph API → BigQuery raw → dbt → BigQuery mart
                                                                                │ chỉ đọc
                                                                     SaaS dashboard (repo riêng)
```

- Dữ liệu đi **một chiều**: repo này ghi mart, SaaS chỉ đọc. SaaS không gọi/điều khiển ETL.
- Brand, user, phân quyền, chiến dịch nội bộ, tag bài đăng **thuộc về SaaS**, không nằm ở đây.
- **Bảng mart là data contract** với SaaS: không đổi tên/xoá cột, không đổi grain khi chưa thống nhất.

## Trong phạm vi

- Page metadata (snapshot hằng ngày → lịch sử follower), Page insights theo ngày.
- Bài đăng + metric lifetime lưu dạng **snapshot theo `snapshot_date`**, làm mới các bài trong `POST_LOOKBACK_DAYS` (mặc định 28) ngày.
- Backfill theo khoảng ngày; chạy định kỳ bằng Cloud Run Job + Cloud Scheduler.

## Ngoài phạm vi

- Facebook Ads (repo `etl-facebook-ads`), Instagram, TikTok, các nguồn khác.
- Mọi thao tác ghi lên Facebook; scraping.
- Web app / dashboard / logic chiến dịch (repo SaaS).

## Cấu trúc repo

```
main.py                 # entrypoint production: env COMPANY, PROJECT, DEPARTMENT, ACCOUNT, MODE
auth/                   # package rỗng (giữ giống etl-facebook-ads)
dags/                   # dags_facebook_social (điều phối), _dags_page_insights, _dags_post_insights
etl/                    # extract_* / transform_* / load_* — mỗi file đúng một hàm cho một entity
plugins/                # google_bigquery.internalGoogleBigqueryLoader (copy từ etl-facebook-ads, giữ đồng bộ)
backfill/               # backfill_facebook_social.py --start_date --end_date
dbt/                    # stg (ephemeral) → int (ephemeral) → mart (table, tag:mart); macros union_raw_tables, pivot_metrics
tests/                  # pytest cho transform, fixture JSON
docs/                   # tài liệu chi tiết từng phần
```

## Quy ước

- **Mỗi Page = một Cloud Run Job** (giống mỗi ad account một job ở `etl-facebook-ads`).
- **Secret:** `{COMPANY}_secret_all_facebook_token_access_system` (System User token của Portfolio công ty tổng — các công ty con share partner access) và `{COMPANY}_secret_{DEPARTMENT}_facebook_page_id_{ACCOUNT}`. Token không bao giờ được in ra log.
- Token System User được đổi sang **Page access token** lúc chạy (`extract_page_token`).
- **Raw:** `{PROJECT}.{COMPANY}_dataset_facebook_social_raw.{COMPANY}_table_facebook_social_{DEPARTMENT}_{ACCOUNT}_{entity}` — một bảng / page / entity, **partition theo ngày**, không chia bảng theo tháng.
- Mỗi dòng raw có cột `department`, `account` tường minh — dbt **không** tách tên bảng để suy ra.
- Insights lưu **long format** `(metric, value, value_breakdown)` → thêm/bớt metric không đổi schema; dbt pivot theo `vars.page_metrics` / `vars.post_metrics`.
- **Mart:** dataset `{COMPANY}_dataset_facebook_social_mart`, bảng `{COMPANY}_table_facebook_social_all_all_page_insights` và `..._post_performance`.
- Load luôn **UPSERT idempotent** (xem bảng khoá trong `docs/etl.md`); dbt chạy **một lần** cuối DAG (`tag:mart`).
- Lỗi mang cờ `retryable`; chỉ lỗi `retryable=True` được retry, vòng retry viết trực tiếp trong DAG.
- Thời gian lưu UTC; quy đổi `Asia/Ho_Chi_Minh` ở mart.
- **Không tạo file utils / helper / file `.py` phụ** (giống repo tham chiếu). Mỗi hàm extract **tự khởi tạo** `FacebookSession` + `FacebookAdsApi` và **tự xử lý lỗi** ngay trong thân hàm; `main.py` / backfill tự gọi Secret Manager; DAG tự viết vòng retry và chuỗi direction. Chấp nhận lặp code để mỗi file đọc độc lập được.
- Style code theo `etl-facebook-ads`: docstring `Principles`, log có prefix `[MAIN]/[DAGS]/[EXTRACT]/[TRANSFORM]/[LOADER]/[PLUGIN]/[DBT]` kèm emoji.
- Unit test không gọi API thật.

## Lưu ý Graph API

- Meta thường **deprecate metric** Page/Post Insights → kiểm tra tài liệu đúng phiên bản trước khi thêm metric; metric lỗi (code 100) được bỏ qua kèm cảnh báo. Có thể pin version qua env `API_VERSION`.
- Thêm metric: sửa danh sách trong `etl/extract_*_insights.py` **và** `vars` trong `dbt/dbt_project.yml`.
- Post insights chỉ trả giá trị lifetime **hiện tại** → không dựng lại được snapshot quá khứ khi backfill.

## Git, versioning & commit

### Branch

- Mỗi major version có một branch phát triển `branch_{X}x` (hiện tại: `branch_1x`). Không commit thẳng lên `main`.
- `main` = production; chỉ nhận code đã ổn định từ `branch_{X}x`.

### Versioning `X.Y.Z` (bắt đầu từ `1.0.0`)

| Phần | Tăng khi | Ví dụ | Reset |
|---|---|---|---|
| `X` (major) | Thay đổi **lớn về kiến trúc**: đổi cấu trúc raw/mart, đổi data contract với SaaS, đổi cơ chế auth/orchestration | `1.4.2 → 2.0.0` | `Y = 0`, `Z = 0`, mở branch mới `branch_{X}x` |
| `Y` (minor) | Thay đổi **vừa về tính năng**: thêm entity/metric/mart, thêm MODE, thêm bước DAG | `1.4.2 → 1.5.0` | `Z = 0` |
| `Z` (patch) | **Sửa lỗi nhỏ**, không đổi tính năng | `1.4.2 → 1.4.3` | – |

- Nguồn version duy nhất: tag image trong `cloudbuild.yaml` (`_IMAGE: .../etl-facebook-social/vX.Y.Z`).
- Khi phát hành lên `main`: cập nhật `cloudbuild.yaml` và gắn git tag `vX.Y.Z`.

### Commit message

- **Đúng một câu tiếng Anh hoàn chỉnh**, **bắt đầu bằng động từ ở thì quá khứ** (Added, Updated, Fixed, Refactored, Removed, Renamed, Moved…).
- **Không dùng bất kỳ dấu câu nào**: không dấu phẩy, chấm, chấm phẩy, hai chấm, gạch nối, ngoặc, không có dấu chấm cuối câu. Không dùng tiền tố kiểu `feat:` / `fix:`.
- Nối các ý bằng từ nối như `and`, `with`, `for`, `to`, `in`, `from`.
- Không viết tên file có dấu chấm (vd. `dbt_project.yml`) — mô tả bằng chữ (vd. `dbt project config`).
- Một commit = một thay đổi có ý nghĩa; nếu câu cần quá nhiều `and` thì tách commit.
- **Không thêm bất kỳ dòng trailer nào** (kể cả `Co-Authored-By` ghi credit Claude) — message chỉ gồm đúng một câu.

Ví dụ đúng:

```
Added page insights extraction with metric fallback for deprecated metrics
Fixed duplicated post snapshots when post insights retry failed post ids
Updated dbt marts to expose followers count and engagement rate for SaaS dashboard
```

Ví dụ sai:

```
feat: add page insights            # tiền tố + không phải thì quá khứ
Added page insights, post insights # dấu phẩy
Fixed bug.                         # dấu chấm + không đủ ý
Add retry logic                    # không phải thì quá khứ
```

## Việc còn mở

- [ ] Chốt danh sách metric sau khi kiểm tra với Graph API version đang dùng.
- [ ] Danh sách Page ban đầu và tên `DEPARTMENT` / `ACCOUNT` tương ứng.
- [ ] Tách `plugins/google_bigquery.py` + secret helper thành thư viện chung `etl-commons` cho các repo ETL.
- [ ] Mart snapshot bài đăng theo ngày (xu hướng tăng trưởng của từng bài) nếu dashboard cần.
