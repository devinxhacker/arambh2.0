FROM python:3.11-slim

WORKDIR /app

# curl for healthchecks only
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# Use pip from the base image (24.x) — do NOT upgrade to latest pip
# which has stricter resolver behaviour that breaks some wheel lookups
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
