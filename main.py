from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel
from typing import Optional, List
import uvicorn
from fastapi import Query

DATABASE_URL = "postgresql://postgres:12345@localhost/fastapi_simple"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class UserDB(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    age = Column(Integer)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="FastAPI + PostgreSQL + SQLAlchemy")

class UserBase(BaseModel):
    name: str
    email: str
    age: int

class UserCreate(UserBase):
    pass

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    age: Optional[int] = None

class UserResponse(UserBase):
    id: int
    
    class Config:
        from_attributes = True  

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/users", response_model=List[UserResponse])
def get_all_users(db: Session = Depends(get_db)):
    users = db.query(UserDB).all()
    return users

@app.get("/users/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    return user

@app.post("/users", response_model=UserResponse)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(UserDB).filter(UserDB.email == user.email).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Email уже используется")
    db_user = UserDB(**user.model_dump())
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@app.put("/users/{user_id}", response_model=UserResponse)
def update_user(user_id: int, user_update: UserUpdate, db: Session = Depends(get_db)):
    db_user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    update_data = user_update.model_dump(exclude_unset=True)
    
    if not update_data:
        raise HTTPException(status_code=400, detail="Нет данных для обновления")
    
    if 'email' in update_data and update_data['email'] != db_user.email:
        existing_user = db.query(UserDB).filter(
            UserDB.email == update_data['email']
        ).first()
        if existing_user:
            raise HTTPException(status_code=400, detail="Email уже используется")
    
    for field, value in update_data.items():
        setattr(db_user, field, value)
    
    db.commit()
    db.refresh(db_user)
    return db_user

@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    db_user = db.query(UserDB).filter(UserDB.id == user_id).first()
    if db_user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")
    
    db.delete(db_user)
    db.commit()
    return {"message": f"Пользователь {user_id} удален"}

@app.get("/users/age/{min_age}", response_model=List[UserResponse])
def get_users_by_age(min_age: int, db: Session = Depends(get_db)):
    users = db.query(UserDB).filter(UserDB.age >= min_age).order_by(UserDB.age).all()
    return users

@app.get("/users/filter/", response_model=List[UserResponse])
def filter_users(
    min_age: Optional[int] = Query(None, ge=0),
    max_age: Optional[int] = Query(None, ge=0),
    name_contains: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(UserDB)
    if min_age:
        query = query.filter(UserDB.age >= min_age)
    if max_age:
        query = query.filter(UserDB.age <= max_age)
    if name_contains:
        query = query.filter(UserDB.name.contains(name_contains))
    return query.all()


@app.put("/bulk-increment")
def bulk_increment_age(
    increment: int = Query(1, ge=1, le=10, description="На сколько увеличить возраст"),
    db: Session = Depends(get_db)
):
    try:
        users = db.query(UserDB).all()
        
        if not users:
            return {"message": "Нет пользователей в базе"}

        for user in users:
            user.age += increment
        
        db.commit()
        
        return {
            "message": f"Возраст увеличен на {increment} лет всем пользователям",
            "users_updated": len(users),
            "increment": increment
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Ошибка при обновлении: {str(e)}")

if __name__ == "__main__":
    uvicorn.run("main:app", reload=True)