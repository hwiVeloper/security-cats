"""메모리에만 두는 비밀 (iptrace main_window 의 passwords·failed_pw·ai_key·mail_token 규칙).

- 비밀번호는 '계정@주소:포트'(config.password_key) 마다 기억하고, 프로그램을 끄면 사라진다.
- 인증에 실패한 비밀번호는 다시 보내지 않는다 (여러 번 틀리면 계정이 잠김).
- 한글 등 ASCII 가 아닌 글자는 받지 않는다 (한/영 키 실수).
"""
from __future__ import annotations

import hashlib

ASCII_ONLY = "영문·숫자·기호만 입력할 수 있습니다. 한/영 키를 확인하세요."
EMPTY = "비밀번호를 입력하세요."
SAME_AS_FAILED = ("방금 인증에 실패한 비밀번호와 같습니다.\n여러 번 틀리면 계정이 잠기므로 같은 비밀번호로는 "
                  "다시 접속하지 않습니다.\n\n{keys}")


def _h(key: str, pw: str) -> str:
    return hashlib.sha256(f"{key}\0{pw}".encode("utf-8")).hexdigest()


class Session:
    def __init__(self) -> None:
        self.passwords: dict[str, str] = {}
        self.failed: set[str] = set()
        self.ai_key = ""
        self.mail_token = ""
        self.ai_hosts: set[str] = set()   # 이번 실행에서 AI 로 보내도 된다고 확인한 주소

    @staticmethod
    def check_ascii(value: str) -> None:
        if any(ord(c) > 127 for c in value or ""):
            raise ValueError(ASCII_ONLY)

    def password_for(self, key: str) -> str:
        pw = self.passwords.get(key, "")
        return "" if pw and _h(key, pw) in self.failed else pw

    def mark_failed(self, key: str, pw: str) -> None:
        if pw:
            self.failed.add(_h(key, pw))
        self.passwords.pop(key, None)

    def set_passwords(self, values: dict[str, str]) -> None:
        """대화상자에서 받은 비밀번호들. 하나라도 틀리면 아무것도 기억하지 않고 ValueError."""
        for pw in values.values():
            if not pw:
                raise ValueError(EMPTY)
            self.check_ascii(pw)
        same = [k for k, pw in values.items() if _h(k, pw) in self.failed]
        if same:
            raise ValueError(SAME_AS_FAILED.format(keys="\n".join(same)))
        self.passwords.update(values)
