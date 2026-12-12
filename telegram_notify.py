import telegram
from telegram.request import HTTPXRequest
from concurrent.futures import Future, TimeoutError as FutureTimeoutError
from telegram.error import TimedOut, NetworkError
import configparser
import asyncio
import threading
import log
from custom_code.event_code import EventTaskResultCode

TIMEOUT_SECONDS = 25
_lock = threading.Lock()
bot = None
loop = None
loop_thread = None
_stop = None
config_chat_id = None


async def _run_bot(ready):
    """봇 인증이 완료된 뒤에만 전송을 허용한다."""
    global bot, loop, _stop, config_chat_id
    config = configparser.ConfigParser(interpolation=None)
    config.read("telegram.config", encoding="utf-8-sig")
    token = config["information"]["token"]
    config_chat_id = config["information"]["chat_id"]
    request = HTTPXRequest(
        connection_pool_size=5,
        connect_timeout=TIMEOUT_SECONDS,
        read_timeout=TIMEOUT_SECONDS,
        write_timeout=TIMEOUT_SECONDS,
        pool_timeout=TIMEOUT_SECONDS,
    )
    try:
        bot = telegram.Bot(token, request=request)
        await asyncio.wait_for(bot.initialize(), TIMEOUT_SECONDS)
        loop = asyncio.get_running_loop()
        _stop = asyncio.Event()
        ready.set_result(True)
        await _stop.wait()
    finally:
        if bot is not None:
            await bot.shutdown()
        else:
            await request.shutdown()


def _loop_thread_target(ready):
    try:
        asyncio.run(_run_bot(ready))
    except Exception as error:
        if not ready.done():
            ready.set_exception(error)
        else:
            log.error(f"텔레그램 루프 오류: {type(error).__name__}")


def _reset_loop():
    global loop, loop_thread, bot, _stop, config_chat_id
    loop = loop_thread = bot = _stop = config_chat_id = None


def start_telegram_loop():
    """초기화 성공 여부를 호출자에게 알리고 중복 시작을 방지한다."""
    global loop_thread
    with _lock:
        if loop_thread is not None and loop_thread.is_alive():
            return loop is not None and loop.is_running()
        _reset_loop()
        ready = Future()
        loop_thread = threading.Thread(target=_loop_thread_target, args=(ready,), daemon=True)
        try:
            loop_thread.start()
            return ready.result()
        except Exception as error:
            log.error(f"텔레그램 초기화 실패: {type(error).__name__}")
            if loop_thread.is_alive():
                loop_thread.join()
            _reset_loop()
            return False


def stop_telegram_loop():
    """전송이 끝난 뒤 봇과 이벤트 루프를 정리한다."""
    with _lock:
        if loop is not None and loop.is_running():
            loop.call_soon_threadsafe(_stop.set)
        if loop_thread is not None:
            loop_thread.join()
        _reset_loop()


async def test():
    global bot
    await bot.send_message(chat_id=config_chat_id,text="Hello, Telegram!2")

async def send_async(message):
    global bot
    await bot.send_message(chat_id=config_chat_id,text=message)
    log.info("텔레그램 봇 채팅이 발송 되었습니다.")
    
def send(message):
    """전송 결과를 반환하고 대기 시간이 지나면 예약한 전송을 취소한다."""
    with _lock:
        if loop is None or not loop.is_running():
            log.error("텔레그램 봇이 준비되지 않아 전송하지 못했습니다.")
            return False
        try:
            future = asyncio.run_coroutine_threadsafe(send_async(message), loop)
            future.result(timeout=TIMEOUT_SECONDS)
            return True
        except FutureTimeoutError:
            future.cancel()
            log.error("텔레그램 전송 대기 시간 초과")
        except (TimedOut, NetworkError) as error:
            log.error(f"텔레그램 네트워크 오류: {type(error).__name__}")
        except Exception as error:
            log.error(f"텔레그램 전송 실패: {type(error).__name__}")
        return False


def try_send(make_message):
    """본문을 생성하지 못하더라도 기존 작업 오류를 보존한다."""
    try:
        return send(make_message())
    except Exception as error:
        log.error(f"텔레그램 알림 처리 실패: {type(error).__name__}")
        return False


def generate_notice_message(newDatas,title):
    
    result = "신규 업데이트 내용\n\n"
    
    # 신규 내용이 있는 경우 
    if len(newDatas) > 0 :
        # 해당 내용을 메일 내용에 추가
        for id, title , date, ori in newDatas:
            result = result + "%s %s %s\n" %(id, title, date)
    else : 
        result += "새로운 업데이트 내용이 없습니다."
    
    result += "\n\n\n 퍼즐앤드래곤 공식 홈페이지 사이트 : https://pad.neocyon.com/W/notice/list.aspx"
    
    return result

def generate_event_message(result):
    msg = "일정이 변경된 이벤트 리스트\n\n\n"
        
    if len(result[EventTaskResultCode.NOT_YET.value]) > 0 :
        msg += "● 등록 되었으니 사작 되지 않은 이벤트 리스트\n"
        for name, link in result[EventTaskResultCode.NOT_YET.value]:
            msg += "\t - %s : %s\n" % (name,link)
    print()
    
    if (len(result[EventTaskResultCode.START.value]) + len(result[EventTaskResultCode.UPDATE.value])) > 0 :
        msg += "● 현재 진행중인 이벤트 리스트\n\n"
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

def generate_no_event_message(event:str) ->str:
    content = (
        f"별도 이벤트가 감지 되지 않아 메일은 발송하지 않았습니다."
        f""
        f"대상 이벤트 :  {event}\n\n"
    )    
    return content

def generate_error_message_with_text(errorText:str):
    content = "에러로 인해 업데이트 체크 시스템이 종료되었습니다. 확인 해주십시오.\n\n- 에러 내용\n\n"
    
    content += str(errorText)
    
    return content

if __name__ == '__main__':
    start_telegram_loop()  # init_bot과 같은 의미라면 이걸 호출
    newDatas = []
    msg = generate_notice_message(newDatas, '퍼즐앤드래곤 신규 업데이트')
    try:
        send(msg)
    finally:
        stop_telegram_loop()
