import db
import crawling
import log
import socket
import mail

def execute(*, check_notice=True, is_debug=False):
    """공통 필수 점검과 채널별 선택 점검을 분리한다."""
    log.info("서비스 시작 전 점검을 시작합니다.")
    for stage, check in (("사이트 DNS", internetTest), ("DB 연결", db.dbTest)):
        try:
            check()
        except Exception as error:
            log.error(f"{stage} 점검 실패: {type(error).__name__}")
            raise

    crawling.crawlTest(check_notice=check_notice)
    if not is_debug:
        try:
            mail.sendTest()
        except Exception as error:
            log.error(f"메일 점검 실패, 다른 작업은 계속합니다. ({type(error).__name__})")
    log.info("서비스 시작 전 점검 완료")


def internetTest():
    """실제 수집 대상 호스트의 이름 해석 여부를 확인한다."""
    socket.getaddrinfo("pad.neocyon.com", 443, type=socket.SOCK_STREAM)


if __name__ == "__main__":
    execute()

