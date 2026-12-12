import db
import crawling
import log
import socket
import mail

def execute():
    try :
        log.info("서비스 시작 전 설정 테스트 시작합니다.")
        internetTest()
        db.dbTest()
        crawling.crawlTest()
        try:
            mail.sendTest()
        except Exception as error:
            log.error(f"메일 점검 실패, 다른 작업은 계속합니다. ({type(error).__name__})")
        log.info("서비스 시작 전 설정 테스트 완료")
    except Exception:
        log.error("서비스 설정에 에러가 발생하였습니다.")
        raise
    
def internetTest():
    ipaddress = socket.gethostbyname(socket.gethostname())
    try : 
        if ipaddress == '127.0.0.1':
            raise Exception("Disconnect Internet")
        else:
            log.info("인터넷이 정상적으로 연결 되었습니다.")
    except Exception :
        raise Exception


if __name__ == "__main__":
    execute()

