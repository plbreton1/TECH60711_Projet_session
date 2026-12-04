FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Polices téléchargées avant de copier le code : Docker garde cette étape en cache d'une construction à l'autre
COPY telecharger_polices.py .
RUN python telecharger_polices.py
COPY . .
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
