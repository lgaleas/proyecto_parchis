FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
# torch solo CPU: la versión por defecto trae CUDA (~2 GB) y la API no la necesita
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# --reload-dir app: no vigilar .venv ni models (miles de archivos que no cambian el código)
CMD ["uvicorn", "main:app", "--reload", "--reload-dir", "app", "--host", "0.0.0.0", "--port", "8000"]