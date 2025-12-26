from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List
from contextlib import asynccontextmanager
import databases

class User(BaseModel):
    name: str
    email: str
    age: int

db = databases.Database("postgresql+asyncpg://postgres:12345@localhost/fastapi_simple")

@asynccontextmanager
async def lifespan(app: FastAPI):
    await db.connect()
    await db.execute("""
        CREATE TABLE IF NOT EXISTS async_users (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100),
            email VARCHAR(100),
            age INTEGER
        )
    """)
    yield
    await db.disconnect()

app = FastAPI(lifespan=lifespan)

@app.get("/async/users")
async def get_users():
    return await db.fetch_all("SELECT * FROM async_users")

@app.post("/async/users")
async def create_user(user: User):
    existing = await db.fetch_one(
        "SELECT id FROM async_users WHERE email = :email",
        {"email": user.email}
    )
    if existing:
        raise HTTPException(400, "Email уже используется")
    
    query = """
    INSERT INTO async_users (name, email, age) 
    VALUES (:name, :email, :age) 
    RETURNING id, name, email, age
    """
    return await db.fetch_one(query, user.model_dump())

@app.put("/async/users/{user_id}")
async def update_user(user_id: int, user: User):
    existing = await db.fetch_one(
        "SELECT id FROM async_users WHERE id = :id",
        {"id": user_id}
    )
    if not existing:
        raise HTTPException(404, "Пользователь не найден")
    
    await db.execute("""
        UPDATE async_users 
        SET name = :name, email = :email, age = :age 
        WHERE id = :id
    """, {"id": user_id, **user.model_dump()})
    
    return {"message": "Обновлено", **user.model_dump()}

@app.get("/async/users/search")
async def search_users(
    min_age: Optional[int] = Query(None),
    name: Optional[str] = Query(None)
):
    query = "SELECT * FROM async_users WHERE 1=1"
    params = {}
    
    if min_age:
        query += " AND age >= :min_age"
        params["min_age"] = min_age
    if name:
        query += " AND name ILIKE :name"
        params["name"] = f"%{name}%"
    
    return await db.fetch_all(query, params)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("asyncmain:app",reload=True)