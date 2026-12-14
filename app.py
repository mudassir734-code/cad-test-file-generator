"""Entry point: ``python app.py`` or ``uvicorn app:app --reload``."""

from cadgen.main import create_app

app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
