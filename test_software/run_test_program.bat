@echo off
REM run_test_program.bat - Test Software on a Windows laptop (images from files).
REM Needs: pip install -r requirements_pc.txt  (see docs/installation_guide.md)
python "%~dp0test_program.py" --windowed %*
