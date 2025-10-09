FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY inputs ./inputs
COPY outputs ./outputs

RUN pip install --upgrade pip \
    && pip install . \
    && playwright install chromium

ENTRYPOINT ["refurbarb"]
