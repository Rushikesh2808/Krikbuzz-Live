from sqlalchemy import select
from .database import SessionLocal
from .models import User

def create_admin():
    email = input("Enter registered admin email: ").strip().lower()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            print("User not found. Register the account first.")
            return
        user.role = "admin"
        db.commit()
        print(f"{user.email} is now an admin.")

if __name__ == "__main__":
    create_admin()