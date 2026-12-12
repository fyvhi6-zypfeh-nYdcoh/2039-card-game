# module_06：部署方案与测试计划

> 本模块定义 TNO World War 多人卡牌对战游戏从开发到生产的完整部署架构、环境配置、CI/CD 流程、监控告警及测试计划。
> 涵盖：本地开发 → Docker 测试环境 → Nginx + Gunicorn 生产环境 → GitHub Actions 自动化流水线。

---

## 1. 环境总览

| 环境 | 用途 | 访问方式 | 数据 |
|------|------|---------|------|
| **本地开发** | 单人联调 / 组件测试 | `http://localhost:5173` + `http://localhost:5000` | SQLite（开发） |
| **测试环境** | 功能 / 集成 / 压测 | 域名 `staging.tno-worldwar.example.com` | PostgreSQL + Redis |
| **生产环境** | 真实玩家流量 | 域名 `game.tno-worldwar.example.com` | PostgreSQL + Redis |

---

## 2. 本地开发环境

### 2.1 目录结构

```
tno-world-war/
├── backend/                    # Flask 后端（module_02 产物）
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── models/
│   │   ├── routes/
│   │   ├── services/
│   │   └── utils/
│   ├── migrations/             # Alembic 数据库迁移
│   ├── requirements.txt
│   └── run.py
│
├── frontend/                   # Vue 3 前端（module_05 产物）
│   ├── src/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   └── .env.development
│
├── docker-compose.dev.yml      # 开发 Docker Compose
├── .env.example               # 环境变量模板
└── Makefile
```

### 2.2 .env 示例（本地开发）

文件：`frontend/.env.development`

```env
# API
VITE_API_BASE_URL=http://localhost:5000/api
VITE_WS_URL=ws://localhost:5000/game

# 主站对接
MAIN_STATION_API=https://dev-api.tno-worldwar.example.com
MAIN_STATION_API_KEY=dev_key_xxxxx

# 调试
VITE_DEBUG=true
```

文件：`backend/.env.development`

```env
# Flask
FLASK_ENV=development
FLASK_DEBUG=1
SECRET_KEY=dev_secret_key_change_in_production

# 数据库
DATABASE_URL=postgresql://tno:dev_password@localhost:5432/tno_dev
REDIS_URL=redis://localhost:6379/0

# 主站 API（Mock 模式）
MAIN_STATION_API=https://dev-api.tno-worldwar.example.com
MAIN_STATION_API_KEY=dev_key_xxxxx
MAIN_STATION_MOCK=true          # 开发时 Mock 主站响应

# JWT
JWT_SECRET_KEY=dev_jwt_secret_key

# 日志
LOG_LEVEL=DEBUG
LOG_FILE=logs/app.log
```

### 2.3 本地启动脚本（Makefile）

```makefile
.PHONY: dev backend frontend db
dev: backend frontend

backend:
	cd backend && pip install -r requirements.txt && flask db upgrade && python run.py

frontend:
	cd frontend && npm install && npm run dev

db:
	docker compose -f docker-compose.dev.yml up -d postgres redis

migrate:
	cd backend && flask db migrate -m "Initial migration" && flask db upgrade

lint:
	cd frontend && npm run lint
	cd backend && flake8 app/ --max-line-length=120

test:
	cd backend && pytest tests/ -v
	cd frontend && npm run test
```

---

## 3. 测试环境（Docker Compose）

### 3.1 docker-compose.yml

文件：`docker-compose.yml`

```yaml
version: '3.9'

services:
  # ---- PostgreSQL ----
  postgres:
    image: postgres:16-alpine
    container_name: tno_postgres
    restart: unless-stopped
    environment:
      POSTGRES_DB: tno_staging
      POSTGRES_USER: tno
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?password required}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./backend/migrations/init_schema.sql:/docker-entrypoint-initdb.d/init.sql:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tno"]
      interval: 10s
      timeout: 5s
      retries: 5
    ports:
      - "5432:5432"
    networks:
      - tno_network

  # ---- Redis ----
  redis:
    image: redis:7-alpine
    container_name: tno_redis
    restart: unless-stopped
    command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3
    ports:
      - "6379:6379"
    networks:
      - tno_network

  # ---- Flask 后端 ----
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: tno_backend
    restart: unless-stopped
    environment:
      FLASK_ENV: staging
      DATABASE_URL: postgresql://tno:${POSTGRES_PASSWORD}@postgres:5432/tno_staging
      REDIS_URL: redis://redis:6379/0
      MAIN_STATION_API: ${MAIN_STATION_API}
      MAIN_STATION_API_KEY: ${MAIN_STATION_API_KEY}
      JWT_SECRET_KEY: ${JWT_SECRET_KEY}
      SECRET_KEY: ${SECRET_KEY}
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:5000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 40s
    ports:
      - "5000:5000"
    networks:
      - tno_network

  # ---- Vite 前端（开发模式 hot-reload）----
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    container_name: tno_frontend
    restart: unless-stopped
    environment:
      VITE_API_BASE_URL: http://localhost:5000/api
      VITE_WS_URL: ws://localhost:5000/game
    volumes:
      - ./frontend/src:/app/src:ro
      - ./frontend/public:/app/public:ro
    depends_on:
      - backend
    ports:
      - "5173:5173"
    networks:
      - tno_network

volumes:
  postgres_data:
  redis_data:

networks:
  tno_network:
    driver: bridge
```

### 3.2 后端 Dockerfile

文件：`backend/Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Gunicorn（生产 WSGI 服务器）
RUN pip install --no-cache-dir gunicorn

# 代码
COPY . .

# 数据库迁移（启动时执行）
RUN flask db upgrade || true

# 非 root 用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "4", "--threads", "2", "--worker-class", "gevent", "--worker-connections", "1000", "--timeout", "120", "app:create_app()"]
```

### 3.3 前端 Dockerfile

文件：`frontend/Dockerfile`

```dockerfile
FROM node:20-alpine AS builder

WORKDIR /app
COPY package*.json ./
RUN npm ci

COPY . .
ARG VITE_API_BASE_URL
ARG VITE_WS_URL
RUN npm run build

# 生产 Nginx
FROM nginx:1.25-alpine AS production
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

文件：`frontend/nginx.conf`

```nginx
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    # 静态资源缓存
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2|ttf|eot)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # SPA 路由 fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # API 反向代理
    location /api/ {
        proxy_pass http://backend:5000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;
    }

    # WebSocket 反向代理
    location /game {
        proxy_pass http://backend:5000/game;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }
}
```

---

## 4. 生产环境架构

### 4.1 架构拓扑

```
                          ┌─────────────────┐
                          │   CDN / WAF     │
                          │ (Cloudflare等)  │
                          └───────┬─────────┘
                                  │
                          ┌───────▼─────────┐
                          │  Nginx (SLB)    │  ← TLS 终止
                          │  反向代理 + 静态 │
                          └──┬──────────┬──┘
                             │          │
              ┌──────────────▼──┐   ┌───▼──────────────┐
              │  静态文件服务    │   │  API / WS 转发   │
              │  (Nginx)        │   │  (upstream)      │
              │                 │   │                  │
              │  /api/* → backend │ │ /game → backend  │
              │  /    → dist/     │ │                  │
              └─────────────────┘   └───┬──────────────┘
                                         │
                    ┌────────────────────┼────────────────────┐
                    │                    │                    │
              ┌─────▼─────┐        ┌──────▼──────┐      ┌──────▼──────┐
              │  Flask ×4 │        │  Flask ×4   │      │  Flask ×4   │
              │ (Gunicorn)│        │ (Gunicorn)  │      │ (Gunicorn)  │
              └─────┬─────┘        └──────┬──────┘      └──────┬──────┘
                    │                    │                    │
              ┌─────┴────────────────────┴────────────────────┴─────┐
              │                    Redis Cluster (3节点)              │
              │                (pub/sub + 战斗状态缓存)               │
              └─────┬────────────────────┬────────────────────┬───────┘
                    │                    │                    │
              ┌─────▼─────┐        ┌──────▼──────┐      ┌──────▼──────┐
              │ PostgreSQL│        │ PostgreSQL │      │ PostgreSQL │
              │  Primary   │◄──Streaming──► │ Replica  │    Replica  │
              └───────────┘        └─────────────┘      └─────────────┘
```

### 4.2 Nginx 生产配置

文件：`/etc/nginx/sites-available/tno-worldwar`

```nginx
# upstream 定义
upstream tno_backend {
    least_conn;                       # 最小连接负载均衡
    server 10.0.1.11:5000 weight=1 max_fails=3 fail_timeout=30s;
    server 10.0.1.12:5000 weight=1 max_fails=3 fail_timeout=30s;
    server 10.0.1.13:5000 weight=1 max_fails=3 fail_timeout=30s;
    server 10.0.1.14:5000 weight=1 max_fails=3 fail_timeout=30s;
    keepalive 64;                      # 长连接复用
}

server {
    listen 443 ssl http2;
    server_name game.tno-worldwar.example.com;

    # TLS 证书
    ssl_certificate     /etc/nginx/ssl/fullchain.pem;
    ssl_certificate_key /etc/nginx/ssl/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;
    ssl_ciphers         ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256;
    ssl_prefer_server_ciphers on;
    ssl_session_cache   shared:SSL:10m;
    ssl_session_timeout 1d;

    # 安全头
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload" always;
    add_header X-Frame-Options        DENY always;
    add_header X-Content-Type-Options nosniff always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; connect-src 'self' wss: https:; font-src 'self';" always;

    # Gzip
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css application/json application/javascript image/svg+xml;

    # 静态文件
    root /var/www/tno/dist;
    index index.html;

    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff2|ttf|eot|webp)$ {
        expires 1y;
        add_header Cache-Control "public, immutable";
        access_log off;
    }

    # SPA fallback
    location / {
        try_files $uri $uri/ /index.html;
    }

    # API
    location /api/ {
        proxy_pass         http://tno_backend/api/;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_set_header   X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header   X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
        proxy_connect_timeout 10s;
    }

    # WebSocket
    location /game {
        proxy_pass         http://tno_backend/game;
        proxy_http_version 1.1;
        proxy_set_header   Upgrade $http_upgrade;
        proxy_set_header   Connection "upgrade";
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }

    # 健康检查
    location /health {
        access_log off;
        return 200 "OK";
    }
}

# HTTP → HTTPS 重定向
server {
    listen 80;
    server_name game.tno-worldwar.example.com;
    return 301 https://$host$request_uri;
}
```

### 4.3 Gunicorn 配置

文件：`backend/gunicorn_config.py`

```python
import multiprocessing
import os

# 并发 workers = CPU 核心数 × 2 + 1（推荐）
workers = multiprocessing.cpu_count() * 2 + 1

# 使用 gevent 协程 worker（处理长连接 / WebSocket）
worker_class = 'gevent'
worker_connections = 1000

# 超时
timeout = 120
keepalive = 5
graceful_timeout = 30

# 日志
accesslog = '/var/log/tno/access.log'
errorlog  = '/var/log/tno/error.log'
loglevel  = os.environ.get('LOG_LEVEL', 'info')

# 进程名
proc_name = 'tno-backend'

# 绑定
bind = '0.0.0.0:5000'

# 最大请求数（防止内存泄漏）
max_requests = 2000
max_requests_jitter = 200

# 预加载应用（共享内存，减少内存占用）
preload_app = True
```

---

## 5. 数据库迁移（Alembic）

### 5.1 Alembic 配置

文件：`backend/alembic.ini`（节选）

```ini
[alembic]
script_location = migrations
sqlalchemy.url = postgresql://tno:password@localhost:5432/tno_prod

[loggers]
keys = root,sqlalchemy,alembic

[handlers]
keys = console

[formatters]
keys = generic

[logger_root]
level = WARN
handlers = console
qualname =

[logger_sqlalchemy]
level = WARN
handlers =
qualname = sqlalchemy.engine

[logger_alembic]
level = INFO
handlers =
qualname = alembic
```

### 5.2 迁移脚本命名规范

```
migrations/
├── versions/
│   ├── 001_initial_schema.py
│   ├── 002_add_cards_table.py
│   ├── 003_add_battle_log_table.py
│   └── 004_add_pack_guarantee.py
└── env.py
```

### 5.3 生产部署迁移流程

```bash
# 1. CI 阶段执行 dry-run（不实际运行）
alembic upgrade --sql > migration.sql

# 2. DBA 审查 SQL
# 3. 人工批准后，执行实际迁移
alembic upgrade head

# 4. 回滚（如需）
alembic downgrade -1
```

> **重要**：所有生产 DDL 操作必须经过 DBA 审核，禁止应用直接执行含 `DROP COLUMN` / `DROP TABLE` 的迁移。

---

## 6. CI/CD 流程（GitHub Actions）

### 6.1 工作流文件

文件：`.github/workflows/ci-cd.yml`

```yaml
name: TNO World War CI/CD

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main]

env:
  NODE_VERSION: '20'
  PYTHON_VERSION: '3.11'
  REGISTRY: ghcr.io

jobs:
  # ============================================================
  # Job 1: 前端构建 + 测试
  # ============================================================
  frontend:
    name: Frontend Build & Test
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: frontend

    steps:
      - uses: actions/checkout@v4

      - name: Setup Node.js ${{ env.NODE_VERSION }}
        uses: actions/setup-node@v4
        with:
          node-version: ${{ env.NODE_VERSION }}
          cache: 'npm'
          cache-dependency-path: frontend/package-lock.json

      - name: Install dependencies
        run: npm ci

      - name: Type check
        run: npm run type-check

      - name: ESLint
        run: npm run lint

      - name: Vitest unit tests
        run: npm run test -- --coverage

      - name: Build
        env:
          VITE_API_BASE_URL: ${{ secrets.VITE_API_BASE_URL }}
          VITE_WS_URL: ${{ secrets.VITE_WS_URL }}
        run: npm run build

      - name: Upload build artifacts
        uses: actions/upload-artifact@v4
        with:
          name: frontend-dist
          path: frontend/dist
          retention-days: 7

  # ============================================================
  # Job 2: 后端测试
  # ============================================================
  backend:
    name: Backend Test
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: backend

    services:
      postgres:
        image: postgres:16
        env:
          POSTGRES_DB: tno_test
          POSTGRES_USER: tno
          POSTGRES_PASSWORD: tno_test_password
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
        ports:
          - 5432:5432

      redis:
        image: redis:7-alpine
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 3
        ports:
          - 6379:6379

    steps:
      - uses: actions/checkout@v4

      - name: Setup Python ${{ env.PYTHON_VERSION }}
        uses: actions/setup-python@v5
        with:
          python-version: ${{ env.PYTHON_VERSION }}
          cache: 'pip'
          cache-dependency-path: backend/requirements.txt

      - name: Install dependencies
        run: pip install -r requirements.txt
        # 测试依赖
        pip install pytest pytest-cov pytest-asyncio httpx fakeredis

      - name: Database migrations
        env:
          DATABASE_URL: postgresql://tno:tno_test_password@localhost:5432/tno_test
        run: |
          flask db upgrade || true

      - name: Run tests
        env:
          DATABASE_URL: postgresql://tno:tno_test_password@localhost:5432/tno_test
          REDIS_URL: redis://localhost:6379/0
          MAIN_STATION_API_KEY: test_key
          MAIN_STATION_MOCK: "true"
          JWT_SECRET_KEY: test_jwt_secret
        run: pytest tests/ -v --cov=app --cov-report=xml --cov-report=html

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          files: backend/coverage.xml
          fail_ci_if_error: true
          token: ${{ secrets.CODECOV_TOKEN }}

  # ============================================================
  # Job 3: 安全扫描
  # ============================================================
  security:
    name: Security Scan
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Trivy vulnerability scanner (frontend)
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: 'fs'
          scan-ref: frontend
          format: 'sarif'
          output: 'trivy-results.sarif'
        continue-on-error: true

      - name: Trivy vulnerability scanner (backend)
        uses: aquasecurity/trivy-action@master
        with:
          scan-type: 'fs'
          scan-ref: backend
          format: 'sarif'
          output: 'trivy-results.sarif'
        continue-on-error: true

      - name: Upload SARIF to GitHub Security
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: 'trivy-results.sarif'
        continue-on-error: true

  # ============================================================
  # Job 4: 部署到 Staging（仅 main 分支触发）
  # ============================================================
  deploy-staging:
    name: Deploy to Staging
    runs-on: ubuntu-latest
    needs: [frontend, backend]
    if: github.ref == 'refs/heads/main' && github.event_name == 'push'
    environment: staging

    steps:
      - uses: actions/checkout@v4

      - name: Download frontend build
        uses: actions/download-artifact@v4
        with:
          name: frontend-dist
          path: frontend/dist

      - name: Deploy to staging server
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.STAGING_HOST }}
          username: ${{ secrets.STAGING_USER }}
          key: ${{ secrets.STAGING_SSH_KEY }}
          script: |
            cd /opt/tno-worldwar
            docker compose pull
            docker compose up -d --build
            docker image prune -f

  # ============================================================
  # Job 5: 部署到 Production（需手动审批）
  # ============================================================
  deploy-production:
    name: Deploy to Production
    runs-on: ubuntu-latest
    needs: [frontend, backend]
    if: github.ref == 'refs/heads/main' && github.event_name == 'push'
    environment:
      name: production
      url: https://game.tno-worldwar.example.com
    # 生产部署需要 GitHub Environment Protection Rules 审批
    # 配置路径：Settings → Environments → production

    steps:
      - uses: actions/checkout@v4

      - name: Download frontend build
        uses: actions/download-artifact@v4
        with:
          name: frontend-dist
          path: frontend/dist

      - name: Deploy to production server
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.PROD_HOST }}
          username: ${{ secrets.PROD_USER }}
          key: ${{ secrets.PROD_SSH_KEY }}
          script: |
            cd /opt/tno-worldwar
            docker compose -f docker-compose.prod.yml pull
            docker compose -f docker-compose.prod.yml up -d --build
            docker image prune -f
```

### 6.2 环境变量配置（GitHub Secrets）

| Secret 名称 | 说明 | 示例 |
|------------|------|------|
| `VITE_API_BASE_URL` | 前端 API 地址 | `https://game.tno-worldwar.example.com/api` |
| `VITE_WS_URL` | WebSocket 地址 | `wss://game.tno-worldwar.example.com/game` |
| `STAGING_HOST` | Staging 服务器 IP | `1.2.3.4` |
| `STAGING_USER` | Staging SSH 用户 | `deploy` |
| `STAGING_SSH_KEY` | Staging SSH 私钥 | `-----BEGIN OPENSSH...` |
| `PROD_HOST` | 生产服务器 IP | `5.6.7.8` |
| `PROD_USER` | 生产 SSH 用户 | `deploy` |
| `PROD_SSH_KEY` | 生产 SSH 私钥 | `-----BEGIN OPENSSH...` |
| `POSTGRES_PASSWORD` | 数据库密码 | `secure_pg_password` |
| `JWT_SECRET_KEY` | JWT 密钥 | `secure_jwt_secret` |
| `CODECOV_TOKEN` | Codecov 上传 Token | `xxx` |

---

## 7. 主站 API 对接配置

### 7.1 环境变量

文件：`backend/.env`

```env
# 主站对接
MAIN_STATION_API=https://api.tno-worldwar.example.com
MAIN_STATION_API_KEY=your_api_key_here
MAIN_STATION_TIMEOUT=5              # 超时秒数
MAIN_STATION_MAX_RETRIES=3          # 最大重试次数

# 对账
RECONCILIATION_ENABLED=true
RECONCILIATION_INTERVAL_MINUTES=60  # 每60分钟对账一次
```

### 7.2 主站对接服务封装

文件：`backend/app/services/main_station.py`

```python
import logging
from typing import Any
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)


class MainStationError(Exception):
    """主站 API 错误基类"""
    def __init__(self, code: int, message: str):
        self.code = code
        self.message = message
        super().__init__(f"[{code}] {message}")


class MainStationService:
    """主站 API 客户端封装"""

    def __init__(self, api_base: str, api_key: str, timeout: int = 5):
        self._client = httpx.AsyncClient(
            base_url=api_base,
            headers={"X-API-Key": api_key, "Content-Type": "application/json"},
            timeout=timeout,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.NetworkError)),
        reraise=True,
    )
    async def deduct_balance(self, user_id: int, amount: int, order_id: str) -> dict[str, Any]:
        """
        扣款接口（幂等，依赖 order_id 防重）
        :param user_id: 主站 user_id
        :param amount: 扣款金额（万黑元）
        :param order_id: 幂等订单号（格式：GAME_PURCHASE_{timestamp}_{uuid}）
        :return: {"code": 0, "message": "...", "data": {...}}
        """
        payload = {"user_id": user_id, "amount": amount, "order_id": order_id}
        try:
            resp = await self._client.post("/api/v1/deduct", json=payload)
            data = resp.json()
            if data.get("code") != 0:
                raise MainStationError(data.get("code", -1), data.get("message", "未知错误"))
            return data
        except httpx.HTTPStatusError as e:
            logger.error(f"[MainStation] HTTP {e.response.status_code}: {e.response.text}")
            raise
        except (httpx.TimeoutException, httpx.NetworkError) as e:
            logger.warning(f"[MainStation] 网络异常: {e}")
            raise

    async def verify_token(self, platform_token: str) -> dict[str, Any]:
        """验证平台 Token，获取 user_id"""
        resp = await self._client.get(
            "/api/v1/auth/verify",
            params={"token": platform_token},
        )
        data = resp.json()
        if data.get("code") != 0:
            raise MainStationError(data.get("code", -1), data.get("message", "验证失败"))
        return data.get("data", {})

    async def close(self) -> None:
        await self._client.aclose()
```

### 7.3 游戏侧本地扣款 + 异步对账

文件：`backend/app/services/game_balance.py`

```python
"""
游戏侧经济服务：
1. 游戏本地先扣款（乐观更新，Redis 锁）
2. 异步调用主站扣款 API
3. 对账：定时检查本地 vs 主站记录，超时未确认则告警
"""

import asyncio
import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.balance import BalanceTransaction, TransactionStatus
from app.services.main_station import MainStationService, MainStationError

logger = logging.getLogger(__name__)


class GameBalanceService:
    """游戏本地经济 + 对账"""

    def __init__(
        self,
        session: AsyncSession,
        redis,
        main_station: MainStationService,
        timeout_seconds: int = 10,
    ):
        self._session    = session
        self._redis      = redis
        self._ms         = main_station
        self._timeout    = timeout_seconds

    async def local_deduct(self, user_id: int, amount: int, order_id: str) -> bool:
        """
        本地扣款（Redis 分布式锁 + 数据库写入）
        返回 True = 成功，返回 False = 本地余额不足或锁冲突
        """
        lock_key = f"deduct_lock:{user_id}"
        locked = await self._redis.set(lock_key, order_id, nx=True, ex=self._timeout)
        if not locked:
            logger.warning(f"[Deduct] User {user_id} lock conflict, order={order_id}")
            return False

        try:
            # 乐观扣款（Redis）
            new_balance = await self._redis.decrby(f"balance:{user_id}", amount)
            if new_balance < 0:
                # 余额不足，回滚 Redis
                await self._redis.incrby(f"balance:{user_id}", amount)
                return False

            # 写入交易记录
            tx = BalanceTransaction(
                user_id=user_id,
                order_id=order_id,
                amount=-amount,
                status=TransactionStatus.PENDING,
                created_at=datetime.utcnow(),
            )
            self._session.add(tx)
            await self._session.commit()

            # 异步触发主站扣款（不阻塞）
            asyncio.create_task(self._sync_deduct(user_id, amount, order_id))
            return True
        finally:
            await self._redis.delete(lock_key)

    async def _sync_deduct(self, user_id: int, amount: int, order_id: str) -> None:
        """异步同步主站扣款"""
        try:
            await self._ms.deduct_balance(user_id, amount, order_id)
            await self._confirm_transaction(order_id)
            logger.info(f"[Reconcile] SUCCESS order={order_id}")
        except MainStationError as e:
            await self._fail_transaction(order_id, str(e))
            # 补偿：退还本地余额
            await self._compensate(user_id, amount)
            logger.error(f"[Reconcile] FAILED order={order_id}, compensated: {e}")
        except Exception as e:
            logger.exception(f"[Reconcile] UNEXPECTED order={order_id}: {e}")

    async def _confirm_transaction(self, order_id: str) -> None:
        stmt = (
            select(BalanceTransaction)
            .where(BalanceTransaction.order_id == order_id)
        )
        tx = (await self._session.execute(stmt)).scalar_one_or_none()
        if tx:
            tx.status = TransactionStatus.CONFIRMED
            await self._session.commit()

    async def _fail_transaction(self, order_id: str, reason: str) -> None:
        stmt = (
            select(BalanceTransaction)
            .where(BalanceTransaction.order_id == order_id)
        )
        tx = (await self._session.execute(stmt)).scalar_one_or_none()
        if tx:
            tx.status = TransactionStatus.FAILED
            tx.fail_reason = reason
            await self._session.commit()

    async def _compensate(self, user_id: int, amount: int) -> None:
        """补偿：退还本地余额"""
        await self._redis.incrby(f"balance:{user_id}", amount)
        # 记录补偿日志（需人工审核）
        logger.warning(f"[Compensate] user={user_id} amount={amount} restored")

    async def check_pending_reconciliation(self) -> list[BalanceTransaction]:
        """定时任务：查找超时未确认的 PENDING 交易"""
        timeout_threshold = datetime.utcnow() - timedelta(seconds=self._timeout)
        stmt = (
            select(BalanceTransaction)
            .where(
                BalanceTransaction.status == TransactionStatus.PENDING,
                BalanceTransaction.created_at < timeout_threshold,
            )
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
```

### 7.4 告警阈值配置

| 指标 | 告警阈值 | 动作 |
|------|---------|------|
| 主站扣款超时率 | > 3% | 告警 + 人工介入 |
| JWT 验证失败率 | > 5% | 告警 + 降级到缓存模式 |
| 游戏内经济异常（黑元通胀） | 月通胀 > 5% | 暂停大额购买 + 告警 |
| 战斗匹配延迟 P99 | > 10s | 扩容 + 告警 |
| WebSocket 连接错误率 | > 5% | 告警 |
| 对账失败交易数 | > 0 | 立即告警 |

---

## 8. 日志方案

### 8.1 日志架构

- **格式**：JSON（结构化，便于 ELK / Loki 解析）
- **输出**：stdout（容器标准输出，收集到 Loki / CloudWatch）
- **级别**：DEBUG / INFO / WARNING / ERROR / CRITICAL

### 8.2 JSON 日志格式

文件：`backend/app/logging_config.py`

```python
import logging
import sys
import json
from datetime import datetime

class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level":     record.levelname,
            "logger":    record.name,
            "message":   record.getMessage(),
            "module":    record.module,
            "function":  record.funcName,
            "line":      record.lineno,
        }
        # 附加额外字段
        if hasattr(record, "user_id"):
            log_obj["user_id"] = record.user_id
        if hasattr(record, "order_id"):
            log_obj["order_id"] = record.order_id
        if record.exc_info:
            log_obj["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(log_obj)

def setup_logging(log_level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    # 降低第三方库日志噪音
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("gevent").setLevel(logging.WARNING)
```

### 8.3 关键日志点

```python
# 扣款
logger.info("Deduct requested", extra={"user_id": user_id, "amount": amount, "order_id": order_id})
logger.warning("Deduct timeout", extra={"order_id": order_id, "timeout_s": elapsed})
logger.error("Deduct failed after retries", extra={"order_id": order_id, "error": str(e)})

# 战斗
logger.info("Match found", extra={"battle_id": bid, "p1": uid1, "p2": uid2})
logger.info("Battle end", extra={"battle_id": bid, "winner": winner, "turns": n_turns})

# JWT
logger.warning("JWT verify failed", extra={"user_id": uid, "reason": "expired"})
```

---

## 9. WebSocket 部署注意事项

### 9.1 Nginx WebSocket 代理限制

Nginx 默认关闭 WebSocket 升级（`Upgrade` 头），必须在 location 块中显式配置：

```nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

`proxy_read_timeout` 和 `proxy_send_timeout` 至少设为 `86400s`（1天），因为 WebSocket 长连接可能维持数小时。

### 9.2 Gunicorn + gevent 协程模型

WebSocket 连接需要长连接和事件驱动，Gunicorn 必须配合 `gevent` worker 使用：

```bash
gunicorn --worker-class gevent ...
```

禁止使用 `sync` worker（每个请求阻塞一个进程，很快耗尽）。

### 9.3 水平扩展注意事项

- **Redis Pub/Sub** 负责跨进程广播（如战斗状态通知），所有 Flask 实例连接到同一个 Redis 集群。
- **Sticky Session**：Nginx 负载均衡 WebSocket 时，建议使用 `ip_hash` 或添加 `sticky` cookie 保证同一客户端路由到同一后端实例（减少跨实例消息延迟）。
- **连接数上限**：每个 gevent worker 默认 1000 连接，可通过 `--worker-connections` 调整。

---

## 10. 监控与告警

### 10.1 监控指标（Prometheus + Grafana）

| 指标名 | 类型 | 说明 |
|--------|------|------|
| `tno_http_requests_total` | Counter | HTTP 请求总数（按 path/method/status） |
| `tno_http_request_duration_seconds` | Histogram | 请求延迟分布 |
| `tno_websocket_connections_active` | Gauge | 当前活跃 WebSocket 连接数 |
| `tno_battle_active_total` | Gauge | 当前进行中的战斗数 |
| `tno_deduct_success_total` | Counter | 扣款成功数 |
| `tno_deduct_failed_total` | Counter | 扣款失败数（含 reason label） |
| `tno_deduct_timeout_total` | Counter | 扣款超时数 |
| `tno_jwt_verify_failed_total` | Counter | JWT 验证失败数 |
| `tno_match_duration_seconds` | Histogram | 匹配耗时 |
| `tno_player_balance_gauge` | Gauge | 玩家余额分布（采样） |
| `tno_reconcile_pending` | Gauge | 待对账交易数 |
| `tno_reconcile_failed` | Gauge | 对账失败数 |

### 10.2 Prometheus 配置（Flask 端）

文件：`backend/app/metrics.py`

```python
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from flask import Response

# 定义指标
http_requests = Counter(
    'tno_http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status'],
)
request_duration = Histogram(
    'tno_http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint'],
    buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)
deduct_success = Counter('tno_deduct_success_total', 'Successful deductions', ['order_type'])
deduct_failed  = Counter('tno_deduct_failed_total', 'Failed deductions', ['reason'])
jwt_failed     = Counter('tno_jwt_verify_failed_total', 'JWT verify failures')
reconcile_pending = Gauge('tno_reconcile_pending', 'Pending reconciliation transactions')

# Flask 指标端点
@bp.route('/metrics')
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
```

### 10.3 Alertmanager 告警规则（PrometheusRule）

```yaml
groups:
  - name: tno_alerts
    rules:
      # 主站扣款超时率 > 3%
      - alert: DeductTimeoutRateHigh
        expr: |
          rate(tno_deduct_timeout_total[5m]) /
          rate(tno_deduct_success_total[5m]) > 0.03
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "主站扣款超时率超过 3%"
          description: "当前超时率: {{ $value | humanizePercentage }}"

      # JWT 验证失败率 > 5%
      - alert: JwtFailureRateHigh
        expr: |
          rate(tno_jwt_verify_failed_total[5m]) /
          (rate(tno_jwt_verify_failed_total[5m]) + rate(tno_http_requests_total{endpoint="/api/v1/auth/verify"}[5m])) > 0.05
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "JWT 验证失败率超过 5%"

      # 待对账交易 > 0（立即告警）
      - alert: ReconciliationPending
        expr: tno_reconcile_pending > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "存在未对账交易 {{ $value }} 条"

      # WebSocket 连接错误率 > 5%
      - alert: WebSocketErrorRateHigh
        expr: |
          rate(tno_websocket_errors_total[5m]) /
          rate(tno_websocket_connections_total[5m]) > 0.05
        for: 5m
        labels:
          severity: warning

      # HTTP 5xx 错误率 > 1%
      - alert: HighHttpErrorRate
        expr: |
          sum(rate(tno_http_requests_total{status=~"5.."}[5m])) /
          sum(rate(tno_http_requests_total[5m])) > 0.01
        for: 2m
        labels:
          severity: critical
```

---

## 11. 关键测试用例

### 11.1 A. 经济平衡测试

**目标**：模拟 100 名玩家 30 天游戏，无黑元通胀率 < 5%/月，胜率围绕 50% ± 5%

**测试方法**：
1. 编写 `tests/economy/test_economy_balance.py`，使用 pytest + 模拟玩家行为
2. 每日自动执行：任务奖励 + 登录奖励 + 战斗奖励（胜利/失败）
3. 随机出牌（模拟真实玩家分布：60% 休闲 / 30% 普通 / 10% 肝帝）
4. 每月统计各玩家余额分布，计算通胀率

**通过标准**：
```
月通胀率 < 5%
每日玩家余额分布曲线平滑，无双峰（无通胀）
高胜率玩家（>60%）月黑元增长不超过平均的 3 倍
```

```python
# tests/economy/test_economy_balance.py（伪代码示例）
import pytest
from datetime import datetime, timedelta
from decimal import Decimal

class TestEconomyBalance:
    def test_30_day_simulation(self, db_session):
        """
        模拟 100 玩家 30 天
        验证：通胀率 < 5%，胜率 50% ± 5%
        """
        players = create_test_players(count=100)

        for day in range(30):
            for player in players:
                # 每日任务
                simulate_daily_tasks(player)
                # 登录奖励
                player.add_balance(5_0000)  # 5万黑元
                # 战斗（每天平均 5 场）
                for _ in range(5):
                    simulate_battle(player, win_rate=0.5 + random_noise())

            simulate_daily_reset(players)

        # 结算
        initial_total = 100 * 100_0000   # 每人初始 100 万
        final_total   = sum(p.balance for p in players)
        inflation      = (final_total - initial_total) / initial_total

        assert inflation < 0.05, f"Inflation {inflation:.2%} exceeds 5%"

        # 胜率分布
        win_rates = [p.wins / max(p.wins + p.losses, 1) for p in players]
        assert all(0.35 <= wr <= 0.65 for wr in win_rates), "Win rates out of range"
```

### 11.2 B. 扣款安全测试

**目标**：10 万次重复 order_id，无重复扣款

**测试方法**：
```python
# tests/economy/test_deduct_idempotency.py
import pytest
from datetime import datetime

class TestDeductIdempotency:
    @pytest.mark.parametrize("order_id", [f"TEST_{i}" for i in range(100_000)])
    def test_no_duplicate_deduction(self, order_id):
        """
        同一 order_id 重复调用 100 次，验证：
        1. 只有第 1 次实际扣款
        2. 其余 99 次返回幂等结果
        3. 数据库只有 1 条 CONFIRMED 记录
        """
        result1 = game_balance.local_deduct(user_id=1, amount=1000, order_id=order_id)
        assert result1 is True

        for _ in range(99):
            result_retry = game_balance.local_deduct(user_id=1, amount=1000, order_id=order_id)
            assert result_retry is False, "Duplicate deduction detected!"

        tx_count = db_session.query(BalanceTransaction).filter_by(
            order_id=order_id,
            status=TransactionStatus.CONFIRMED,
        ).count()
        assert tx_count == 1, f"Expected 1 CONFIRMED tx, got {tx_count}"
```

### 11.3 C. 对战反作弊测试

**目标**：1000 场异常出牌，服务端拦截率 100%

**作弊类型模拟**：
- 同一回合出牌超过 3 张
- 无对应费用出牌（超出国力上限）
- 无对应卡牌出牌（手中无此牌）
- 非自己回合出牌
- 连续 3 次投降/取消（防刷）

```python
# tests/battle/test_anti_cheat.py
import pytest
from hypothesis import given, strategies as st, settings

class TestAntiCheat:
    @settings(max_examples=1000)
    @given(
        cheat_type=st.sampled_from(['over_play', 'over_cost', 'not_in_hand', 'out_of_turn', 'surrender_abuse']),
    )
    def test_cheat_blocked(self, cheat_type: str):
        """验证所有作弊行为被服务端拦截"""
        response = simulate_cheat_action(cheat_type)
        assert response.get("blocked") is True, f"Cheat {cheat_type} not blocked"
        assert response.get("code") == 403  # Forbidden

    def test_surrender_rate_limit(self):
        """验证投降防刷：3 分钟内超过 5 次投降触发冷却"""
        for i in range(5):
            r = submit_surrender(user_id=1, battle_id=f"B{i}")
            assert r.get("blocked") is False
        # 第 6 次应被拦截
        r = submit_surrender(user_id=1, battle_id="B6")
        assert r.get("blocked") is True
```

### 11.4 D. 同步降级测试

**目标**：主站 API 故障时游戏正常降级，不影响核心战斗循环

**测试场景**：
1. 主站扣款 API 超时 → 游戏本地先扣款，异步对账
2. 主站 JWT 验证超时 → 降级到本地缓存（7天）
3. 主站完全不可达 → 游戏进入只读模式（允许战斗，不允许充值购买）

```python
# tests/integration/test_main_station_fallback.py
import pytest
from unittest.mock import patch

class TestMainStationFallback:
    @pytest.mark.asyncio
    async def test_deduct_fallback_on_timeout(self):
        """主站超时 → 本地扣款成功，返回 pending，异步对账"""
        with patch.object(MainStationService, 'deduct_balance', side_effect=httpx.TimeoutException):
            result = await game_balance.local_deduct(user_id=1, amount=1000, order_id="TEST_1")
            assert result is True
            tx = await get_pending_tx("TEST_1")
            assert tx.status == TransactionStatus.PENDING

    @pytest.mark.asyncio
    async def test_jwt_fallback_on_timeout(self):
        """JWT 超时 → 降级到缓存"""
        with patch.object(MainStationService, 'verify_token', side_effect=httpx.TimeoutException):
            with patch.object(cache, 'get', return_value={"user_id": 1, "exp": time.time() + 86400}):
                result = await auth_service.verify_token("test_token")
                assert result["user_id"] == 1  # 来自缓存
                # 触发告警
                assert mock_alert.called

    @pytest.mark.asyncio
    async def test_readonly_mode_on_total_outage(self):
        """主站完全不可达 → 只读模式"""
        with patch.object(MainStationService, 'deduct_balance', side_effect=ConnectionError):
            with patch.object(MainStationService, 'verify_token', side_effect=ConnectionError):
                # 战斗应正常进行
                result = await battle_service.play_card(battle_id="B1", card_id=1, lane=0)
                assert result.get("allowed") is True

                # 充值应被拒绝
                with pytest.raises(ServiceUnavailableError):
                    await game_balance.local_deduct(user_id=1, amount=1000, order_id="TEST_2")
```

---

## 12. 风险与备份方案

| 风险场景 | 触发条件 | 备份方案 |
|---------|---------|---------|
| 主站扣款 API 超时 | 超时率 > 3% | 游戏侧先扣款 + 异步对账；超时率 > 3% 立即告警 |
| 主站 JWT 验证失败 | 失败率 > 5% | 缓存 user_id-token 7 天；降级到缓存模式 |
| 卡图未及时生成 | M1 阶段 | 使用占位图 + CSS 稀有度边框填充 |
| 玩家集中在 T1 阵营 | 某阵营超过 60% | 开启跨阵营匹配开关；科技修正偏向 T2-T4 |
| 赛季末大量同时结算 | 赛季结束前 1 小时 | 队列处理；按段位分批结算（高段位优先） |
| WebSocket 连接风暴 | 大量同时匹配 | Redis Pub/Sub + 限流；Nginx 限制单 IP 连接数 |
| 数据库主节点故障 | 主节点不可达 | PostgreSQL Streaming Replication 自动切换到 Replica |
| Redis 故障 | Redis 不可达 | 降级到内存缓存（最大 1000 玩家）；禁止新战斗开始 |
| 赛季末服务器压力 | 同时在线 > 5000 | 弹性扩容；游戏内弹窗公告"赛季结算中，请稍后" |

---

## 13. 生产部署检查清单

> 在每次生产发布前，逐项确认。

### 13.1 部署前检查

- [ ] 数据库迁移已在 staging 验证通过
- [ ] 前端构建产物在 staging 验证通过
- [ ] 所有告警规则已在 staging 测试
- [ ] 主站 API Key 已更新为生产 Key
- [ ] JWT Secret 已更新为生产密钥
- [ ] TLS 证书有效期 > 90 天
- [ ] 备份策略已验证（PostgreSQL 全量 + 增量备份）
- [ ] 灾难恢复演练已完成

### 13.2 发布步骤

```bash
# 1. 切换流量到新实例（蓝绿发布）
# 2. 监控 5 分钟关键指标
# 3. 确认无错误率突增
# 4. 旧实例下线
# 5. 发送发布公告
```

### 13.3 回滚步骤

```bash
# 1. 立即切回旧版本镜像
docker-compose -f docker-compose.prod.yml up -d --scale backend=0 backend=old:version
# 2. 确认服务恢复
curl https://game.tno-worldwar.example.com/health
# 3. 通知团队
# 4. 48 小时内完成事后分析
```
