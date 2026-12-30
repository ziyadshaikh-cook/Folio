FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/home/folio
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
RUN useradd --create-home folio && mkdir private_notes .models .folio-cache && chown folio:folio .folio-cache
COPY *.py style.css ./
COPY .streamlit/config.toml .streamlit/config.toml
COPY assets/ assets/
COPY notes/ notes/
USER folio
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]

FROM base AS models
USER root
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.16.0 && \
    pip install --no-cache-dir transformers==5.27.1 tokenizers==0.23.3 safetensors==0.8.0 && pip check
USER folio

FROM base AS lightweight
