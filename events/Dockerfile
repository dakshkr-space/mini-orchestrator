FROM python:3.12-slim
WORKDIR /app
COPY events/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY events/ events/
COPY config/ config/
EXPOSE 8003
CMD ["uvicorn", "events.api:app", "--host", "0.0.0.0", "--port", "8003"]
