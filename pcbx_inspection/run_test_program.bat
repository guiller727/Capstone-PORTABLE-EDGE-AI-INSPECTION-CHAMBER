@echo off
REM run_test_program.bat - Test Program on a Windows laptop (images from files).
REM Needs: pip install -r requirements_pc.txt  (see docs/V3_DATASETS_MODEL_AND_TEST_PROGRAM.md)
cd /d "%~dp0"
python test_program.py --windowed %*
