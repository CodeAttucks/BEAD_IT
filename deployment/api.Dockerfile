FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY bead_api bead_api
COPY bead_core bead_core
COPY migrations migrations
COPY alembic.ini .
COPY deployment/bootstrap.py deployment/bootstrap.py
RUN useradd --create-home pilot
USER pilot
CMD ["uvicorn","bead_api.api:app","--host","0.0.0.0","--port","8000"]
