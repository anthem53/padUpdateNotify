import mail
import crawling_notice
import db_notice
import log
import traceback
import telegram_notify as tn

MONGO_DB_CONNECTION_NAME = 'TASK_NOTIFY'

def notify_job(is_debug = False):
    db_initialized = False
    stage = "수집"
    try:
        log.info("공지 메일 발송 이벤트가 시작 되었습니다.")
        rawDatas = crawling_notice.crawling(is_debug)
        try:
            stage = "DB 연결"
            db_notice.init()
            db_initialized = True
            if is_debug:
                stage = "신규 공지 비교"
                newDatas = db_notice.getNewDatas(rawDatas)
                log.debug(f"공지 비교 결과: 신규 {len(newDatas)}건 (저장 및 발송 생략)")
                return True
            stage = "DB 동기화"
            newDatas = db_notice.refresh(rawDatas)
        finally:
            if db_initialized:
                try:
                    db_notice.close()
                except Exception as error:
                    log.error(f"공지 DB 연결 종료 실패: {error}")
    except Exception as error:
        error_trace = log.redact(traceback.format_exc())
        log.error(f"공지 {stage} 실패: {type(error).__name__}")
        log.write(error_trace)
        if is_debug:
            return False
        mail.try_send(lambda: mail.generate_error_message_with_text(error_trace), "퍼즐앤드래곤 공지 수집 오류")
        tn.try_send(lambda: tn.generate_error_message_with_text(error_trace))
        return False

    if not newDatas:
        log.info("업데이트된 내용이 없어 메일을 발송하지 않았습니다.")
        return tn.try_send(lambda: tn.generate_no_event_message("NOTICE"))

    title = "퍼즐앤드래곤 신규 업데이트"
    mail_sent = mail.try_send(lambda: mail.generate_notice_message(newDatas), title)
    telegram_sent = tn.try_send(lambda: tn.generate_notice_message(newDatas, title))
    return mail_sent and telegram_sent


if __name__ == "__main__":
    tn.start_telegram_loop()
    try:
        notify_job()
    finally:
        tn.stop_telegram_loop()
