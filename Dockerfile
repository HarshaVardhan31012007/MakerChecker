FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/code/src \
    APP_PORT=8080 MCV_DATA_DIR=/app/data
WORKDIR /app
COPY code/requirements.txt code/requirements.txt
RUN pip install --no-cache-dir -r code/requirements.txt \
    && useradd --system --create-home mcv \
    && install -d -o mcv -g mcv -m 0700 /app/data
COPY code code
COPY ["docs/Data and FAQs/", "docs/Data and FAQs/"]
COPY pytest.ini pytest.ini
USER mcv
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD python -c "import json, os, sys, urllib.request; sys.exit(0 if json.load(urllib.request.urlopen('http://127.0.0.1:' + os.environ['APP_PORT'] + '/health', timeout=4)).get('ready') is True else 1)"
CMD ["sh", "-c", "exec python -m uvicorn mcv.api.main:app --host 0.0.0.0 --port \"$APP_PORT\""]
