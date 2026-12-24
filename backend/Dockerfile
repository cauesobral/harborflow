FROM python:3.13-slim

RUN pip install --no-cache-dir uv==0.14.0

WORKDIR /srv
ENV UV_LINK_MODE=copy PATH="/srv/.venv/bin:$PATH"

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --locked --no-dev --no-cache

COPY app ./app
COPY scripts ./scripts

RUN useradd --system harborflow
USER harborflow

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
