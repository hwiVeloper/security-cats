"""모든 테스트 공통: 보안냥이 데이터 폴더를 임시 폴더로 바꾼다.

탐정냥 경로(seccats.cats.detective.paths)는 import 할 때 데이터 폴더를 계산해 둔다. 테스트가 실수로 실제
%APPDATA%\security-cats 에 쓰지 않도록, 어떤 seccats 모듈보다 먼저 SECCATS_HOME 을 정한다.
(각 테스트는 필요하면 monkeypatch 로 다시 바꾼다.)
"""
import os
import tempfile

os.environ["SECCATS_HOME"] = tempfile.mkdtemp(prefix="seccats-test-home-")
