"""보안냥이 명령줄 도구 (security-cats-cli). 명령과 종료 코드는 예전 iptrace CLI 와 같다.

    python -m seccats.cli check --ip 203.0.113.45
    python -m seccats.cli doctor

종료 코드: 0 접속 IP 없음 / 1 접속 IP 있음 / 2 실행 오류 / 3 일부 서버 수집 실패
"""
import sys

from seccats.cats.detective.cli import main

__all__ = ["main"]

if __name__ == "__main__":
    sys.exit(main())
