import mail
import crawling_notice
import db_notice
import log
import traceback
import telegram_notify as tn

MONGO_DB_CONNECTION_NAME = 'TASK_NOTIFY'

def notify_job(is_debug = False):
    db_initialized = False
    try:
        log.info("공지 메일 발송 이벤트가 시작 되었습니다.")
        db_notice.init()
        db_initialized = True
        rawDatas = crawling_notice.crawling(is_debug);
        newDatas = db_notice.getNewDatas(rawDatas)
        if (len(newDatas) > 0 ):
            db_notice.clearData()
            db_notice.insertRawDatas(rawDatas)
            log.info("DB 삽입 완료, 메일 전송 전 ")
            mail.sendEmail(mail.generate_notice_message(newDatas),'퍼즐앤드래곤 신규 업데이트')
            tn.send(tn.generate_notice_message(newDatas,'퍼즐앤드래곤 신규 업데이트'))
            log.info("메일 발송 이벤트가 완료 되었습니다.")
        else:
            tn.send(tn.generate_no_event_message("NOTICE")) 
            log.info("업데이트된 내용이 없어 메일발송하지 않았습니다.")
    except Exception:
        error_trace = traceback.format_exc()
        log.error("공지 알림 작업 중 오류가 발생했습니다.")
        log.write(error_trace)
        try:
            mail.sendEmail(mail.generate_error_message_with_text(error_trace), "퍼즐앤드래곤 공지 수집 오류")
        except Exception as error:
            log.error(f"공지 오류 메일 발송 실패: {error}")
        try:
            tn.send(tn.generate_error_message_with_text(error_trace))
        except Exception as error:
            log.error(f"공지 오류 텔레그램 전송 실패: {error}")
    finally:
        if db_initialized:
            try:
                db_notice.close()
            except Exception as error:
                log.error(f"공지 DB 연결 종료 실패: {error}")


if __name__ == '__main__':
    tn.start_telegram_loop()
    notify_job();
