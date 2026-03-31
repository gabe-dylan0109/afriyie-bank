from app import app, db

print("Connecting to the app...")
with app.app_context():
    print("Dropping existing tables (clean reset)...")
    db.drop_all()
    print("Creating all database tables...")
    db.create_all()
    print("Database tables created successfully!")
print("Done.")
