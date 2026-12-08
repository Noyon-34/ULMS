from datetime import datetime, timedelta
from flask import Flask
from models import db, User, Book, Transaction, Reservation
import os

def create_seed_app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///library.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)
    return app

def seed_database():
    app = create_seed_app()
    with app.app_context():
        # Clear existing tables
        db.drop_all()
        db.create_all()
        print("Database tables created cleanly.")

        # 1. Create the Single System Admin
        admin = User(
            name="Admin",
            email="admin@gmail.com",
            role="admin",
            student_id=None
        )
        admin.set_password("admin2026")

        db.session.add(admin)
        db.session.commit()
        print("Default single admin created:")
        print("  Admin — admin@gmail.com")
        print("  (Librarian accounts are created by the Admin; students register individually)")

        # 2. Seed 10 Books for the Department of Information and Communication Technology (ICT), Comilla University
        sample_books = [
            {
                "title": "Computer Networking: A Top-Down Approach",
                "author": "James F. Kurose, Keith W. Ross",
                "isbn": "978-0136681557",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Modern introduction to computer networks, Internet protocols, TCP/IP architecture, wireless networking, and network security.",
                "total_copies": 4,
                "copies_available": 4
            },
            {
                "title": "Data Communications and Networking",
                "author": "Behrouz A. Forouzan",
                "isbn": "978-0073376226",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Detailed coverage of physical and data link layers, signal transmission, switching, routing, and telecommunication standards.",
                "total_copies": 3,
                "copies_available": 3
            },
            {
                "title": "Digital Logic and Computer Design",
                "author": "M. Morris Mano",
                "isbn": "978-0132145107",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Foundational textbook on Boolean algebra, combinational and sequential logic circuits, registers, counters, and digital hardware design.",
                "total_copies": 4,
                "copies_available": 3
            },
            {
                "title": "Signals and Systems",
                "author": "Alan V. Oppenheim, Alan S. Willsky, S. Hamid Nawab",
                "isbn": "978-0138147570",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Comprehensive treatment of continuous-time and discrete-time signals, LTI systems, Fourier analysis, Laplace transforms, and Z-transforms.",
                "total_copies": 3,
                "copies_available": 3
            },
            {
                "title": "Operating System Concepts",
                "author": "Abraham Silberschatz, Peter B. Galvin, Greg Gagne",
                "isbn": "978-1119800361",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Core principles of operating systems including process management, concurrency, memory management, file systems, and virtualization.",
                "total_copies": 3,
                "copies_available": 2
            },
            {
                "title": "Database System Concepts",
                "author": "Abraham Silberschatz, Henry F. Korth, S. Sudarshan",
                "isbn": "978-0078022159",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Foundational guide to relational database design, SQL, transaction management, indexing, and distributed data storage.",
                "total_copies": 3,
                "copies_available": 0
            },
            {
                "title": "Introduction to Algorithms",
                "author": "Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest, Clifford Stein",
                "isbn": "978-0262046305",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Comprehensive textbook covering fundamental algorithms, data structures, graph theory, dynamic programming, and complexity analysis.",
                "total_copies": 4,
                "copies_available": 4
            },
            {
                "title": "Wireless Communications: Principles and Practice",
                "author": "Theodore S. Rappaport",
                "isbn": "978-0130422323",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Essential guide to cellular radio systems, mobile propagation models, modulation techniques, multiple access, and wireless networking.",
                "total_copies": 2,
                "copies_available": 2
            },
            {
                "title": "Cryptography and Network Security: Principles and Practice",
                "author": "William Stallings",
                "isbn": "978-0134444284",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Practical and theoretical coverage of symmetric/asymmetric encryption, hash functions, authentication, TLS, and network defense.",
                "total_copies": 3,
                "copies_available": 3
            },
            {
                "title": "Microprocessor Architecture, Programming, and Applications with the 8085",
                "author": "Ramesh S. Gaonkar",
                "isbn": "978-8188428014",
                "genre": "Information and Communication Technology (ICT)",
                "description": "Classic textbook on microprocessor architecture, assembly language programming, memory interfacing, interrupts, and peripheral devices.",
                "total_copies": 3,
                "copies_available": 3
            },
        ]

        book_objects = []
        for b in sample_books:
            book_obj = Book(
                title=b["title"],
                author=b["author"],
                isbn=b["isbn"],
                genre=b["genre"],
                description=b["description"],
                total_copies=b["total_copies"],
                copies_available=b["copies_available"]
            )
            book_objects.append(book_obj)

        db.session.add_all(book_objects)
        db.session.commit()
        print(f"Seeded {len(book_objects)} books across multiple genres.")

if __name__ == "__main__":
    seed_database()
