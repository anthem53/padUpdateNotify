import LJH_SDK.mongo_db as mongo
from datetime import datetime, timezone
import LJH_SDK.log as log
from pymongo import timeout

CONNECTION_NAME ="CONNECTION_NAME"
DATABASE_NAME = "monitoring"
COLLECTION_NAME = "logs"
APP_NAME = "PAD_NOTIFY"
MONGO_TIMEOUT_SECONDS = 3

target_collection = None

def set_mongo():
    """시작 시 서버 응답을 확인한 경우에만 로그 저장을 활성화한다."""
    global target_collection
    if target_collection is not None:
        return True
    try:
        mongo.init_mongo()
        with timeout(MONGO_TIMEOUT_SECONDS):
            collection = mongo.get_collection_direct(CONNECTION_NAME, DATABASE_NAME, COLLECTION_NAME)
            collection.database.client.admin.command("ping")
    except Exception as error:
        log.error(f"MongoDB 초기 연결 실패로 로그 저장을 생략합니다. ({type(error).__name__})")
        # SDK는 서버 응답 전에 클라이언트를 등록하므로 실패한 경우에도 감시 스레드를 정리한다.
        if CONNECTION_NAME in mongo.connection_map:
            close_mongo()
        return False
    target_collection = collection
    return True


def close_mongo():
    """SDK에 등록된 로그용 클라이언트만 정리한다."""
    global target_collection
    target_collection = None
    client = mongo.connection_map.pop(CONNECTION_NAME, None)
    if client is not None:
        try:
            client.close()
        except Exception as error:
            log.error(f"MongoDB 클라이언트 정리 실패 ({type(error).__name__})")


def create_sample_logs(app_name, message, data = None):
    log = {
        "app_name":app_name,
        "timestamp" : datetime.now(timezone.utc),
        "message"   : message,
        "detail" : data
    }
    return log

def create_log(app_name, message, data = None):
    log = {
        "app_name":app_name,
        "timestamp" : datetime.now(timezone.utc),
        "message"   : message,
        "detail" : data
    }
    return log

def insert_log(message, data= None):
    if target_collection is None:
        return None
    document = create_log(APP_NAME, message, data)
    try:
        with timeout(MONGO_TIMEOUT_SECONDS):
            result_id = mongo.insert_one(target_collection, document)
        return result_id
    except Exception as error:
        log.error(f"MongoDB 로그 저장 실패 ({type(error).__name__})")
        return None
    

if __name__ == '__main__':
    if set_mongo():
        try:
            result_id = insert_log("테스트용")
            if result_id is not None:
                log.info(f"{result_id} : 완료")
        finally:
            close_mongo()

