import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Horrorverse AI local API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run("horrorverse.api:app", host=args.host, port=args.port, reload=True)


if __name__ == "__main__":
    main()
