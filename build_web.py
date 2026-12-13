"""Build a clean static web bundle in build/web/ and build/web.zip for Netlify / itch.io."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
GAME_FILES = ("main.py", "game_logic.py", "sounds.py")
OUTPUT_BUILD_DIR = PROJECT_DIR / "build"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="car_game_web_") as tmp:
        stage = Path(tmp) / "app"
        stage.mkdir(parents=True, exist_ok=True)
        for name in GAME_FILES:
            shutil.copy2(PROJECT_DIR / name, stage / name)

        cmd = [
            sys.executable,
            "-m",
            "pygbag",
            "--build",
            "--ume_block",
            "0",
            "--title",
            "3-Lane Highway Car Game",
            "--app_name",
            "three_lane_car_game",
            "--width",
            "800",
            "--height",
            "700",
            str(stage),
        ]
        subprocess.run(cmd, check=True, cwd=str(stage))

        stage_build = stage / "build"
        if OUTPUT_BUILD_DIR.exists():
            shutil.rmtree(OUTPUT_BUILD_DIR)
        shutil.copytree(stage_build, OUTPUT_BUILD_DIR)

    # Create web.zip containing ALL files in build/web/ (including app.tar.gz for Netlify)
    web_dir = OUTPUT_BUILD_DIR / "web"
    zip_path = OUTPUT_BUILD_DIR / "web.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(web_dir.rglob("*")):
            if file_path.is_file():
                zf.write(file_path, arcname=file_path.relative_to(web_dir).as_posix())

    print(f"Web build ready at: {web_dir}")
    print(f"Zip archive ready at: {zip_path}")


if __name__ == "__main__":
    main()
