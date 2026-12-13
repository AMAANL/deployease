FROM python:3.12-slim
WORKDIR /app
COPY attack.py ./
RUN adduser --disabled-password --gecos "" --uid 10001 appuser
USER appuser
CMD ["python", "attack.py"]
