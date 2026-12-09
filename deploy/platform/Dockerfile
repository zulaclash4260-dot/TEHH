# تصویر پلتفرم ربات‌ساز
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    DOCKER_CLI_VERSION=27.5.1 \
    COMPOSE_VERSION=2.32.4

WORKDIR /app

# docker CLI + compose v2 داخل تصویر، تا از طریق ساکت نصب‌شده روی میزبان
# بتوانیم استک هر کاربر را بالا بیاوریم (پکیج docker-cli در دبیان موجود نیست).
RUN apt-get update -o Acquire::Retries=5 \
    && apt-get install -y --no-install-recommends -o Acquire::Retries=5 ca-certificates curl git \
    && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL --retry 5 --retry-delay 2 "https://download.docker.com/linux/static/stable/x86_64/docker-${DOCKER_CLI_VERSION}.tgz" \
       | tar xz --strip-components=1 -C /usr/local/bin docker/docker \
    && mkdir -p /usr/local/lib/docker/cli-plugins \
    && curl -fsSL --retry 5 --retry-delay 2 "https://github.com/docker/compose/releases/download/v${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
       -o /usr/local/lib/docker/cli-plugins/docker-compose \
    && chmod +x /usr/local/lib/docker/cli-plugins/docker-compose \
    && docker compose version

COPY requirements.txt ./
RUN pip install --retries 5 --timeout 60 -r requirements.txt

COPY bot ./bot
COPY deploy ./deploy

RUN mkdir -p /app/data /srv/faoxima-bots

CMD ["python", "-m", "bot.main"]
