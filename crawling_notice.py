import json
from urllib.parse import urlsplit

import crawling as cr
import log
from selenium.common.exceptions import UnexpectedAlertPresentException, WebDriverException
from selenium.webdriver.common.by import By

NOTICE_URL = "https://pad.neocyon.com/W/notice/list.aspx"


def crawling (isDebug = False):
    log.info("Notify Crawling START")
    with cr.driver_session(network_logging=True) as driver_instance:
        result = load_notice_rows(driver_instance)
        if isDebug:
            for row in result:
                log.info(row[3])
    log.info("Notify Crawling END")
    return result


def _read_notice_rows(driver):
    rows = []
    empty = False
    for row in driver.find_elements(By.CSS_SELECTOR, "#list tbody tr"):
        cells = row.find_elements(By.TAG_NAME, "td")
        if not cells and row.find_elements(By.TAG_NAME, "th"):
            continue
        if len(cells) == 1 and cells[0].get_attribute("colspan") not in (None, "1"):
            if cells[0].text.strip().rstrip(".") in {"등록된 게시물이 없습니다", "게시물이 없습니다"}:
                empty = True
                continue
        if len(cells) < 3:
            return False
        number, title, date = (cell.text.strip() for cell in cells[:3])
        if number.upper().rstrip(".") == "NO":
            continue
        if not (number and title and date):
            return False
        rows.append([number, " ".join(title.split()), date, row.text])

    # 비어 있다는 안내와 게시물이 동시에 보이면 화면 전환 중이다.
    if empty:
        return False if rows else ([],)
    return (rows,) if rows else False


def load_notice_rows(driver):
    """공지 페이지에서 파싱 가능한 게시물 또는 빈 목록 표시를 기다린다."""
    try:
        cr.move(driver, NOTICE_URL)
        rows, = cr.wait_for_content(driver, _read_notice_rows, stage="공지 목록", url=NOTICE_URL)
    except UnexpectedAlertPresentException as error:
        log.error(f"공지 페이지 경고창 ({NOTICE_URL}): {error.alert_text or error.msg}")
        _log_rejected_requests(driver)
        raise
    return rows


def _log_rejected_requests(driver):
    """공지 페이지에서 403을 반환한 비동기 요청의 경로를 기록한다."""
    try:
        entries = driver.get_log("performance")
    except WebDriverException as error:
        log.debug(f"공지 네트워크 진단 조회 실패: {type(error).__name__}")
        return

    for entry in entries:
        try:
            message = json.loads(entry["message"])["message"]
            if message.get("method") != "Network.responseReceived":
                continue
            params = message["params"]
            response = params["response"]
            if params.get("type") not in {"XHR", "Fetch"} or response.get("status") != 403:
                continue
            url = urlsplit(response["url"])
            log.error(f"공지 비동기 요청 HTTP 403: {url.hostname}{url.path}")
        except (KeyError, TypeError, ValueError):
            continue


if __name__ == "__main__":
    crawling(True)
    
