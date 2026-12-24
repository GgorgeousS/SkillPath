"""SkillPath REST API. Точка входа для uvicorn: `uvicorn main:app`."""

from app.factory import create_app

# Uvicorn ищет объект app в этом файле. Маршруты и подключение к базе собираются в factory.py.
app = create_app()
