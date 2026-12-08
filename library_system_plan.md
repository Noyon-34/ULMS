# University Library Management System with AI — Full Project Specification

## 1. Project Overview

Build a full-stack University Library Management System in Python using Flask,
with an integrated AI-powered book recommendation feature. The system supports
three user roles (Student, Librarian, Admin) and covers the complete lifecycle
of library operations: cataloging, borrowing, returning, fines, and AI-driven
book discovery.

**Target timeline:** 4 weeks
**Primary language:** Python 3.11+
**Deliverable:** A runnable local web application with seeded sample data.

---

## 2. Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Backend framework | Flask 3.x | Lightweight, fast to build with, minimal boilerplate |
| ORM / Database | Flask-SQLAlchemy + SQLite | Zero-config file-based DB, easy to inspect/reset |
| Auth | Flask-Login + Werkzeug password hashing | Session-based auth, industry-standard password hashing |
| Frontend | Jinja2 templates + Bootstrap 5 | No build step needed, fast to style |
| AI — Recommendations | scikit-learn (TF-IDF + cosine similarity) | Runs locally, no API cost, well-documented |
| AI — Chat assistant (optional/stretch) | Rule-based intent matching, or Claude API for NLU | Rule-based = zero cost/dependency; API = smarter NLU |
| Testing | Manual QA checklist (Section 8) | Sufficient for a 1-month solo project |

---

## 3. Database Schema

### `users`
| Field | Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| name | String(100) | Not Null |
| email | String(120) | Unique, Not Null |
| password_hash | String(255) | Not Null |
| role | String(20) | Default 'student' — values: student, librarian, admin |
| student_id | String(50) | Nullable |
| created_at | DateTime | Default now |

### `books`
| Field | Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| title | String(200) | Not Null |
| author | String(150) | Not Null |
| isbn | String(20) | Unique |
| genre | String(80) | |
| description | Text | Required for AI recommender (TF-IDF needs real text) |
| total_copies | Integer | Default 1 |
| copies_available | Integer | Default 1 |
| added_on | DateTime | Default now |

### `transactions`
| Field | Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| user_id | Integer | Foreign Key → users.id |
| book_id | Integer | Foreign Key → books.id |
| issue_date | DateTime | Default now |
| due_date | DateTime | Default now + 14 days |
| return_date | DateTime | Nullable |
| fine_amount | Float | Default 0.0 |
| status | String(20) | 'issued', 'returned', 'overdue' |

### `reservations`
| Field | Type | Constraints |
|---|---|---|
| id | Integer | Primary Key |
| user_id | Integer | Foreign Key → users.id |
| book_id | Integer | Foreign Key → books.id |
| reserved_on | DateTime | Default now |
| status | String(20) | 'pending', 'fulfilled', 'cancelled' |

**Relationships:**
- One User → many Transactions, many Reservations
- One Book → many Transactions, many Reservations
- Users and Books are many-to-many, resolved through Transactions

---

## 4. Feature List (Functional Requirements)

### 4.1 Authentication & Roles
- Student registration (name, email, password)
- Login / logout (session-based)
- Three roles: `student`, `librarian`, `admin`
- Role-based access control: only librarian/admin can add/edit/delete books; only admin can manage users
- Passwords must be hashed (never stored in plain text)

### 4.2 Book Catalog
- List all books with title, author, genre, availability
- Search by title or author (case-insensitive partial match)
- Filter by genre and availability
- Book detail page showing full description, ISBN, copies available

### 4.3 Borrowing & Returning
- Borrow a book: only if `copies_available > 0`; decrement `copies_available`; create a `Transaction` with a 14-day due date
- Return a book: set `return_date`, change status to `returned`, increment `copies_available`
- Fine calculation: ৳10/day for each day past `due_date`, calculated on return
- "My Books" page: student sees their current and past borrow history with status and fines

### 4.4 Admin / Librarian Panel
- Add new book (title, author, ISBN, genre, description, total copies)
- Edit / delete existing book
- View all transactions across all users
- View overdue books report
- View most-borrowed books report

### 4.5 Reservations (stretch goal)
- Student can reserve a book that is currently unavailable
- When a copy is returned, the oldest pending reservation is notified/fulfilled

### 4.6 AI Feature — Book Recommendation Engine (Required)
- On each book's detail page, show "Similar Books" (3–5 recommendations)
- Method: TF-IDF vectorization of `description` + `genre` fields across all books, then cosine similarity to find nearest neighbors to the currently viewed book
- Stretch: personalized recommendations based on a student's borrow history (aggregate genres/descriptions of books they've borrowed, recommend similar unborrowed books)

### 4.7 AI Feature — Chat Assistant (Optional / Stretch)
- A simple chat widget that answers natural-language queries like:
  - "Find books by [author]"
  - "Is [book title] available?"
  - "When is my book due?"
- Implementation options (pick one):
  - **Rule-based**: keyword/intent matching against the query, then run the corresponding DB lookup
  - **LLM-based**: send the user's message + relevant DB context to the Claude API, return its natural-language answer (keep the DB context in the prompt so it doesn't hallucinate availability)

---

## 5. Application Structure

```
library_system/
├── app.py                  # Flask app factory, routes
├── models.py                # SQLAlchemy models (User, Book, Transaction, Reservation)
├── recommender.py           # TF-IDF + cosine similarity logic
├── seed.py                  # Populates DB with sample books + admin user
├── requirements.txt
├── static/
│   └── style.css            # (optional custom styling on top of Bootstrap)
└── templates/
    ├── base.html             # Shared layout, navbar
    ├── index.html             # Home page
    ├── login.html
    ├── register.html
    ├── books.html              # Catalog + search
    ├── book_detail.html         # Detail page + AI recommendations
    ├── add_book.html            # Admin: add book form
    ├── my_books.html             # Student: borrow history
    └── admin_dashboard.html      # Admin: reports (overdue, most borrowed)
```

---

## 6. Route Map

| Route | Methods | Access | Purpose |
|---|---|---|---|
| `/` | GET | Public | Home page, recently added books |
| `/register` | GET, POST | Public | Student registration |
| `/login` | GET, POST | Public | Login |
| `/logout` | GET | Logged-in | Logout |
| `/books` | GET | Public | Catalog + search (`?q=`) |
| `/books/<id>` | GET | Public | Book detail + AI recommendations |
| `/borrow/<book_id>` | GET/POST | Logged-in | Borrow a book |
| `/return/<transaction_id>` | GET/POST | Logged-in | Return a book |
| `/my_books` | GET | Logged-in | Borrow history |
| `/admin/add_book` | GET, POST | Librarian/Admin | Add new book |
| `/admin/dashboard` | GET | Librarian/Admin | Reports: overdue, most borrowed |
| `/chatbot` | POST | Logged-in | (Optional) AI chat assistant endpoint |

---

## 7. Build Order (4-Week Plan)

### Week 1 — Foundation
1. Set up Flask project structure, virtual environment, install dependencies
2. Build all four SQLAlchemy models (`users`, `books`, `transactions`, `reservations`)
3. Write `seed.py` with 15–20 realistic sample books (varied genres, real descriptions — needed for AI recommender to produce meaningful results) and one admin user

### Week 2 — Core Library Logic
4. Implement registration, login, logout (Flask-Login), password hashing
5. Implement role-based access control decorator/check
6. Implement book catalog listing + search
7. Implement borrow/return workflow with fine calculation
8. Implement "My Books" page

### Week 3 — Admin Panel + UI
9. Implement admin add/edit/delete book routes
10. Implement admin reports (overdue list, most borrowed)
11. Apply Bootstrap 5 styling across all templates
12. Full manual QA pass on the entire user flow (see Section 8)

### Week 4 — AI Integration
13. Build `recommender.py`: TF-IDF vectorizer over `description` + `genre`, cosine similarity matrix, function `get_similar_books(book_id, top_n=5)`
14. Wire recommendations into `book_detail.html`
15. (Optional) Build chatbot endpoint and simple chat UI
16. Final testing, bug fixes, edge cases
17. Write README with setup instructions and a short explanation of how the AI component works

---

## 8. Manual QA Checklist

- [ ] Register a new student account
- [ ] Login with correct / incorrect credentials
- [ ] Browse book catalog, search by title and by author
- [ ] View a book detail page — confirm similar books appear
- [ ] Borrow a book — confirm `copies_available` decreases
- [ ] Try to borrow a book with 0 copies available — confirm it's blocked
- [ ] Return a book on time — confirm no fine
- [ ] Return a book late (manually adjust `due_date` in DB to test) — confirm fine calculates correctly
- [ ] Login as admin, add a new book, confirm it appears in catalog
- [ ] Confirm a student cannot access `/admin/add_book`
- [ ] Confirm overdue report lists only overdue transactions
- [ ] Confirm most-borrowed report ranks correctly

---

## 9. Non-Functional Requirements

- Passwords must never be stored or logged in plain text
- All database writes must use SQLAlchemy sessions with explicit commit
- Templates must extend a shared `base.html` (no duplicated navbar/layout code)
- The AI recommender must be trained/computed at query time or cached — avoid recomputing the full similarity matrix on every request if the catalog grows large (compute once at startup or on book-add, cache in memory)
- Environment secrets (secret key, any API keys) should be loaded from environment variables, not hardcoded, before final submission

---

## 10. Stretch Goals (only if time remains after Week 4)

- Email/notification simulation when a reserved book becomes available
- CSV export of reports
- Pagination on the book catalog
- Personalized recommendations based on borrow history (not just per-book similarity)
- Simple analytics dashboard (charts of borrow trends per genre/month)
