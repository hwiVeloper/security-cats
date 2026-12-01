"""PyInstaller 진입 스크립트. 패키지 import 경로를 그대로 유지하기 위해 seccats.__main__.main 만 호출한다."""
from seccats.__main__ import main

if __name__ == "__main__":
    main()
