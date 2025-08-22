FROM python:3.11-slim

# הגדרות בסיס
WORKDIR /app

# התקנת תלות מערכתית (ל־scikit-learn / numpy)
RUN apt-get update && apt-get install -y build-essential

# העתקת קבצים
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# הרצת uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
