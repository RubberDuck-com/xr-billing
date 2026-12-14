# The orders service, xr-orders at ORDERS_REF (a commit SHA or branch), installed from its GitHub archive.
FROM python:3.12-slim
ARG ORDERS_REF
RUN test -n "$ORDERS_REF" \
 && pip install --no-cache-dir "xr-orders @ https://github.com/RubberDuck-com/xr-orders/archive/${ORDERS_REF}.tar.gz"
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --retries=20 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["uvicorn", "orders.asgi:app", "--host", "0.0.0.0", "--port", "8000"]
