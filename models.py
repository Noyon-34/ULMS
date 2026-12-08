from datetime import datetime, timezone, timedelta
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

# Official Comilla University Academic Departments (Book Categories)
COU_DEPARTMENTS = [
    "Computer Science and Engineering (CSE)",
    "Information and Communication Technology (ICT)",
    "Mathematics",
    "Physics",
    "Statistics",
    "Chemistry",
    "Pharmacy",
    "English",
    "Bangla",
    "Economics",
    "Public Administration",
    "Anthropology",
    "Archaeology",
    "Mass Communication and Journalism",
    "Management Studies",
    "Accounting and Information Systems",
    "Marketing",
    "Finance and Banking",
    "Law",
]

def utc_now():
    """Helper returning timezone-aware or naive UTC datetime for sqlite compatibility."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default='student', nullable=False)  # 'student', 'librarian', 'admin'
    student_id = db.Column(db.String(50), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    transactions = db.relationship('Transaction', backref='user', lazy=True, cascade='all, delete-orphan')
    reservations = db.relationship('Reservation', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def is_librarian(self):
        return self.role in ['librarian', 'admin']

    def __repr__(self):
        return f'<User {self.email} ({self.role})>'


class Book(db.Model):
    __tablename__ = 'books'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    author = db.Column(db.String(150), nullable=False, index=True)
    isbn = db.Column(db.String(20), unique=True, nullable=False)
    genre = db.Column(db.String(80), nullable=True, index=True)
    description = db.Column(db.Text, nullable=False)
    total_copies = db.Column(db.Integer, default=1, nullable=False)
    copies_available = db.Column(db.Integer, default=1, nullable=False)
    added_on = db.Column(db.DateTime, default=utc_now)

    # Relationships
    transactions = db.relationship('Transaction', backref='book', lazy=True, cascade='all, delete-orphan')
    reservations = db.relationship('Reservation', backref='book', lazy=True, cascade='all, delete-orphan')

    @property
    def is_available(self):
        return self.copies_available > 0

    def __repr__(self):
        return f'<Book {self.title} by {self.author}>'


class Transaction(db.Model):
    __tablename__ = 'transactions'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    issue_date = db.Column(db.DateTime, default=utc_now, nullable=False)
    due_date = db.Column(db.DateTime, default=lambda: utc_now() + timedelta(days=14), nullable=False)
    return_date = db.Column(db.DateTime, nullable=True)
    fine_amount = db.Column(db.Float, default=0.0, nullable=False)
    status = db.Column(db.String(20), default='issued', nullable=False)  # 'issued', 'returned', 'overdue'

    def calculate_fine(self, current_time=None):
        """Calculates fine at ৳10 per day past due date."""
        if current_time is None:
            current_time = utc_now()

        effective_end = self.return_date if self.return_date else current_time
        if effective_end > self.due_date:
            days_late = (effective_end - self.due_date).days
            if days_late > 0:
                return round(days_late * 10, 2)
        return 0.0

    @property
    def is_overdue(self):
        if self.status == 'returned':
            return False
        return utc_now() > self.due_date

    @property
    def days_remaining(self):
        if self.status == 'returned':
            return 0
        diff = (self.due_date - utc_now()).days
        return diff

    def __repr__(self):
        return f'<Transaction {self.id} (User {self.user_id}, Book {self.book_id}, Status {self.status})>'


class Reservation(db.Model):
    __tablename__ = 'reservations'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('books.id'), nullable=False)
    reserved_on = db.Column(db.DateTime, default=utc_now, nullable=False)
    status = db.Column(db.String(20), default='pending', nullable=False)  # 'pending', 'fulfilled', 'cancelled'  # 'pending', 'fulfilled', 'cancelled'

    def __repr__(self):
        return f'<Reservation {self.id} (User {self.user_id}, Book {self.book_id}, Status {self.status})>'
