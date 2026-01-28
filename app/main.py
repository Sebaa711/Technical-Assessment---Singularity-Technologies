from fastapi import FastAPI
from .routers import contracts, customers

app = FastAPI()

app.include_router(contracts.router)
app.include_router(customers.router)

@app.get("/")
def read_root():
    return {"Hello": "World"}
