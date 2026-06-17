# CarWash AI — Обучение моделей

## 1. Установка зависимостей
```bash
cd edge-agent
pip install -r requirements.txt
```

## 2. Скачать предобученные модели
```bash
python scripts/download_models.py
```

## 3. Сбор данных
Подключи камеру (ноутбучную или USB) и собери фото:

```bash
# Сбор фото въезда (номеров)
python train_all.py collect --zone entry --interval 0.3

# Сбор фото каждого тарифа
python train_all.py collect --zone post_t1 --interval 0.3
python train_all.py collect --zone post_t2 --interval 0.3
python train_all.py collect --zone post_t3 --interval 0.3

# Сбор лиц сотрудников
python train_all.py collect --zone faces --interval 0.3
```

Для RTSP-камеры:
```bash
python train_all.py collect --zone entry --rtsp "rtsp://user:pass@192.168.1.100:554/stream1"
```

## 4. Разметка (для тарифов)
Если собирал без разделения по тарифам:
```bash
python train_all.py label
# Нажми 1 = T1, 2 = T2, 3 = T3, s = пропустить, q = выход
```

## 5. Подготовка датасета
```bash
# Для классификации тарифов (T1/T2/T3)
python train_all.py prepare --type classification

# Для детекции номеров
python train_all.py prepare --type detection
```

## 6. Обучение моделей
```bash
# Классификатор тарифа (CPU, ~30-60 минут)
python train_all.py train tariff --epochs 50

# Обучение LPR (если есть датасет номеров)
python train_all.py train lpr

# Регистрация лиц сотрудников
python train_all.py train face
```

## 7. Структура после обучения
```
edge-agent/
├── models/
│   ├── yolo11n.pt              # предобученный YOLO
│   ├── license-plate.pt        # предобученный LPR
│   ├── faces.json              # закодированные лица
│   ├── lpr/weights/best.pt     # обученный LPR
│   └── tariff/weights/best.pt  # обученный классификатор
├── dataset/                    # сырые данные
│   ├── entry/                  # фото въезда
│   ├── exit/                   # фото выезда
│   ├── post_t1/                # T1: полная мойка
│   ├── post_t2/                # T2: мойка кузова
│   ├── post_t3/                # T3: экспресс
│   └── faces/                  # фото лиц
├── dataset_classification/     # размеченный датасет
└── dataset_detection/          # датасет для LPR
```

## 8. Запуск Edge-агента с обученными моделями
```bash
python src/main.py
# Автоматически подгрузит лучшие модели из models/
```
