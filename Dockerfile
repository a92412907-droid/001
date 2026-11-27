# 子夜星台 · 通用容器镜像（腾讯云云托管 / 任意支持 Docker 的平台）
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=80

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 平台通常会注入 PORT；没注入时用上面默认的 80
EXPOSE 80

CMD ["python", "server.py"]
