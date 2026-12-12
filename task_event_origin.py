import db
import mail
import crawling_event_only
import db_event
import log
from datetime import date, datetime
import traceback
import telegram_notify as tn

from custom_code.event_code import EventResultCode, EventTaskResultCode , EventStatus
from model.event import Event


def notify_event_job(is_debug=False, *, crawler=None, send_notifications=True):
    """수집 방식에 관계없이 동기화와 알림을 처리하고 작업 성공 여부를 반환한다."""
    stage = "수집"
    try:
        log.info("퍼즐앤드래곤 이벤트 크롤링이 시작되었습니다.")
        exception_word_list = load_exception_word_config()
        if crawler is None:
            crawler = crawling_event_only.crawling
        crawled_event_list = crawler(exception_word_list, is_debug)

        stage = "DB 연결"
        db_event.init()
        try:
            with db.transaction(db_event.get_conn_name()):
                stage = "DB 동기화"
                add_set, update_set, delete_set = sync_crawl_event(is_debug, crawled_event_list)
                stage = "상태 판정"
                result = classify_event(add_set, update_set, delete_set, is_debug)
                stage = "DB 커밋"
        finally:
            db_event.close()

        stage = "알림 본문 생성"
        message = None if is_result_empty(result) else generate_event_message(result)
    except Exception as error:
        log.error(f"이벤트 {stage} 실패: {type(error).__name__}")
        error_trace = log.redact(traceback.format_exc())
        log.write(error_trace)
        if send_notifications and not is_debug:
            mail.try_send(lambda: mail.generate_error_message_with_text(error_trace),
                          "퍼즐앤드래곤 이벤트 업데이트 감지 에러 발생")
            tn.try_send(lambda: tn.generate_error_message_with_text(error_trace))
        return False

    if not send_notifications:
        log.debug("이벤트 동기화 완료 (알림 발송 생략)")
        return True

    if message is None:
        log.info("변동된 이벤트가 없습니다.")
        return tn.try_send(lambda: tn.generate_no_event_message("EVENT"))

    mail_sent = True
    if is_debug:
        log.info("디버그 모드로 실행 중이라 메일을 발송하지 않습니다.")
    else:
        mail_sent = mail.try_send(lambda: mail.generate_custom_message(message),
                                  "퍼즐앤드래곤 이벤트 일정 변경 알림")
    telegram_sent = tn.try_send(lambda: message)
    return mail_sent and telegram_sent


def generate_event_message(result):
    msg = "일정이 변경된 이벤트 리스트\n\n\n"
        
    if len(result[EventTaskResultCode.NOT_YET.value]) > 0 :
        msg += "● 시작 예정 이벤트 리스트\n"
        for name, link in result[EventTaskResultCode.NOT_YET.value]:
            msg += "\t - %s : %s\n" % (name,link)
    print()
    
    if (len(result[EventTaskResultCode.START.value]) + len(result[EventTaskResultCode.UPDATE.value]) + len(result[EventTaskResultCode.RUNNING.value])) > 0  :
        msg += "● 진행 중이거나 내용이 변경된 이벤트 리스트\n\n"
        if (len(result[EventTaskResultCode.RUNNING.value]) > 0 ):
            for name,link in result[EventTaskResultCode.RUNNING.value]:
                msg += "\t - %s : %s\n" % (name,link)
        if len(result[EventTaskResultCode.START.value]) > 0 :
            msg += "●● 신규 이벤트 리스트\n"
            for name, link in result[EventTaskResultCode.START.value]:
                msg += "\t - %s : %s\n" % (name,link)
        
        if (len(result[EventTaskResultCode.UPDATE.value]) > 0 ):
            msg += "●● 내용이 업데이트 된 이벤트 리스트\n"
            for name,link, startDate, endDate,updateDate in result[EventTaskResultCode.UPDATE.value]:
                msg += "\t - [%s] 이벤트가 %s 에 업데이트 되었습니다.해당 이벤트 종료일은 %s 입니다. : %s\n" % (name,updateDate,endDate,link)
    print()
    
    if len(result[EventTaskResultCode.CLOSE.value]) > 0 :
        msg += "● 종료된 이벤트리스트\n"
        for name, link in result[EventTaskResultCode.CLOSE.value]:
            msg += "\t - %s : %s\n" % (name,link)
    print()
            
    if len(result[EventTaskResultCode.NEED.value]) > 0 :
        msg += "● 입력 필요한 이벤트리스트\n"
        for name, link in result[EventTaskResultCode.NEED.value]:
            msg += "\t - %s : %s\n" % (name,link)
    
        
    msg += "\n\n\n 퍼즐앤드래곤 공식 홈페이지 이벤트 사이트 : https://pad.neocyon.com/W/event/list.aspx"   
    return msg

def sync_crawl_event(is_debug=False, crawled_event_list=None):
    if crawled_event_list is None:
        crawled_event_list = crawling_event_only.crawling(load_exception_word_config())

    if not crawled_event_list:
        raise ValueError("수집된 이벤트가 없어 동기화를 보류합니다.")

    old_event_name_date_map = db_event.select_event_name_date_map(is_debug)
    crawled_event_name_list = {row[0] for row in crawled_event_list}
    if len(crawled_event_name_list) != len(crawled_event_list):
        raise ValueError("같은 제목의 이벤트가 여러 건 있어 동기화를 보류합니다.")
    if old_event_name_date_map and crawled_event_name_list.isdisjoint(old_event_name_date_map):
        raise ValueError("기존 이벤트가 모두 삭제될 수 있어 동기화를 보류합니다.")

    add_set = set()
    update_set = set()
    event_list = db_event.selectEventList(is_debug)
    event_dict = {row[0]: Event(row) for row in event_list}
    event_name_set = set(event_dict)
    delete_set = {tuple(row) for row in event_list if row[0] not in crawled_event_name_list}

    for crawled_event in crawled_event_list:
        name, link, start_date, end_date, update_date = crawled_event
        if name not in event_name_set:
            add_set.add(tuple(crawled_event))
            continue

        # 기간을 읽지 못한 경우 수동으로 입력한 날짜도 그대로 유지한다.
        old = event_dict[name]
        if start_date is None or end_date is None:
            start_date, end_date = old.startDate, old.endDate
        if (link, start_date, end_date, update_date) != (old.link, old.startDate, old.endDate, old.updateDate):
            update_set.add((name, link, start_date, end_date, update_date))

    for name, *_ in delete_set:
        db_event.deleteEvent(name, is_debug)

    for name, link, start_date, end_date, update_date in add_set:
        event = Event(name, link, EventStatus.NOT_STARTED.value, start_date, end_date, update_date)
        db_event.insertEvent(event, is_debug)

    for name, link, start_date, end_date, update_date in update_set:
        db_event.update_event_v3(name=name, link=link, start_date=start_date, end_date=end_date,
                                 update_date=update_date, is_debug=is_debug)

    return add_set, update_set, delete_set

def classify_event(add_set, update_set, delete_set, is_debug, today=None):
    """내용 변경과 일정 전환을 독립적으로 판정하고 바뀐 상태만 저장한다."""
    today = today or date.today()
    updated_event_name_set = {row[0] for row in update_set}
    deleted_event_name_set = {row[0] for row in delete_set}
    result = [[] for _ in EventTaskResultCode]

    for name, link, status, *_ in delete_set:
        if str(status) != EventStatus.CLOESED.value:
            result[EventTaskResultCode.CLOSE.value].append((name, link))

    event_list = db_event.selectEventList(is_debug)
    for name, link, status, start_date, end_date, update_date in event_list:
        if name in deleted_event_name_set:
            raise RuntimeError(f"삭제한 이벤트가 다시 조회되었습니다. {name}")

        item = (name, link)
        if start_date is None or end_date is None or start_date > end_date:
            result[EventTaskResultCode.NEED.value].append(item)
            continue

        updated = name in updated_event_name_set
        if updated:
            result[EventTaskResultCode.UPDATE.value].append((*item, start_date, end_date, update_date))

        current = EventStatus(str(status))
        if is_instant_event(start_date, end_date, today):
            if current == EventStatus.NOT_STARTED:
                result[EventTaskResultCode.START.value].append(item)
            target = EventStatus.CLOESED
        elif is_open_date(start_date, end_date, today):
            target = EventStatus.OPENED
            if current != target:
                result[EventTaskResultCode.START.value].append(item)
            elif not updated:
                result[EventTaskResultCode.RUNNING.value].append(item)
        elif today < start_date:
            target = EventStatus.NOT_STARTED
            if not updated:
                result[EventTaskResultCode.NOT_YET.value].append(item)
        else:
            target = EventStatus.CLOESED

        if target != current:
            if target == EventStatus.CLOESED:
                result[EventTaskResultCode.CLOSE.value].append(item)
            db_event.update_event_v3(name=name, status=target.value, is_debug=is_debug)
    return result


def find_event_result_code(crawled_event,event_name_date_map):
    name = crawled_event[0]
    publised_date = crawled_event[4]
    if name in event_name_date_map:
        if publised_date == event_name_date_map[name]:
            return EventResultCode.EXIST
        else : 
            return EventResultCode.UPDATE
    else :
        return EventResultCode.NEW

def is_result_empty(result):
    for subList in result:
        if len(subList) > 0:
            return False
    return True    

def load_exception_word_config(isDebug = False):
    try :
        wordList = []
        f = open("exceptionWord.config","r", encoding='UTF8')
        while True:
            line = f.readline()
            for rawWord in line.split(",") :
                if rawWord.strip() != "":
                    wordList.append(rawWord.strip())
            if not line :
                break
        return wordList       
    except Exception as e:
        if isDebug == True:
            log.write(traceback.format_exc())
        else: pass
        return []
    

# start_date 포함 이후 시간이자 end_date 시간은 아닌 경우 까지만 판단
# end_date 포함 할 경우 끝나고 다음 날 알림이 오는데 좀 늦어서 end_date 날은 포함하지 않도록 설정.
def is_open_date(start_date, end_date, today=None):
    if start_date == None or end_date == None:
        return False
    curDate = today or date.today()
    return start_date <= curDate and curDate < end_date

def is_close_date(end_date):
    if end_date == None:
        return False
    if (type(end_date) is str):
        end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
    curDate= date.today()
    return curDate >= end_date


def is_instant_event(start_date, end_date, today=None):
    cur_date = today or date.today()
    return start_date == end_date and start_date == cur_date
    

if __name__ == '__main__':
    tn.start_telegram_loop()
    try:
        notify_event_job(is_debug=True)
    finally:
        tn.stop_telegram_loop()
