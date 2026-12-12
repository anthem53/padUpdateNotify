from contextlib import contextmanager

import pymysql
import log


# Global DB variable
conn = None
cur = None
connMap = dict()
_transactions = set()

# Init db variable, conn and cur
def init_db(connName):
    global connMap
    
    if (connName in connMap):
        raise Exception("중복된 커넥션 이름이 존재합니다. Task의 connection 이름을 점검해주십시오.  " + connName)
    
    configInfo = {}
    with open("db.config") as f:
        for line in f:
            if not line.strip():
                continue
            key, value = line.strip().split("=", 1)
            configInfo[key.strip()] = value

    conn = pymysql.connect(host=configInfo["host"], user=configInfo["id"],
                           password=configInfo["password"], db="padNotify",
                           charset="utf8", autocommit=False)
    try:
        cur = conn.cursor()
    except BaseException:
        conn.close()
        raise
    connMap[connName] = (conn, cur)


@contextmanager
def transaction(connName):
    """같은 작업의 모든 SQL이 성공해야 변경을 확정한다."""
    conn, cur = getConnInfo(connName)
    if connName in _transactions:
        raise RuntimeError(f"중첩 트랜잭션은 지원하지 않습니다. {connName}")

    _transactions.add(connName)
    try:
        yield cur
        conn.commit()
    except BaseException:
        try:
            conn.rollback()
        except Exception as error:
            log.error(f"{connName} 롤백 실패: {error}")
        raise
    finally:
        _transactions.remove(connName)


def execute(connName, sql, values=None):
    if connName in _transactions:
        cur = getConnInfo(connName)[1]
        cur.execute(sql, values)
    else:
        with transaction(connName) as cur:
            cur.execute(sql, values)


def fetchall(connName):
    conn,cur = getConnInfo(connName)
    return cur.fetchall()


# close connection.
def close(connName):
    log.info("DB connection이 종료됩니다. [DB Connection 이름 : " + connName+"]")
    info = connMap.pop(connName, None)
    if info is None:
        return
    conn, cur = info
    for resource in (cur, conn):
        try:
            resource.close()
        except Exception as error:
            log.error(f"{connName} DB 자원 종료 실패: {error}")


def getConnInfo(connName):
    global connMap
    if connName in connMap :
        return connMap[connName]
    else :
        raise Exception("해당 커넥션은 초기화되지 않았습니다. "+ connName)
    
"""
프로그램 시작시 DB 연결 확인 테스트 로직
"""
def dbTest():
    log.info("DB 연결 테스트 시작 합니다.")
    try :
        TEST_CONNECTION_NAME = "test"
        init_db(TEST_CONNECTION_NAME)
        close(TEST_CONNECTION_NAME)
        log.info("DB 연결이 정상적입니다.")
    except Exception as e :
        log.error("DB가 연결 실패 하였습니다.")
        raise e

if __name__ == "__main__":
    init_db("test")
    #insertData(2,"3","2000-1-1","-")
    close("test")
