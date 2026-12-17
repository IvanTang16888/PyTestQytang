FROM python:3.13-slim-bookworm
WORKDIR /app
RUN pip install --no-cache-dir fastapi==0.163.1 uvicorn==0.54.0
COPY day03_01_usage.py .
EXPOSE 8000
CMD ["uvicorn", "day03_01_usage:app", "--host", "0.0.0.0", "--port", "8000"]
