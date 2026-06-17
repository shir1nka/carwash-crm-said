backend/
  CarWash CRM Backend (FastAPI + PostgreSQL)
  
  Запуск:
    cd backend
    docker-compose up -d
    # или:
    pip install -r requirements.txt
    uvicorn app.main:app --reload

edge-agent/
  Edge Agent для AI-видеоаналитики (Docker)
  
  Запуск:
    cd edge-agent
    docker build -t edge-agent .
    docker run -e LOCATION_ID=xxx -e API_URL=http://... edge-agent

frontend/
  Веб-дашборд (React + Vite + Tailwind)
  
  Запуск:
    cd frontend
    npm install
    npm run dev

Быстрый старт (всё сразу):
  docker-compose up -d
  cd frontend && npm run dev
