# Wallet API

REST API для работы с балансом пользовательских кошельков.

Проект реализован в рамках тестового задания на Python Backend Developer.

Приложение позволяет:

- получать текущий баланс кошелька;
- пополнять баланс;
- снимать средства;
- валидировать входящие операции;
- обрабатывать недостаток средств;
- корректно выполнять несколько одновременных операций над одним кошельком;
- запускать приложение и PostgreSQL через Docker Compose одной командой.

---

## Технологии

- Python 3.11
- FastAPI
- PostgreSQL 16
- SQLAlchemy 2.x Async
- asyncpg
- Pydantic
- pydantic-settings
- Alembic
- pytest
- pytest-asyncio
- HTTPX
- Docker
- Docker Compose
- Ruff

---

## Архитектура

Приложение разделено на несколько слоёв:

```text
HTTP Request
    ↓
FastAPI Router
    ↓
Service Layer
    ↓
SQLAlchemy AsyncSession
    ↓
PostgreSQL
```

Основные директории проекта:

```text
app/
├── api/        # HTTP endpoints
├── core/       # конфигурация и логирование
├── db/         # подключение к базе данных
├── models/     # SQLAlchemy модели
├── schemas/    # Pydantic схемы
└── service/    # бизнес-логика

alembic/        # миграции базы данных
tests/          # автоматические тесты
scripts/        # дополнительные проверки конкурентности
```

### Ответственность слоёв

**Router** отвечает за:

- HTTP-запросы;
- получение параметров;
- вызов service layer;
- преобразование ошибок приложения в HTTP-коды;
- формирование HTTP-ответа.

**Service layer** содержит бизнес-логику:

- поиск кошелька;
- пополнение;
- снятие средств;
- проверку достаточности баланса;
- управление транзакцией;
- блокировку строки кошелька при изменении баланса.

**SQLAlchemy** используется для асинхронной работы с PostgreSQL.

**Pydantic** используется для валидации входящих данных и формирования response-схем.

---

## Модель кошелька

Кошелёк содержит:

- `id` — UUID кошелька;
- `balance` — текущий баланс.

Баланс хранится как целое число `BIGINT`.

Использование `float` для хранения денег намеренно исключено из-за возможных ошибок представления чисел с плавающей точкой.

На уровне PostgreSQL также установлено ограничение:

```sql
CHECK (balance >= 0)
```

Это дополнительная защита от появления отрицательного баланса.

---

## API

Базовый URL:

```text
http://127.0.0.1:8000
```

Swagger UI:

```text
http://127.0.0.1:8000/docs
```

---

### Получение баланса кошелька

```http
GET /api/v1/wallets/{wallet_uuid}
```

Пример:

```http
GET /api/v1/wallets/11111111-1111-1111-1111-111111111111
```

Успешный ответ:

```json
{
  "wallet_uuid": "11111111-1111-1111-1111-111111111111",
  "balance": 1000
}
```

Если кошелёк не существует:

```http
404 Not Found
```

```json
{
  "detail": "Wallet not found"
}
```

---

### Пополнение баланса

```http
POST /api/v1/wallets/{wallet_uuid}/operation
```

Request body:

```json
{
  "operation_type": "DEPOSIT",
  "amount": 500
}
```

Например, при начальном балансе `1000`:

```json
{
  "wallet_uuid": "11111111-1111-1111-1111-111111111111",
  "balance": 1500
}
```

---

### Снятие средств

```http
POST /api/v1/wallets/{wallet_uuid}/operation
```

Request body:

```json
{
  "operation_type": "WITHDRAW",
  "amount": 300
}
```

Например, при начальном балансе `1000`:

```json
{
  "wallet_uuid": "11111111-1111-1111-1111-111111111111",
  "balance": 700
}
```

Если средств недостаточно:

```http
409 Conflict
```

```json
{
  "detail": "Insufficient funds"
}
```

---

## Валидация

Поддерживаются только два типа операций:

```text
DEPOSIT
WITHDRAW
```

`amount` должен быть положительным целым числом:

```text
amount > 0
```

Некорректные данные автоматически отклоняются FastAPI/Pydantic с HTTP-кодом:

```http
422 Unprocessable Entity
```

Например, запрос:

```json
{
  "operation_type": "DEPOSIT",
  "amount": -100
}
```

не будет передан в бизнес-логику приложения.

---

## Конкурентность

Одно из основных требований проекта — корректная работа при нескольких параллельных запросах к одному кошельку.

Изменение баланса выполняется внутри транзакции PostgreSQL.

При получении кошелька для изменения используется:

```sql
SELECT ...
FROM wallets
WHERE id = ...
FOR UPDATE;
```

В SQLAlchemy это реализовано через:

```python
select(Wallet)
.where(Wallet.id == wallet_uuid)
.with_for_update()
```

`SELECT FOR UPDATE` устанавливает row-level lock на строку конкретного кошелька до завершения транзакции.

Это предотвращает race condition и lost update.

### Пример

Начальный баланс:

```text
1000
```

Одновременно приходят два запроса:

```text
WITHDRAW 800
WITHDRAW 800
```

Первый запрос получает блокировку строки:

```text
1000 → 200
```

Пока первая транзакция не завершена, второй запрос ожидает.

После завершения первой транзакции второй запрос получает уже актуальный баланс:

```text
200
```

Так как:

```text
200 < 800
```

операция отклоняется:

```http
409 Conflict
```

Итоговый баланс:

```text
200
```

а не отрицательное значение.

Таким образом операции над одним кошельком выполняются последовательно на уровне PostgreSQL, несмотря на то, что HTTP-запросы могут приходить параллельно.

---

## Транзакции

Операция изменения баланса выполняется внутри:

```python
async with session.begin():
```

При успешном завершении блока SQLAlchemy выполняет commit.

Если внутри операции возникает исключение, транзакция откатывается.

Например, при недостатке средств изменение баланса не сохраняется.

---

## Миграции

Для управления схемой PostgreSQL используется Alembic.

Применить все миграции вручную:

```bash
alembic upgrade head
```

При запуске через Docker Compose миграции применяются автоматически перед запуском FastAPI.

---

## Запуск через Docker

### 1. Создать `.env`

Скопировать шаблон:

Linux/macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Пример конфигурации:

```env
POSTGRES_USER=wallet
POSTGRES_PASSWORD=wallet
POSTGRES_DB=wallet_db
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

TEST_DATABASE_URL=postgresql+asyncpg://wallet:wallet@localhost:5432/wallet_test_db
```

---

### 2. Запустить проект

```bash
docker compose up --build
```

Docker Compose автоматически:

1. собирает Docker image FastAPI;
2. запускает PostgreSQL;
3. выполняет healthcheck PostgreSQL;
4. ожидает готовности базы данных;
5. применяет Alembic migrations;
6. запускает FastAPI.

После запуска:

```text
API:
http://127.0.0.1:8000

Swagger:
http://127.0.0.1:8000/docs

Healthcheck:
http://127.0.0.1:8000/health
```

---

### Запуск в background-режиме

```bash
docker compose up -d --build
```

---

### Остановка

```bash
docker compose down
```

Данные PostgreSQL сохраняются в Docker volume.

Для остановки с удалением volume:

```bash
docker compose down -v
```

> Команда с `-v` удаляет данные PostgreSQL.

---

## Healthcheck API

Endpoint:

```http
GET /health
```

Ответ:

```json
{
  "status": "ok"
}
```

Проверка из PowerShell:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Или:

```powershell
curl.exe http://127.0.0.1:8000/health
```

---

## Локальный запуск без Docker

Для разработки приложение также можно запускать локально.

Создать виртуальное окружение:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Установить зависимости:

```bash
pip install -r requirements.txt
```

Запустить PostgreSQL:

```bash
docker compose up -d db
```

Применить миграции:

```bash
alembic upgrade head
```

Запустить FastAPI:

```bash
uvicorn app.main:app --reload
```

---

## Тестирование

API покрыт автоматическими тестами с использованием:

- pytest;
- pytest-asyncio;
- HTTPX;
- отдельной PostgreSQL test database.

Для тестов используется отдельная база:

```text
wallet_test_db
```

Если тестовая база ещё не создана:

```bash
docker exec -it wallet_db psql -U wallet -d postgres -c "CREATE DATABASE wallet_test_db;"
```

После этого:

```bash
python -m pytest -v
```

Краткий вывод:

```bash
python -m pytest -q
```

Текущий набор включает проверки:

- получения существующего кошелька;
- пополнения баланса;
- снятия средств;
- недостатка средств;
- отсутствующего кошелька;
- отрицательного `amount`;
- неизвестного `operation_type`;
- конкурентного снятия средств.

---

## Проверка конкурентности

В проект также добавлены дополнительные scripts для ручной проверки параллельных операций.

### Параллельные пополнения

```bash
python scripts/concurrency_check.py
```

Например:

```text
Initial balance: 1000

DEPOSIT 500
DEPOSIT 700

Expected final balance: 2200
```

---

### Параллельные снятия

```bash
python scripts/concurrency_withdraw_check.py
```

Для:

```text
balance = 1000
```

и двух параллельных:

```text
WITHDRAW 800
WITHDRAW 800
```

ожидается:

```text
200 OK
409 Conflict

Final balance: 200
```

---

## Проверка качества кода

Проект проверяется Ruff.

Запуск:

```bash
python -m ruff check app tests scripts
```

Автоматическое исправление поддерживаемых проблем:

```bash
python -m ruff check app tests scripts --fix
```

---

## HTTP-коды

| Ситуация | HTTP-код |
|---|---:|
| Успешная операция | `200 OK` |
| Кошелёк не найден | `404 Not Found` |
| Недостаточно средств | `409 Conflict` |
| Ошибка валидации | `422 Unprocessable Entity` |

---

## Основные технические решения

### Асинхронный backend

FastAPI и SQLAlchemy работают асинхронно.

Для PostgreSQL используется драйвер:

```text
asyncpg
```

---

### UUID

Идентификатор кошелька хранится в PostgreSQL как настоящий тип:

```text
UUID
```

а не как строка.

---

### Баланс как BIGINT

Баланс хранится как:

```text
BIGINT
```

Использование `float` для денежных значений исключено.

---

### Защита от отрицательного баланса

Проверка выполняется на двух уровнях.

На уровне бизнес-логики:

```text
balance < amount
→ операция отклоняется
```

На уровне PostgreSQL:

```sql
CHECK (balance >= 0)
```

---

### Row-level locking

Для изменения кошелька используется:

```text
SELECT FOR UPDATE
```

Это обеспечивает корректность конкурентных операций над одним кошельком.

---

### Отдельный service layer

Бизнес-логика не находится непосредственно внутри FastAPI endpoint.

Используется разделение:

```text
Router
   ↓
Service
   ↓
Database
```

Для небольшого проекта этого достаточно и не требует добавления лишних архитектурных слоёв.

---

## Логирование

Используется стандартный модуль Python:

```python
logging
```

Формат сообщения:

```text
timestamp | level | logger | message
```

Пример:

```text
2026-08-27 09:56:22,946 | INFO | app.main | Wallet API initialized
```

---

## Docker Compose

В Docker Compose используются два основных service:

```text
app
db
```

`app` — FastAPI.

`db` — PostgreSQL.

Внутри Docker network приложение подключается к PostgreSQL по hostname:

```text
db
```

а не `localhost`.

PostgreSQL имеет healthcheck через:

```text
pg_isready
```

FastAPI запускается только после того, как PostgreSQL становится healthy.

---

## Возможные улучшения

Для production-версии проекта можно дополнительно реализовать:

- более подробное структурированное логирование;
- request ID / correlation ID;
- метрики;
- централизованную обработку ошибок;
- authentication и authorization;
- endpoint для создания кошельков;
- idempotency key для финансовых операций;
- историю транзакций;
- pagination для истории операций;
- production ASGI deployment configuration;
- отдельные development и production конфигурации;
- CI pipeline для автоматического запуска Ruff и pytest;
- расширенный integration test suite.

Эти возможности намеренно не добавлялись в текущую реализацию, чтобы не усложнять решение сверх требований тестового задания.

---

## Итог

Проект реализует REST API кошельков с:

- асинхронным FastAPI;
- PostgreSQL;
- SQLAlchemy;
- Alembic migrations;
- валидацией Pydantic;
- транзакциями;
- row-level locking;
- защитой от отрицательного баланса;
- автоматическими тестами;
- Docker Compose;
- healthcheck;
- логированием;
- проверкой качества кода Ruff.

Для полного запуска приложения достаточно:

```bash
docker compose up --build
```