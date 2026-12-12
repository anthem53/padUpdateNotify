import sys
import task_notice
import task_event_v2
from contextlib import ExitStack
from functools import partial
import log
import mail
import status_test
from scheduler import Scheduler
from telegram_notify import start_telegram_loop, stop_telegram_loop
import mongo_impl

def endFunction(isDebug=False):
    if not isDebug:
        mail.try_send(lambda: mail.generate_custom_message("퍼즐앤드래곤 크롤링 서버가 종료되었습니다."),
                      "퍼즐앤드래곤 크롤링 종료")
    log.info("퍼즐앤드래곤 공지 게시판 알림 프로그램이 종료되었습니다.")


def _run_schedule(is_debug):
    """실행 중인 작업이 자원을 반납할 때까지 알림 채널을 유지한다."""
    worker = Scheduler(is_debug)
    worker.setScheduleTask("공지 크롤링", partial(task_notice.notify_job, is_debug=is_debug), "18:00")
    event_job = partial(task_event_v2.notify_event_job, is_debug=is_debug, send_notifications=not is_debug)
    worker.setScheduleTask("이벤트 크롤링", event_job, "18:00")
    worker.start()
    try:
        while not worker.finished.wait(1):
            pass
    except KeyboardInterrupt:
        log.info("새 예약 실행을 중지하고 진행 중인 작업을 기다립니다.")
    finally:
        worker.setStatus(False)
        worker.join()
        endFunction(is_debug)
    return not worker.failed


def main(args):
    """기존 인자 개수에 따라 단발, 운영 예약, 디버그 예약을 구분한다."""
    scheduled = bool(args)
    is_debug = len(args) == 2
    try:
        status_test.execute(check_notice=scheduled, is_debug=is_debug)
        with ExitStack() as resources:
            if is_debug:
                log.debug("디버그 예약 실행: 공지 읽기 전용, 이벤트 개발 DB, 외부 발송 없음")
            else:
                if start_telegram_loop():
                    resources.callback(stop_telegram_loop)
                if not scheduled and mongo_impl.set_mongo():
                    resources.callback(mongo_impl.close_mongo)

            if scheduled:
                return 0 if _run_schedule(is_debug) else 1

            # 단발 실행은 기존처럼 이벤트만 수집한다.
            if not task_event_v2.notify_event_job():
                log.error("이벤트 크롤링 또는 알림 처리 실패")
                return 1
            log.info("이벤트 크롤링 및 알림 처리 완료")
            mongo_impl.insert_log("퍼즐앤드래곤 크롤링이 완료 되었습니다.")
            return 0
    except KeyboardInterrupt:
        log.info("사용자 요청으로 실행을 중단했습니다.")
        return 130
    except Exception as error:
        log.error(f"프로그램 실행 실패: {type(error).__name__}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
