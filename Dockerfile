FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/home/folio
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && pip check
RUN useradd --create-home folio && mkdir private_notes
COPY *.py style.css ./
COPY .streamlit/config.toml .streamlit/config.toml
COPY assets/ assets/
COPY notes/ notes/
USER folio
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
