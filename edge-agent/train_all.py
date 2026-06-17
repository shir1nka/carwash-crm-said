#!/usr/bin/env python3
"""
CarWash AI — Полный пайплайн обучения моделей

Использование:
  python train_all.py --help

Шаги:
  1. python train_all.py collect --zone post_t1  # собрать фото с вебки
  2. python train_all.py label                   # размечать тарифы
  3. python train_all.py prepare --type classification  # подготовить датасет
  4. python train_all.py train tariff --epochs 50       # обучить классификатор
  5. python train_all.py train face                     # зарегистрировать лица
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from src.training.pipeline import main

if __name__ == "__main__":
    main()
