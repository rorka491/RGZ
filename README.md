# РГЗ: Интернет-аптека (вариант 34)

Учебная модель процесса обработки заказа онлайн-аптеки.

**Стек:** Python 3.12, FastAPI, SQLAlchemy 2.x (async), PostgreSQL 16, Docker, Docker Compose, GitHub Actions.

**Сущность:** Заказ. **Роли:** покупатель, фармацевт, склад, курьер, система.

## Архитектура

Луковая (onion) архитектура — зависимости направлены внутрь:

```
src/
├── domain/          # ядро: сущности, состояния, роли, действия, ошибки
│   ├── order.py     #   OrderStatus, Role, Action, CancelReason
│   ├── states.py    #   паттерн «Состояние» (один класс на состояние)
│   ├── roles.py
│   └── exceptions.py
├── application/     # сервисный слой: оркестрация действий
│   └── services/order.py
├── db/              # хранение: модели, репозитории, UoW, транзакция
│   ├── models.py    #   Order, OrderItem, Product, OrderHistory
│   ├── repositories.py
│   ├── uow.py       #   единица работы: одна транзакция на запрос
│   ├── transaction.py
│   └── base.py
├── schemas/         # Pydantic-схемы запросов/ответов
├── api/             # роутеры FastAPI, обработчики ошибок
├── dependencies/    # DI-контейнер (dishka)
└── config.py
```

## Запуск

### Локально (PostgreSQL уже запущен)

```bash
uv sync
cp .env.example .env   # заполнить параметры БД
python scripts/create_schema.py
uvicorn main:app --reload
```

### Docker Compose

```bash
POSTGRES_PASSWORD=secret docker compose up -d --build
```

Окружение: `db` (postgres:16-alpine) → `migrate` (создаёт схему) → `app` (порт 8000).

## API

| Метод и путь | Назначение |
|---|---|
| POST /api/v1/orders | Создать заказ |
| GET /api/v1/orders | Список (фильтры: status, created_from, created_to, min_total_amount; limit, offset) |
| GET /api/v1/orders/{id} | Получить заказ |
| GET /api/v1/orders/{id}/actions | Доступные действия роли |
| POST /api/v1/orders/{id}/actions/{action} | Выполнить действие |
| GET /api/v1/orders/{id}/history | История действий |
| POST /api/v1/orders/{id}/prescription | Загрузить изображение рецепта (jpg/png/webp, до 5 МБ) |
| GET /api/v1/orders/{id}/prescription | Получить изображение рецепта |
| GET /api/v1/products | Справочник товаров |
| GET /health | Проверка работоспособности |
| WS /ws | События в реальном времени (создание заказа, смена статуса) |

## Веб-интерфейс

Открыть `http://localhost:8000/` — SPA на чистом JS без фреймворков:

- **Вход под разными пользователями**: выбор роли (покупатель, фармацевт,
  склад, курьер, система) и имени; данные сохраняются в localStorage.
  Аутентификация не реализована по условию РГЗ — роль и имя передаются
  в заголовках `X-Role` и `X-Actor`.
- **Заказы**: список с фильтрами, карточка заказа с доступными действиями
  для текущей роли, загрузка рецепта (только статус `on_review`).
- **События**: вкладка с лентой событий по WebSocket — при создании заказа
  и смене статуса все подключённые клиенты получают уведомление в реальном
  времени; список заказов обновляется автоматически.

Роль передаётся заголовком `X-Role` (buyer, pharmacist, warehouse, courier, system),
исполнитель — `X-Actor`. Аутентификация не реализована (по условию РГЗ).

Ошибки возвращаются в виде `{"error": "<код>", "detail": "<описание>"}`:
404 — не найдено, 403 — нет прав, 409 — действие недопустимо, 422 — неверные данные.

## Действия

`create`, `route`, `verify_prescription`, `cancel`, `mark_paid`, `expire`,
`pack`, `assign_courier`, `start_delivery`, `deliver`, `confirm_delivery`, `refund`.

Таблица переходов: [docs/transitions.md](docs/transitions.md).
Диаграмма состояний: [docs/state-diagram.puml](docs/state-diagram.puml) / [docs/state-diagram.mmd](docs/state-diagram.mmd).
BPMN-диаграмма процесса: [docs/](docs/).

## Тесты

```bash
python scripts/create_schema.py   #schema
python -m pytest tests/ -q
```

## CI/CD

Конвейер GitHub Actions (`.github/workflows/pipeline.yml`):
`lint` (ruff) → `test` (pytest + PostgreSQL service) → `build` (docker build)
→ `deploy` (compose up + smoke-тест, только после слияния в main).

Пароль БД хранится в секрете репозитория `POSTGRES_PASSWORD`.
# RGZ
