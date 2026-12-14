FROM python:3.12-slim AS runtime
WORKDIR /app
COPY pyproject.toml README.md ./
COPY billing ./billing
RUN pip install --no-cache-dir .
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=20 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["uvicorn", "billing.asgi:app", "--host", "0.0.0.0", "--port", "8000"]

# Billing's tests. xr-orders comes from requirements-test.txt, then is replaced by ORDERS_REF when that is set.
FROM runtime AS test
ARG ORDERS_REF=""
COPY requirements-test.txt ./
RUN pip install --no-cache-dir -r requirements-test.txt \
 && if [ -n "$ORDERS_REF" ]; then \
      pip install --no-cache-dir --force-reinstall --no-deps \
        "xr-orders @ https://github.com/RubberDuck-com/xr-orders/archive/${ORDERS_REF}.tar.gz"; \
    fi
COPY config ./config
COPY tests ./tests
HEALTHCHECK NONE
CMD ["pytest", "-q", "-p", "no:cacheprovider"]
