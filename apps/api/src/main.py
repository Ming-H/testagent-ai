"""TestAgent AI API Service."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.routers import tests, executions, agents

app = FastAPI(
    title="TestAgent AI API",
    description="AI-Powered Test Automation Platform",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tests.router, prefix="/api/v1/tests", tags=["tests"])
app.include_router(executions.router, prefix="/api/v1/executions", tags=["executions"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])


@app.get("/")
async def root():
    return {
        "name": "TestAgent AI",
        "version": "0.1.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
