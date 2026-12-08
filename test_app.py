import os
import unittest
from datetime import datetime, timedelta

os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

from app import app, db, ensure_single_admin, ADMIN_EMAIL, ADMIN_PASSWORD
from models import User, Book, Transaction, Reservation, utc_now

class ULMSIntegrationTestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

        with app.app_context():
            db.create_all()
            # Seed test data (single admin is admin@gmail.com / admin2026)
            self.admin = User(name="Noyon", email=ADMIN_EMAIL, role="admin")
            self.admin.set_password(ADMIN_PASSWORD)

            self.librarian = User(name="Test Librarian", email="librarian@test.edu", role="librarian")
            self.librarian.set_password("Librarian123!")

            self.student = User(name="Test Student", email="student@test.edu", role="student", student_id="STU-001")
            self.student.set_password("Student123!")

            # 3 Books
            self.book1 = Book(
                title="Clean Architecture",
                author="Robert C. Martin",
                isbn="978-0134494166",
                genre="Computer Science",
                description="Software craftsmanship, modular design, boundaries, dependency inversion, clean software systems.",
                total_copies=2,
                copies_available=2
            )
            self.book2 = Book(
                title="Refactoring: Improving the Design of Existing Code",
                author="Martin Fowler",
                isbn="978-0134757599",
                genre="Computer Science",
                description="Principles of refactoring, code smells, bad architecture, unit tests, clean maintainable software engineering.",
                total_copies=2,
                copies_available=2
            )
            self.book3 = Book(
                title="Out of Stock Algorithms",
                author="Jane Algorithmist",
                isbn="978-1111111111",
                genre="Computer Science",
                description="Advanced algorithms and data structures.",
                total_copies=1,
                copies_available=0
            )

            db.session.add_all([self.admin, self.librarian, self.student, self.book1, self.book2, self.book3])
            db.session.commit()

            self.admin_id = self.admin.id
            self.librarian_id = self.librarian.id
            self.student_id = self.student.id
            self.book1_id = self.book1.id
            self.book2_id = self.book2.id
            self.book3_id = self.book3.id

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    def login(self, email, password, login_role=None):
        data = {'email': email, 'password': password}
        if login_role:
            data['login_role'] = login_role
        return self.client.post('/login', data=data, follow_redirects=True)

    def logout(self):
        return self.client.get('/logout', follow_redirects=True)

    def test_01_public_routes(self):
        """Test home and catalog pages render without login."""
        res_home = self.client.get('/')
        self.assertEqual(res_home.status_code, 200)
        self.assertIn(b"Comilla University Library", res_home.data)
        self.assertIn(b"Admin Sign In", res_home.data)
        self.assertIn(b"Librarian Sign In", res_home.data)
        self.assertIn(b"Student Sign In", res_home.data)
        self.assertNotIn(b"Semantic AI", res_home.data)
        self.assertNotIn(b"Library AI Assistant", res_home.data)
        # Demo credentials and confidential statistics must not appear for public visitors
        self.assertNotIn(b"Quick Demo", res_home.data)
        self.assertNotIn(b"Circulating Loans", res_home.data)
        self.assertNotIn(b"Enrolled Scholars", res_home.data)
        self.assertIn(b"Available Titles", res_home.data)

        res_catalog = self.client.get('/books')
        self.assertEqual(res_catalog.status_code, 200)
        self.assertIn(b"Clean Architecture", res_catalog.data)

        res_search = self.client.get('/books?q=Fowler')
        self.assertEqual(res_search.status_code, 200)
        self.assertIn(b"Refactoring", res_search.data)
        self.assertNotIn(b"Clean Architecture", res_search.data)

        res_detail = self.client.get(f'/books/{self.book1_id}')
        self.assertEqual(res_detail.status_code, 200)
        self.assertIn(b"Clean Architecture", res_detail.data)
        self.assertNotIn(b"Similar Books", res_detail.data)

        res_login_student = self.client.get('/login?role=student')
        self.assertEqual(res_login_student.status_code, 200)
        self.assertIn(b"Enter an email address or Student ID", res_login_student.data)

        res_login_admin = self.client.get('/login?role=admin')
        self.assertEqual(res_login_admin.status_code, 200)
        self.assertIn(b"Enter an email address", res_login_admin.data)
        self.assertNotIn(b"admin@gmail.com", res_login_admin.data)

        res_login_lib = self.client.get('/login?role=librarian')
        self.assertEqual(res_login_lib.status_code, 200)
        self.assertIn(b"Enter an email address", res_login_lib.data)

        res_register = self.client.get('/register')
        self.assertEqual(res_register.status_code, 200)
        self.assertIn(b"Email Address", res_register.data)
        self.assertNotIn(b"University Email Address", res_register.data)
        self.assertNotIn(b"Jordan Smith", res_register.data)
        self.assertNotIn(b"12309034", res_register.data)

    def test_02_registration_and_auth(self):
        """Test registration, duplicate email rejection, and authentication."""
        # Register new student
        res = self.client.post('/register', data={
            'name': 'New Scholar',
            'email': 'scholar@test.edu',
            'password': 'Password123!',
            'student_id': 'STU-999'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Welcome to the library", res.data)

        self.logout()

        # Try duplicate registration
        res_dup = self.client.post('/register', data={
            'name': 'Scholar Clone',
            'email': 'scholar@test.edu',
            'password': 'Password123!',
            'student_id': 'STU-999'
        }, follow_redirects=True)
        self.assertIn(b"already exists", res_dup.data)

        # Login with wrong credentials
        res_bad = self.login('scholar@test.edu', 'WrongPass')
        self.assertIn(b"Invalid email or password", res_bad.data)

        # Login with correct credentials
        res_good = self.login('scholar@test.edu', 'Password123!')
        self.assertIn(b"Welcome back", res_good.data)

    def test_03_role_based_access_control(self):
        """Test students cannot access admin routes or confidential stats, while admins can."""
        self.login('student@test.edu', 'Student123!')

        # Student attempting to access admin dashboard
        res = self.client.get('/admin/dashboard', follow_redirects=True)
        self.assertIn(b"Access denied", res.data)

        # Student attempting to add a book
        res_add = self.client.get('/admin/add_book', follow_redirects=True)
        self.assertIn(b"Access denied", res_add.data)

        # Student visiting home page cannot see confidential stats
        res_home_student = self.client.get('/')
        self.assertNotIn(b"Circulating Loans", res_home_student.data)
        self.assertNotIn(b"Enrolled Scholars", res_home_student.data)

        self.logout()

        # Admin login via Admin Sign In option
        res_admin_login = self.login('admin@gmail.com', 'admin2026', login_role='admin')
        self.assertIn(b"Welcome back", res_admin_login.data)
        res_admin = self.client.get('/admin/dashboard')
        self.assertEqual(res_admin.status_code, 200)
        self.assertIn(b"Library Operations", res_admin.data)

        # Admin visiting home page sees confidential staff metrics
        res_home_admin = self.client.get('/')
        self.assertIn(b"Circulating Loans", res_home_admin.data)
        self.assertIn(b"Enrolled Scholars", res_home_admin.data)

        # Role mismatch on sign-in tabs should be rejected
        self.logout()
        res_wrong_tab = self.login('student@test.edu', 'Student123!', login_role='admin')
        self.assertIn(b"Please use the Student Sign In tab", res_wrong_tab.data)

    def test_04_my_books_page(self):
        """Test student my_books page renders without AI recommendations."""
        self.login('student@test.edu', 'Student123!')
        res = self.client.get('/my_books')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Currently Borrowed Books", res.data)
        self.assertNotIn(b"Recommended Titles", res.data)

    def test_05_borrowing_and_returning(self):
        """Test borrowing decrements copies, blocked on 0 copies, and return increments copies."""
        self.login('student@test.edu', 'Student123!')

        with app.app_context():
            b1 = Book.query.filter_by(title="Clean Architecture").first()
            b1_id = b1.id
            init_copies = b1.copies_available

        # Borrow available book
        res = self.client.post(f'/borrow/{b1_id}', follow_redirects=True)
        self.assertIn(b"Successfully borrowed", res.data)

        with app.app_context():
            b1 = Book.query.get(b1_id)
            self.assertEqual(b1.copies_available, init_copies - 1)
            tx = Transaction.query.filter_by(book_id=b1_id, status='issued').first()
            self.assertIsNotNone(tx)
            tx_id = tx.id

        # Try to borrow out-of-stock book
        with app.app_context():
            b_out = Book.query.filter_by(title="Out of Stock Algorithms").first()
            b_out_id = b_out.id

        res_blocked = self.client.post(f'/borrow/{b_out_id}', follow_redirects=True)
        self.assertIn(b"currently has 0 copies available", res_blocked.data)

        # Return the borrowed book on time
        res_ret = self.client.post(f'/return/{tx_id}', follow_redirects=True)
        self.assertIn(b"returned successfully on time", res_ret.data)

        with app.app_context():
            b1 = db.session.get(Book, b1_id)
            self.assertEqual(b1.copies_available, init_copies)
            tx = db.session.get(Transaction, tx_id)
            self.assertEqual(tx.status, 'returned')
            self.assertEqual(tx.fine_amount, 0.0)

    def test_06_overdue_fine_calculation(self):
        """Test fine calculation (৳10/day) on return of an overdue loan."""
        self.login('student@test.edu', 'Student123!')

        with app.app_context():
            b = Book.query.filter_by(title="Clean Architecture").first()
            now = utc_now()
            # Create a transaction whose due date was 4 days ago
            tx = Transaction(
                user_id=self.student_id,
                book_id=b.id,
                issue_date=now - timedelta(days=18),
                due_date=now - timedelta(days=4),
                status='issued'
            )
            b.copies_available -= 1
            db.session.add(tx)
            db.session.commit()
            tx_id = tx.id

        # Return the overdue book
        res = self.client.post(f'/return/{tx_id}', follow_redirects=True)
        # 4 days * ৳10 = ৳40.00
        self.assertIn(b"Overdue fine incurred:", res.data)
        self.assertIn(b"40.00", res.data)

        with app.app_context():
            tx = db.session.get(Transaction, tx_id)
            self.assertEqual(tx.status, 'returned')
            self.assertEqual(tx.fine_amount, 40.00)

    def test_07_reservation_fulfillment(self):
        """Test reserving an out-of-stock book and auto-fulfillment on return."""
        self.login('student@test.edu', 'Student123!')

        with app.app_context():
            b_out = Book.query.filter_by(title="Out of Stock Algorithms").first()
            b_out_id = b_out.id

        # Place reservation
        res = self.client.post(f'/reserve/{b_out_id}', follow_redirects=True)
        self.assertIn(b"Reservation placed", res.data)

        with app.app_context():
            r = Reservation.query.filter_by(book_id=b_out_id, status='pending').first()
            self.assertIsNotNone(r)

            # Simulate an active loan for this book being returned
            now = utc_now()
            tx = Transaction(
                user_id=self.admin_id,
                book_id=b_out_id,
                issue_date=now - timedelta(days=5),
                due_date=now + timedelta(days=9),
                status='issued'
            )
            db.session.add(tx)
            db.session.commit()
            tx_id = tx.id

        # Return the book as admin
        self.logout()
        self.login('admin@gmail.com', 'admin2026', login_role='admin')
        res_ret = self.client.post(f'/return/{tx_id}', follow_redirects=True)
        self.assertIn(b"marked as fulfilled", res_ret.data)

        with app.app_context():
            r = Reservation.query.filter_by(book_id=b_out_id).first()
            self.assertEqual(r.status, 'fulfilled')

    def test_08_admin_creates_librarian_and_single_admin_enforced(self):
        """Only admin can create librarian accounts, librarians can sign in, and only one admin can exist."""
        # 1. Student and Librarian cannot access create_librarian or admin_users
        self.login('student@test.edu', 'Student123!')
        res_stu = self.client.post('/admin/create_librarian', data={
            'name': 'Unauthorized',
            'email': 'unauth@test.edu',
            'password': 'Password123!'
        }, follow_redirects=True)
        self.assertIn(b"Access denied", res_stu.data)
        self.logout()

        self.login('librarian@test.edu', 'Librarian123!', login_role='librarian')
        res_lib = self.client.get('/admin/users', follow_redirects=True)
        self.assertIn(b"Access denied", res_lib.data)
        self.logout()

        # 2. Admin signs in and creates a new librarian account
        self.login('admin@gmail.com', 'admin2026', login_role='admin')
        res_create = self.client.post('/admin/create_librarian', data={
            'name': 'Created Librarian',
            'email': 'newlib@university.edu',
            'password': 'LibPass2026!'
        }, follow_redirects=True)
        self.assertEqual(res_create.status_code, 200)
        self.assertIn(b"created successfully", res_create.data)

        # 3. Admin cannot promote anyone else to admin or demote self
        res_promote = self.client.post('/admin/users', data={
            'user_id': self.student_id,
            'role': 'admin'
        }, follow_redirects=True)
        self.assertIn(b"Only one administrator account is permitted", res_promote.data)

        res_demote = self.client.post('/admin/users', data={
            'user_id': self.admin_id,
            'role': 'student'
        }, follow_redirects=True)
        self.assertIn(b"cannot be modified", res_demote.data)

        self.logout()

        # 4. Newly created librarian can sign in via Librarian Sign In tab without registering
        res_lib_login = self.login('newlib@university.edu', 'LibPass2026!', login_role='librarian')
        self.assertIn(b"Welcome back, Created Librarian!", res_lib_login.data)
        self.assertIn(b"Library Operations", res_lib_login.data)

        # 5. ensure_single_admin keeps only admin@gmail.com as admin
        with app.app_context():
            extra_admin = User(name="Fake Admin", email="fakeadmin@test.edu", role="admin")
            extra_admin.set_password("Fake123!")
            db.session.add(extra_admin)
            db.session.commit()

            ensure_single_admin()
            admins = User.query.filter_by(role='admin').all()
            self.assertEqual(len(admins), 1)
            self.assertEqual(admins[0].email, 'admin@gmail.com')

if __name__ == '__main__':
    unittest.main()
