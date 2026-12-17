"""Sets up anything missing, then starts the API and the web app.

    python run.py
"""
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def run(command, folder):
    subprocess.run(command, cwd=folder, check=True)


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is needed.")
    npm = shutil.which("npm")
    if not npm:
        sys.exit("Node.js is needed. Install the LTS version from https://nodejs.org and reopen the terminal.")

    # A marker file is written only after an install finishes, so a failed one is retried.
    ready = BACKEND / ".venv" / "installed"
    if not ready.exists():
        print("Setting up Python packages (first run only)...")
        venv.create(BACKEND / ".venv", with_pip=True)
        run([str(PYTHON), "-m", "pip", "install", "-q", "-r", "requirements.txt"], BACKEND)
        ready.touch()
    if not (FRONTEND / "node_modules" / ".package-lock.json").exists():
        print("Installing web packages (first run only)...")
        run([npm, "install"], FRONTEND)

    run([str(PYTHON), "seed.py"], BACKEND)
    api = subprocess.Popen([str(PYTHON), "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=BACKEND)
    print("\nOpen http://localhost:5173  (press Ctrl+C to stop)\n")
    try:
        run([npm, "run", "dev"], FRONTEND)
    except KeyboardInterrupt:
        pass
    finally:
        api.terminate()


if __name__ == "__main__":
    main()
