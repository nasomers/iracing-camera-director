#!/usr/bin/env python3
"""
iRacing Camera Director - Entry Point

A Windows GUI application for automating camera switching during
iRacing spectating/streaming sessions.
"""

import sys


def main():
    """Main entry point"""
    # Check Python version
    if sys.version_info < (3, 10):
        print("Error: Python 3.10 or higher is required.")
        sys.exit(1)

    # Import here to show better error messages if dependencies missing
    try:
        import customtkinter  # noqa: F401
    except ImportError:
        print("Error: customtkinter not installed.")
        print("Run: pip install customtkinter")
        sys.exit(1)

    try:
        import irsdk  # noqa: F401
    except ImportError:
        print("Error: pyirsdk not installed.")
        print("Run: pip install pyirsdk")
        sys.exit(1)

    # Start the application
    from app import CameraDirectorApp

    app = CameraDirectorApp()
    app.mainloop()


if __name__ == "__main__":
    main()
