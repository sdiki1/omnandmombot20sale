FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
COPY promo.txt ./promo.txt
COPY igr1.png igr2.png igr3.png igr4.png igr5.png ./
RUN pip install --no-cache-dir .
RUN mkdir -p /app/data

CMD ["python", "-m", "app"]
