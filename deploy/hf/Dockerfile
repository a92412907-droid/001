# 子夜星台 · Hugging Face Space 部署镜像
#
# 这个 Space 自己不含业务代码：构建时从 GitHub 拉取，改代码只需 push GitHub 再重启 Space。
# 想换仓库地址，改下面的 REPO。

FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ARG REPO=https://github.com/a92412907-droid/001.git
RUN git clone --depth 1 "${REPO}" .

RUN pip install --no-cache-dir -r requirements.txt

# server.py 会读 PORT 并自动绑 0.0.0.0；Space 默认对外端口是 7860
ENV PORT=7860
ENV PYTHONUNBUFFERED=1
EXPOSE 7860

CMD ["python", "server.py"]
