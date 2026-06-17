<div align="center">
  <h1>🧼 CarWash CRM Said</h1>
  <p>
    <img src="https://img.shields.io/badge/Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white" />
    <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" />
    <img src="https://img.shields.io/badge/React_18-61DAFB?style=flat-square&logo=react&logoColor=black" />
    <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" />
    <img src="https://img.shields.io/badge/Redis-FF4438?style=flat-square&logo=redis&logoColor=white" />
    <img src="https://img.shields.io/badge/YOLO-00FFFF?style=flat-square&logo=opencv&logoColor=black" />
    <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" />
  </p>
  <p><i>Advanced car wash CRM with edge AI, facial recognition, and license plate OCR</i></p>
</div>

---

Advanced Car Wash CRM with edge AI agent for computer vision processing. Features facial recognition for employees, license plate recognition (ANPR), vehicle detection via YOLO, and a full-featured management dashboard.

## ✨ Features

- 👥 **Employee management** with facial recognition
- 🚗 **License plate recognition** (ANPR) via PaddleOCR
- 🎥 **Vehicle detection** with YOLO object detection
- 📊 Analytics dashboard with Recharts
- 📅 Calendar with drag-and-drop scheduling (FullCalendar)
- 👤 Role-based access (Admin/Manager/Worker)
- 💰 Expense and revenue tracking
- 🗣️ Bilingual interface (RU/EN)
- 🐳 Docker Compose deployment

## 🛠️ Tech Stack

| Category | Technology |
|----------|-----------|
| **Backend** | FastAPI, Python 3.12, SQLAlchemy, PostgreSQL 16, Redis |
| **Frontend** | React 18, Vite 6, TypeScript, Tailwind CSS, Framer Motion, Radix UI |
| **AI/ML** | YOLO + OpenCV, PaddleOCR, Face Recognition |
| **Infra** | Docker, Docker Compose, Nginx |

## 🚦 Getting Started

```bash
docker-compose up -d
```

Or run manually:

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## 📄 License

MIT
