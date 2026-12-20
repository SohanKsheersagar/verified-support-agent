"""Create a new local stack configuration. Never replace existing credentials."""

from pathlib import Path
import secrets

if __name__ == "__main__":
    folder = Path(".local")
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "stack.env"
    with path.open("x") as output:
        path.chmod(0o600)
        for name in ("DB_ADMIN_PASSWORD", "TRAILHEAD_PASSWORD"):
            output.write(name + "=" + secrets.token_hex(24) + "\n")
