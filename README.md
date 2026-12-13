# Remote Work Café Website

A Flask web application for discovering and contributing work-friendly cafés. The directory records location, map and image links, Wi-Fi, power outlets, toilets, suitability for calls, seating and coffee prices.

## Features

- Browse café listings and search by neighborhood.
- Retrieve a random café or matching cafés as JSON.
- Register an account and contribute new cafés.
- Edit your own submissions; administrators can edit and delete any listing.
- Server-side form validation, CSRF-protected requests and password hashing.
- Persistent storage through Flask-SQLAlchemy.

## Technology stack

| Technology | Purpose |
| --- | --- |
| Python / Flask | Routing and application logic |
| Flask-SQLAlchemy / SQLAlchemy | Database models and queries |
| SQLite | Default local database |
| Flask-Login | Authentication |
| Flask-WTF / WTForms | Forms and CSRF protection |
| Werkzeug | Password hashing |
| Jinja2 / Bootstrap-Flask | HTML rendering |

## Installation

Python 3.11 or 3.12 is recommended.

```bash
git clone https://github.com/AmirrezaBah/remote-work-cafe-website.git
cd remote-work-cafe-website
python -m venv .venv
```

Activate on Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on Linux/macOS:

```bash
source .venv/bin/activate
```

Install and start:

```bash
python -m pip install -r requirements.txt
python -m pip check
python main.py
```

Visit [http://127.0.0.1:5000](http://127.0.0.1:5000). Register an account to add a café. The local database is initially empty, and missing tables are created automatically in `instance/all_cafes.db`.

## Permissions

| Operation | Visitor | Contributor | Administrator |
| --- | --- | --- | --- |
| Browse / search / random café | Yes | Yes | Yes |
| Add café | No | Yes | Yes |
| Edit own café | No | Yes | Yes |
| Edit another user's café | No | No | Yes |
| Delete café | No | No | Yes |

Administrator privileges are disabled by default. To enable them, first register the intended administrator in a database you control. Determine that account's actual numeric ID using the local Flask shell:

```bash
flask --app main:create_app shell
```

```python
from main import db, User
db.session.execute(db.select(User.id, User.username)).all()
```

Exit the shell and set `ADMIN_USER_ID` to the verified existing account ID. Startup rejects an administrator ID that does not identify an existing account. Never reserve a future or unregistered ID in a publicly accessible database. Do not assign administrator privileges to the first registrant automatically.

## Configuration

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | Private persistent session and CSRF signing key |
| `DB_URI` | SQLAlchemy database URI (default SQLite) |
| `ADMIN_USER_ID` | Verified existing administrator account ID; unset by default |
| `SESSION_COOKIE_SECURE` | Set to `1` when serving exclusively over HTTPS |

For local use a random secret is generated if none is set; sessions expire when the app restarts. Configure a persistent secret for hosted or multi-worker use. Environment variables are read directly, not automatically from a .env file.

Existing databases retain their original table and column names. Back up the database before updating; earlier modifications to contribution ownership cannot be reconstructed automatically. Old supported password hashes are upgraded to the default Werkzeug hash on successful login.

## Endpoints

| Route | Method | Purpose |
| --- | --- | --- |
| `/` | GET | Homepage |
| `/see-all-cafés` | GET | Directory table |
| `/search-cafe` | GET / POST | Location search, with JSON results |
| `/find-random-cafe` | GET | Random café as JSON, or 404 when empty |
| `/signup`, `/login` | GET / POST | Account registration and login |
| `/logout` | POST | End session |
| `/add-new-cafe` | GET / POST | Add a listing |
| `/update-cafe/<cafe_id>` | GET / POST | Edit an owned listing or administrator edit |
| `/delete-cafe/<cafe_id>` | POST | Administrator deletion |

Search uses trimmed, case-insensitive exact location matching (subject to the database's case-folding behavior). Café JSON responses omit internal contributor IDs. Map and image links must use HTTP or HTTPS without embedded credentials; the site does not fetch or verify their contents.

## Deployment

The original Procfile uses the Gunicorn application-factory entry point:

```bash
gunicorn 'main:create_app()'
```

Gunicorn is installed on non-Windows systems; PostgreSQL support uses the single psycopg2-binary driver. For a hosted service, configure a persistent secret, a database and secure HTTPS/cookie settings, and update any existing external start command that references `main:app`. The built-in Flask server is for local development.

## Tests

```bash
python -m unittest -v
```

Eleven test methods cover registration, authentication, legacy hashes, empty database behavior, searches, duplicate submissions, URL validation, contributor/administrator permissions, missing records and CSRF. They use isolated in-memory SQLite databases.

## Project structure

| Path | Responsibility |
| --- | --- |
| `main.py` | Models, forms, application factory and routes |
| `templates/` | Original Bootstrap website and forms |
| `static/` | Original CSS, JavaScript and favicon |
| `test_app.py` | Regression tests |
| `requirements.txt` | Local and deployment dependencies |
| `Procfile` | Gunicorn start command |

## Limitations

This is an educational community directory, not an audited production service. Café information is user-submitted and not independently verified. Search is not geographic routing or geocoding. The original theme, hosted artwork and CDN scripts are retained; their availability and usage rights have not been independently checked. Public deployment additionally needs rate limiting, moderation, secure transport, database migrations, monitoring and a security review.

## Author

Amirreza Bahmani
