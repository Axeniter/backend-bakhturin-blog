# Название проекта

Тема №4: **Блог**. Сервис, где все могут быть авторами и читателями.

|                          |                                                                  |
| ------------------------ | ---------------------------------------------------------------- |
| Главная сущность         | Пост (post)                                                      |
| Связанная сущность (1:N) | Комментарий (comment)                                            |
| Фишка                    | ...                                                              |
| Стек                     | Python, FastAPI, PostgreSQL, SQLAlchemy (async), Alembic, Docker |

## Как запустить (linux)

Нужны Docker и Docker Compose v2 (`docker compose`).

```bash
# repository install
git clone https://github.com/Axeniter/backend-bakhturin-blog.git
cd backend-bakhturin-blog

# settings
cp .env.example .env

# setup
docker compose up --build -d
```

Сервис работает на `http://localhost:8000`, документация API: `http://localhost:8000/docs`. Запросы для демонстрации лежат в `requests.http`.

Код из `src/` смонтирован в контейнер, а uvicorn запущен с `--reload`: правки применяются без пересборки. Пересобирать нужно (`docker compose up --build -d`) только после изменения `requirements.txt` или `Dockerfile`.

Остановить: `docker compose down` (данные БД сохраняются в volume `postgres_data`), с удалением данных: `docker compose down -v`.

### Переменные окружения (`.env`)

| Переменная                                          | Назначение                                           | По умолчанию                                        |
| --------------------------------------------------- | ---------------------------------------------------- | --------------------------------------------------- |
| `DATABASE_URL`                                      | Подключение к БД (хост `db` — имя сервиса в compose) | `postgresql+asyncpg://user:password@db:5432/blogdb` |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Параметры PostgreSQL                                 | `user` / `password` / `blogdb`                      |
| `JWT_SECRET`                                        | Секрет подписи JWT                                   | `super-mega-giga-ultra-secret`                      |
| `ACCESS_TOKEN_EXPIRE_MINUTES`                       | Время жизни access-токена                            | 15                                                  |
| `REFRESH_TOKEN_EXPIRE_DAYS`                         | Время жизни refresh-токена                           | 7                                                   |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD`                  | Администратор, создаётся при старте приложения       | `admin` / `pass`                                    |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_SECONDS`        | Лимит неудачных входов                               | 5 за 60 с                                           |

### Тестовые данные

```bash
docker compose exec api python seed.py
```

## Миграции (Alembic)

Применить миграции: при каждом старте контейнера `api` выполняется `alembic upgrade head`. Вручную:

```bash
docker compose exec api alembic upgrade head
docker compose exec api alembic current      # текущая ревизия
docker compose exec api alembic heads        # голова должна быть одна
```

Сгенерировать новую миграцию после изменения `src/models.py` (папка `alembic/` смонтирована, файл появится на хосте):

```bash
docker compose run --rm api alembic revision --autogenerate -m "описание"
# проверить сгенерированный файл в alembic/versions/, затем применить:
docker compose restart api
```

Проверить, что модели и БД синхронизированы: `docker compose run --rm api alembic check`.
Откатить последнюю миграцию: `docker compose exec api alembic downgrade -1`.

## Эндпоинты

🔒 — нужна авторизация (Bearer или Basic).

| Метод  | Путь                          | Что делает                                                     | Ответ                                    |
| ------ | ----------------------------- | -------------------------------------------------------------- | ---------------------------------------- |
| GET    | `/`                           | Веб-страница (HTML, JS и CSS лежат в `src/static/`)            | 200                                      |
| GET    | `/health`                     | Проверка, что сервис жив                                       | 200 `{"status":"ok"}`                    |
| GET    | `/api/events`                 | Поток SSE: `post.created`, `post.updated`, `post.deleted`      | 200 `text/event-stream`                  |
| POST   | `/auth/register`              | Регистрация (`username`, `password`)                           | 201 и пользователь; 400; 409 логин занят |
| POST   | `/auth/login`                 | Вход (JSON или Basic), выдаёт `access_token` и `refresh_token` | 200; 401; 429                            |
| POST   | `/auth/refresh`               | Обмен refresh-токена на новую пару                             | 200; 400; 401                            |
| POST   | `/auth/logout`                | Отзыв refresh-токена и его цепочки                             | 204                                      |
| GET    | `/auth/me` 🔒                 | Текущий пользователь (без пароля и хэша)                       | 200; 401                                 |
| POST   | `/api/posts` 🔒               | Создать                                                        | 201 и объект с `id`; 400; 401            |
| GET    | `/api/posts`                  | Список (`limit`, `offset`, `author_id`, `q`)                   | 200                                      |
| GET    | `/api/posts/stats`            | Статистика                                                     | 200                                      |
| GET    | `/api/posts/{id}`             | Получить одну запись                                           | 200; 404                                 |
| PATCH  | `/api/posts/{id}` 🔒          | Изменить                                                       | 200; 400; 401; 403; 404                  |
| DELETE | `/api/posts/{id}` 🔒          | Удалить                                                        | 204; 401; 403; 404                       |
| POST   | `/api/posts/{id}/comments` 🔒 | Добавить комментарий (только к опубликованному посту)          | 201; 400; 401; 404; 409                  |
| GET    | `/api/posts/{id}/comments`    | Комментарии поста                                              | 200; 404                                 |

## ER-диаграмма

```mermaid
erDiagram
    USERS {
        int id PK
        string username UK
        string password_hash
        string role
        datetime created_at
    }
    REFRESH_TOKENS {
        int id PK
        int user_id FK
        string family_id
        string token_hash UK
        datetime expires_at
        datetime revoked_at
    }
    POSTS {
        int id PK
        string title
        text content
        boolean is_published
        datetime created_at
        int author_id FK
    }
    COMMENTS {
        int id PK
        text text
        int post_id FK
        int author_id FK
        datetime created_at
    }
    USERS ||--o{ REFRESH_TOKENS : "has"
    USERS ||--o{ POSTS : "writes"
    USERS ||--o{ COMMENTS : "writes"
    POSTS ||--o{ COMMENTS : "has"
```

## Индекс и EXPLAIN

Для поиска по заголовку (`GET /api/posts?q=...`) используется `ILIKE`:

```python
stmt = stmt.where(models.Post.title.ilike(f"%{q}%"))
```

В модели объявлен индекс:

```python
Index("ix_posts_title", "title")
```

Проверка плана запроса:

```sql
EXPLAIN SELECT * FROM posts WHERE title ILIKE '%пост%';
```

Вывод:

```text
                       QUERY PLAN
--------------------------------------------------------
 Seq Scan on posts  (cost=0.00..17.38 rows=1 width=109)
   Filter: ((title)::text ~~* '%пост%'::text)
(2 rows)
```

## Интерфейс

![Интерфейс](docs/screenshot.png)
