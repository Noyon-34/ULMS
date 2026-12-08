import os
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)
from sqlalchemy import func, or_, desc

from models import db, User, Book, Transaction, Reservation, utc_now, COU_DEPARTMENTS

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_NAME = "Admin"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin2026")


def ensure_single_admin():
    """Ensures the single system administrator account exists and no other admin exists."""
    other_admins = User.query.filter(
        User.role == 'admin',
        func.lower(User.email) != ADMIN_EMAIL.lower()
    ).all()
    for other in other_admins:
        other.role = 'student'

    admin = User.query.filter(func.lower(User.email) == ADMIN_EMAIL.lower()).first()
    if admin is None:
        admin = User(
            name=ADMIN_NAME,
            email=ADMIN_EMAIL,
            role='admin',
            student_id=None
        )
        admin.set_password(ADMIN_PASSWORD)
        db.session.add(admin)
    else:
        admin.role = 'admin'
        admin.email = ADMIN_EMAIL

    db.session.commit()
    return admin


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'comilla-uni-library-secret-2026')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///library.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = 'login'
    login_manager.login_message = 'Please log in to access this library service.'
    login_manager.login_message_category = 'info'
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.before_request
    def bootstrap_admin():
        if not app.config.get('TESTING') and not getattr(app, '_admin_bootstrapped', False):
            db.create_all()
            ensure_single_admin()
            app._admin_bootstrapped = True

    return app

app = create_app()

# ==========================================
# RBAC Decorators
# ==========================================
def role_required(allowed_roles):
    def decorator(f):
        @wraps(f)
        @login_required
        def decorated_function(*args, **kwargs):
            if current_user.role not in allowed_roles:
                flash("Access denied: You do not have permission to view that resource.", "danger")
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def admin_required(f):
    return role_required(['admin'])(f)

def librarian_required(f):
    return role_required(['librarian', 'admin'])(f)


# ==========================================
# Context Processors & Template Filters
# ==========================================
@app.context_processor
def inject_globals():
    now = utc_now()
    pending_reservations_count = 0
    if current_user.is_authenticated and current_user.role == 'student':
        pending_reservations_count = Reservation.query.filter_by(
            user_id=current_user.id, status='pending'
        ).count()
    return dict(now=now, pending_reservations_count=pending_reservations_count)

@app.template_filter('currency')
def currency_filter(value):
    try:
        return f"৳{float(value):,.2f}"
    except (ValueError, TypeError):
        return "৳0.00"


# ==========================================
# Public & Catalog Routes
# ==========================================
@app.route('/')
def index():
    featured_books = Book.query.order_by(Book.copies_available.desc()).limit(4).all()
    recent_books = Book.query.order_by(Book.added_on.desc()).limit(6).all()
    total_books = Book.query.count()
    total_copies = db.session.query(func.sum(Book.total_copies)).scalar() or 0
    available_copies = db.session.query(func.sum(Book.copies_available)).scalar() or 0
    total_genres = db.session.query(Book.genre).distinct().filter(Book.genre != None).count()

    is_staff = current_user.is_authenticated and current_user.role in ['admin', 'librarian']
    stats = {
        'total_books': total_books,
        'total_copies': total_copies,
        'available_copies': available_copies,
        'total_genres': total_genres,
        'is_staff': is_staff
    }
    if is_staff:
        stats['total_students'] = User.query.filter_by(role='student').count()
        stats['active_loans'] = Transaction.query.filter_by(status='issued').count()
    else:
        stats['total_students'] = None
        stats['active_loans'] = None

    return render_template('index.html', featured_books=featured_books, recent_books=recent_books, stats=stats)


@app.route('/books')
def books():
    query = request.args.get('q', '').strip()
    selected_genre = request.args.get('genre', '').strip()
    available_only = request.args.get('available', '').strip()

    books_query = Book.query

    if query:
        search_filter = or_(
            Book.title.ilike(f'%{query}%'),
            Book.author.ilike(f'%{query}%'),
            Book.isbn.ilike(f'%{query}%'),
            Book.description.ilike(f'%{query}%')
        )
        books_query = books_query.filter(search_filter)

    if selected_genre:
        books_query = books_query.filter(Book.genre == selected_genre)

    if available_only == '1':
        books_query = books_query.filter(Book.copies_available > 0)

    book_list = books_query.order_by(Book.title.asc()).all()

    # Get distinct genres for the filter menu
    genres = [g[0] for g in db.session.query(Book.genre).distinct().filter(Book.genre != None).order_by(Book.genre).all()]

    return render_template(
        'books.html',
        books=book_list,
        genres=genres,
        query=query,
        selected_genre=selected_genre,
        available_only=available_only
    )


@app.route('/books/<int:book_id>')
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)

    has_active_loan = False
    has_reservation = False
    if current_user.is_authenticated:
        has_active_loan = Transaction.query.filter_by(
            user_id=current_user.id, book_id=book.id, status='issued'
        ).first() is not None

        has_reservation = Reservation.query.filter_by(
            user_id=current_user.id, book_id=book.id, status='pending'
        ).first() is not None

    return render_template(
        'book_detail.html',
        book=book,
        has_active_loan=has_active_loan,
        has_reservation=has_reservation
    )


# ==========================================
# Authentication Routes
# ==========================================
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        student_id = request.form.get('student_id', '').strip()

        if not name or not email or not password:
            flash("Please fill in all required fields.", "warning")
            return render_template('register.html')

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "warning")
            return render_template('register.html')

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with this email address already exists.", "danger")
            return render_template('register.html')

        if student_id:
            existing_sid = User.query.filter_by(student_id=student_id).first()
            if existing_sid:
                flash("An account with this Student ID already exists.", "danger")
                return render_template('register.html')

        new_user = User(
            name=name,
            email=email,
            role='student',
            student_id=student_id or None
        )
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()

        login_user(new_user)
        flash(f"Welcome to the library, {name}! Your student account is ready.", "success")
        return redirect(url_for('books'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    selected_role = request.args.get('role', 'student').strip().lower()
    if selected_role not in ['student', 'librarian', 'admin']:
        selected_role = 'student'

    if request.method == 'POST':
        login_id = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))
        login_role = request.form.get('login_role', '').strip().lower()
        if login_role in ['student', 'librarian', 'admin']:
            selected_role = login_role

        # Support sign in via email or student ID (e.g. 12309034)
        user = User.query.filter(
            or_(
                func.lower(User.email) == login_id.lower(),
                User.student_id == login_id
            )
        ).first()

        if user and user.check_password(password):
            if login_role in ['student', 'librarian', 'admin'] and user.role != login_role:
                flash(
                    f"This account is registered as {user.role.title()}. Please use the {user.role.title()} Sign In tab.",
                    "warning"
                )
                return render_template('login.html', selected_role=selected_role)

            login_user(user, remember=remember)
            flash(f"Welcome back, {user.name}!", "success")

            next_page = request.args.get('next')
            if next_page and next_page.startswith('/'):
                return redirect(next_page)
            if user.role in ['admin', 'librarian']:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('my_books'))
        else:
            flash("Invalid email or password. Please try again.", "danger")

    return render_template('login.html', selected_role=selected_role)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for('login'))


# ==========================================
# Borrowing, Returning & Reservations
# ==========================================
@app.route('/borrow/<int:book_id>', methods=['POST', 'GET'])
@login_required
def borrow_book(book_id):
    book = Book.query.get_or_404(book_id)

    # Check copy availability
    if book.copies_available <= 0:
        flash(f"'{book.title}' currently has 0 copies available. You may reserve it instead.", "warning")
        return redirect(url_for('book_detail', book_id=book.id))

    # Check if user already has an active loan of this book
    active_loan = Transaction.query.filter_by(
        user_id=current_user.id, book_id=book.id, status='issued'
    ).first()
    if active_loan:
        flash(f"You already have an active loan for '{book.title}'.", "info")
        return redirect(url_for('my_books'))

    # Decrement available copies
    book.copies_available -= 1

    # Create transaction with 14-day due date
    issue_date = utc_now()
    due_date = issue_date + timedelta(days=14)
    transaction = Transaction(
        user_id=current_user.id,
        book_id=book.id,
        issue_date=issue_date,
        due_date=due_date,
        status='issued'
    )

    db.session.add(transaction)
    db.session.commit()

    flash(f"Successfully borrowed '{book.title}'! Due on {due_date.strftime('%B %d, %Y')}.", "success")
    return redirect(url_for('my_books'))


@app.route('/return/<int:transaction_id>', methods=['POST', 'GET'])
@login_required
def return_book(transaction_id):
    transaction = Transaction.query.get_or_404(transaction_id)

    # Permissions: either the borrower themselves or a staff member
    if transaction.user_id != current_user.id and current_user.role not in ['admin', 'librarian']:
        flash("Unauthorized: You cannot return another user's book.", "danger")
        return redirect(url_for('my_books'))

    if transaction.status == 'returned':
        flash("This book has already been marked as returned.", "info")
        return redirect(url_for('my_books'))

    now = utc_now()
    transaction.return_date = now

    # Calculate fine (৳10 per day late)
    fine = transaction.calculate_fine(now)
    transaction.fine_amount = fine
    transaction.status = 'returned'

    # Increment available copies
    book = transaction.book
    book.copies_available += 1

    # Check pending reservations to fulfill
    pending_res = Reservation.query.filter_by(
        book_id=book.id, status='pending'
    ).order_by(Reservation.reserved_on.asc()).first()

    fulfillment_notice = None
    if pending_res:
        pending_res.status = 'fulfilled'
        fulfillment_notice = f"Pending reservation for {pending_res.user.name} was marked as fulfilled!"

    db.session.commit()

    if fine > 0:
        flash(f"Book returned. Overdue fine incurred: ৳{fine:.2f} (৳10/day past due date).", "warning")
    else:
        flash(f"'{book.title}' returned successfully on time! No fines applied.", "success")

    if fulfillment_notice:
        flash(fulfillment_notice, "info")

    if current_user.role in ['admin', 'librarian'] and transaction.user_id != current_user.id:
        return redirect(url_for('admin_transactions'))
    return redirect(url_for('my_books'))


@app.route('/reserve/<int:book_id>', methods=['POST', 'GET'])
@login_required
def reserve_book(book_id):
    book = Book.query.get_or_404(book_id)

    if book.copies_available > 0:
        flash(f"Copies are currently available! You can borrow '{book.title}' directly.", "info")
        return redirect(url_for('book_detail', book_id=book.id))

    existing_res = Reservation.query.filter_by(
        user_id=current_user.id, book_id=book.id, status='pending'
    ).first()
    if existing_res:
        flash(f"You already have a pending reservation for '{book.title}'.", "info")
        return redirect(url_for('my_books'))

    reservation = Reservation(
        user_id=current_user.id,
        book_id=book.id,
        reserved_on=utc_now(),
        status='pending'
    )
    db.session.add(reservation)
    db.session.commit()

    flash(f"Reservation placed for '{book.title}'. You will be prioritized when a copy is returned.", "success")
    return redirect(url_for('my_books'))


@app.route('/my_books')
@login_required
def my_books():
    now = utc_now()

    # Active loans
    active_loans = Transaction.query.filter_by(
        user_id=current_user.id, status='issued'
    ).order_by(Transaction.due_date.asc()).all()

    # Update overdue status & calculate dynamic fine for display
    total_accrued_fines = 0.0
    for loan in active_loans:
        current_fine = loan.calculate_fine(now)
        total_accrued_fines += current_fine

    # Past loans
    past_loans = Transaction.query.filter_by(
        user_id=current_user.id, status='returned'
    ).order_by(Transaction.return_date.desc()).all()

    # Active reservations
    reservations = Reservation.query.filter_by(
        user_id=current_user.id
    ).order_by(Reservation.reserved_on.desc()).all()

    return render_template(
        'my_books.html',
        active_loans=active_loans,
        past_loans=past_loans,
        reservations=reservations,
        total_accrued_fines=total_accrued_fines,
        now=now
    )


# ==========================================
# Admin & Librarian Management Routes
# ==========================================
@app.route('/admin/dashboard')
@librarian_required
def admin_dashboard():
    now = utc_now()

    total_books = Book.query.count()
    total_copies = db.session.query(func.sum(Book.total_copies)).scalar() or 0
    active_loans_count = Transaction.query.filter_by(status='issued').count()
    total_users = User.query.count()
    total_fines_collected = db.session.query(func.sum(Transaction.fine_amount)).filter_by(status='returned').scalar() or 0.0

    # Overdue loans report: issued transactions where due_date < now
    overdue_transactions = Transaction.query.filter(
        Transaction.status.in_(['issued', 'overdue']),
        Transaction.due_date < now
    ).order_by(Transaction.due_date.asc()).all()

    # Most borrowed books report
    most_borrowed_query = (
        db.session.query(Book, func.count(Transaction.id).label('borrow_count'))
        .join(Transaction, Book.id == Transaction.book_id)
        .group_by(Book.id)
        .order_by(desc('borrow_count'))
        .limit(6)
        .all()
    )

    # Genre distribution for analytics chart
    genre_data = (
        db.session.query(Book.genre, func.count(Book.id))
        .group_by(Book.genre)
        .all()
    )
    genre_labels = [g[0] or 'Uncategorized' for g in genre_data]
    genre_counts = [g[1] for g in genre_data]

    stats = {
        'total_books': total_books,
        'total_copies': total_copies,
        'active_loans': active_loans_count,
        'overdue_count': len(overdue_transactions),
        'total_users': total_users,
        'fines_collected': total_fines_collected
    }

    return render_template(
        'admin_dashboard.html',
        stats=stats,
        overdue_transactions=overdue_transactions,
        most_borrowed=most_borrowed_query,
        genre_labels=genre_labels,
        genre_counts=genre_counts,
        now=now
    )


@app.route('/admin/books')
@librarian_required
def admin_books():
    q = request.args.get('q', '').strip()
    query = Book.query
    if q:
        query = query.filter(
            or_(Book.title.ilike(f'%{q}%'), Book.author.ilike(f'%{q}%'), Book.isbn.ilike(f'%{q}%'))
        )
    books_list = query.order_by(Book.added_on.desc()).all()
    return render_template('admin_books.html', books=books_list, q=q)


@app.route('/admin/add_book', methods=['GET', 'POST'])
@librarian_required
def add_book():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        author = request.form.get('author', '').strip()
        isbn = request.form.get('isbn', '').strip()
        genre = request.form.get('genre', '').strip()
        description = request.form.get('description', '').strip()
        try:
            total_copies = int(request.form.get('total_copies', 1))
            if total_copies < 1:
                total_copies = 1
        except ValueError:
            total_copies = 1

        if not title or not author or not isbn or not description:
            flash("Title, author, ISBN, and description are required fields.", "warning")
            return render_template('add_book.html', is_edit=False, departments=COU_DEPARTMENTS)

        existing = Book.query.filter_by(isbn=isbn).first()
        if existing:
            flash(f"A book with ISBN {isbn} already exists ('{existing.title}').", "danger")
            return render_template('add_book.html', is_edit=False, departments=COU_DEPARTMENTS)

        new_book = Book(
            title=title,
            author=author,
            isbn=isbn,
            genre=genre,
            description=description,
            total_copies=total_copies,
            copies_available=total_copies
        )

        db.session.add(new_book)
        db.session.commit()

        flash(f"Book '{title}' added successfully!", "success")
        return redirect(url_for('book_detail', book_id=new_book.id))

    return render_template('add_book.html', is_edit=False, book=None, departments=COU_DEPARTMENTS)


@app.route('/admin/edit_book/<int:book_id>', methods=['GET', 'POST'])
@librarian_required
def edit_book(book_id):
    book = Book.query.get_or_404(book_id)

    if request.method == 'POST':
        book.title = request.form.get('title', '').strip() or book.title
        book.author = request.form.get('author', '').strip() or book.author
        book.genre = request.form.get('genre', '').strip() or book.genre
        book.description = request.form.get('description', '').strip() or book.description

        try:
            new_total = int(request.form.get('total_copies', book.total_copies))
            if new_total >= 1:
                # Adjust available copies proportionally
                difference = new_total - book.total_copies
                book.total_copies = new_total
                book.copies_available = max(0, book.copies_available + difference)
        except ValueError:
            pass

        db.session.commit()

        flash(f"Book '{book.title}' updated successfully.", "success")
        return redirect(url_for('book_detail', book_id=book.id))

    return render_template('add_book.html', is_edit=True, book=book, departments=COU_DEPARTMENTS)


@app.route('/admin/delete_book/<int:book_id>', methods=['POST'])
@librarian_required
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)

    # Check for active borrowings
    active = Transaction.query.filter_by(book_id=book.id, status='issued').first()
    if active:
        flash(f"Cannot delete '{book.title}' because it has active unreturned loans.", "danger")
        return redirect(url_for('admin_books'))

    title = book.title
    db.session.delete(book)
    db.session.commit()

    flash(f"Book '{title}' has been removed from the catalog.", "info")
    return redirect(url_for('admin_books'))


@app.route('/admin/transactions')
@librarian_required
def admin_transactions():
    status_filter = request.args.get('status', 'all').strip()
    search = request.args.get('q', '').strip()

    query = Transaction.query.join(User).join(Book)

    if status_filter != 'all':
        query = query.filter(Transaction.status == status_filter)

    if search:
        query = query.filter(
            or_(
                User.name.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
                Book.title.ilike(f'%{search}%'),
                Book.isbn.ilike(f'%{search}%')
            )
        )

    transactions = query.order_by(Transaction.issue_date.desc()).all()
    now = utc_now()

    return render_template(
        'admin_transactions.html',
        transactions=transactions,
        status_filter=status_filter,
        search=search,
        now=now
    )


@app.route('/admin/users', methods=['GET', 'POST'])
@admin_required
def admin_users():
    if request.method == 'POST':
        user_id = request.form.get('user_id')
        new_role = request.form.get('role')
        if user_id and new_role in ['student', 'librarian']:
            target_user = db.session.get(User, int(user_id))
            if target_user:
                if target_user.role == 'admin' or target_user.email.lower() == ADMIN_EMAIL.lower():
                    flash("The primary administrator account cannot be modified.", "warning")
                else:
                    target_user.role = new_role
                    db.session.commit()
                    flash(f"Updated {target_user.name}'s role to {new_role}.", "success")
        elif new_role == 'admin':
            flash("Only one administrator account is permitted in the system.", "danger")
        return redirect(url_for('admin_users'))

    search = request.args.get('q', '').strip()
    users_query = User.query
    if search:
        users_query = users_query.filter(
            or_(User.name.ilike(f'%{search}%'), User.email.ilike(f'%{search}%'), User.student_id.ilike(f'%{search}%'))
        )
    users = users_query.order_by(User.role.asc(), User.name.asc()).all()
    return render_template('admin_users.html', users=users, search=search)


@app.route('/admin/create_librarian', methods=['POST'])
@admin_required
def create_librarian():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip().lower()
    password = request.form.get('password', '')

    if not name or not email or not password:
        flash("Name, email, and password are required to create a librarian account.", "warning")
        return redirect(url_for('admin_users'))

    if len(password) < 6:
        flash("Librarian password must be at least 6 characters long.", "warning")
        return redirect(url_for('admin_users'))

    if email == ADMIN_EMAIL.lower():
        flash("This email is reserved for the system administrator.", "danger")
        return redirect(url_for('admin_users'))

    existing_user = User.query.filter(func.lower(User.email) == email).first()
    if existing_user:
        flash("An account with this email address already exists.", "danger")
        return redirect(url_for('admin_users'))

    librarian = User(
        name=name,
        email=email,
        role='librarian',
        student_id=None
    )
    librarian.set_password(password)
    db.session.add(librarian)
    db.session.commit()

    flash(f"Librarian account for '{name}' ({email}) created successfully. They can now sign in.", "success")
    return redirect(url_for('admin_users'))


@app.route('/admin/delete_user/<int:user_id>', methods=['POST'])
@admin_required
def delete_user(user_id):
    target_user = db.session.get(User, user_id)
    if not target_user:
        flash("User account not found.", "warning")
        return redirect(url_for('admin_users'))

    if target_user.role == 'admin' or target_user.email.lower() == ADMIN_EMAIL.lower() or target_user.id == current_user.id:
        flash("The administrator account cannot be deleted.", "danger")
        return redirect(url_for('admin_users'))

    active_loan = Transaction.query.filter_by(user_id=target_user.id, status='issued').first()
    if active_loan:
        flash(f"Cannot delete '{target_user.name}' because they have active unreturned loans.", "danger")
        return redirect(url_for('admin_users'))

    name = target_user.name
    db.session.delete(target_user)
    db.session.commit()
    flash(f"User account '{name}' has been removed.", "info")
    return redirect(url_for('admin_users'))


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        ensure_single_admin()
    app.run(debug=True, port=5000)
