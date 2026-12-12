import crawling as cr
import log
from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
import re
import datetime
from urllib.parse import urlsplit
from custom_code.event_code import EventResultCode


EVENT_URL  = "https://pad.neocyon.com/W/event/list.aspx"

def load_event_items(driver, url, debug=False):
    """제목과 등록일, 링크가 준비된 이벤트 목록을 가져온다."""
    def read_items(session):
        result = []
        for item in session.find_elements(By.TAG_NAME, "li"):
            lines = [line.strip() for line in item.text.splitlines() if line.strip()]
            if not lines or "[이벤트]" not in lines[0]:
                continue
            title = lines[0].replace("[이벤트]", "").strip()
            date = next((line.replace("등록일", "", 1).strip()
                         for line in lines[1:] if line.startswith("등록일")), "")
            links = item.find_elements(By.CSS_SELECTOR, "a[href]")
            if not (title and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) and links):
                return False
            link = links[0].get_attribute("href")
            if not link:
                return False
            result.append((title, date, link))
        return result

    cr.move(driver, url)
    items = cr.wait_for_content(driver, read_items, stage="이벤트 목록", url=url)
    if debug:
        for title, date, _ in items:
            log.debug(f"{title} ({date})")
    return items


def load_event_body_html(driver, url):
    """일반 이벤트는 본문 원문을, 별도 프로모션은 페이지 본문을 기다린다."""
    is_event_view = urlsplit(url).path.casefold() == "/w/event/view.aspx"

    def read_body(session):
        if is_event_view:
            # 보안 확인 화면에도 제목이 있으므로 iframe에 표시할 원문을 직접 확인한다.
            source = session.execute_script("return document.querySelector('textarea#contentSource')?.value")
            return source if source and source.strip() else False

        if session.execute_script("return document.readyState") != "complete":
            return False
        body = session.find_element(By.TAG_NAME, "body")
        title = session.title.casefold()
        if any(marker in title for marker in ("잠시만 기다리십시오", "just a moment", "access denied", "attention required")):
            return False
        content = body.find_elements(By.CSS_SELECTOR, "main, article, #content, #contents, h1, h2")
        if any(element.text.strip() or element.find_elements(By.CSS_SELECTOR, "img[alt]")
               for element in content):
            return body.get_attribute("outerHTML")
        return False

    cr.move(driver, url)
    return cr.wait_for_content(driver, read_body, stage="이벤트 상세 본문", url=url,
                               timeout=cr.PAGE_LOAD_TIMEOUT_SECONDS)


# returnValue = [title] + [targetUrl] + [startDATE] [endDate] +[updateDate] + [resultCode]
def crawling(oldEventNameDateMap:dict, exceptionWordList:list = [] ,isDebug = False):
    with cr.driver_session() as driver_instance:
        log.info("Event Crawling Start")
        target_urls = load_event_items(driver_instance, EVENT_URL, isDebug)
        result = []
        for title,update_date ,targetUrl in target_urls:
            if isDebug == True:
                print(title)
                log.info("%s page info" % (targetUrl))
            if (targetUrl == 'https://pad.neocyon.com/W/event/view.aspx?id=2300') :
                print("TARGET")

            isExcept = False
            for exceptionWord in exceptionWordList:
                if exceptionWord in title:
                    isExcept = True
                    break
                else:pass

            if isExcept == True:
                continue

            if title not in oldEventNameDateMap:
                result.append(execute_crawl(driver_instance,title,update_date,targetUrl,EventResultCode.NEW))
            elif title in oldEventNameDateMap and update_date != oldEventNameDateMap[title]:
                # start
                result.append(execute_crawl(driver_instance,title,update_date,targetUrl,EventResultCode.UPDATE))
            else :
                result.append([title] + [None,None,None,None,EventResultCode.EXIST])

            if isDebug == True:
                log.info("Page '%s' Done" % (title))


        if isDebug == True:
            for elem in result:
                print(elem)

    log.info("Event Crawling End")
    return result

# 연도가 있는 날짜 안에서 월/일만 다시 추출하지 않는다.
date_format_list = [r"\d{4}/\d{2}/\d{2}", r"\d{2}/\d{2}"]
_DATE_TOKEN = re.compile(r"(?<![\d/])(?:" + "|".join(date_format_list) + r")(?![\d/])")


def execute_crawl(driver_instance, title, update_date, targetUrl, resultCode):
    soup = BeautifulSoup(load_event_body_html(driver_instance, targetUrl), "html.parser")
    period = extract_event_period(soup.get_text(), update_date)
    return [title, targetUrl, *period, update_date, resultCode]


def extract_event_period(text, update_date):
    """같은 줄에 표시된 기간들을 각각 해석한 뒤 전체 범위를 반환한다."""
    dates = []
    for line in text.splitlines():
        tokens = _DATE_TOKEN.findall(line)
        if len(tokens) < 2:
            continue
        start, end = find_event_period(tokens, update_date)
        if start is None:
            return [None, None]
        dates.extend((start, end))
    return [min(dates), max(dates)] if dates else [None, None]


def find_event_period(periodInfo, update_date=None):
    """등록일 또는 명시된 연도를 기준으로 연말을 넘는 기간을 해석한다."""
    if len(periodInfo) < 2 or len(periodInfo) % 2:
        return [None, None]
    if isinstance(update_date, str):
        update_date = datetime.date.fromisoformat(update_date)
    reference = update_date or datetime.date.today()
    dates = []
    for first, last in zip(periodInfo[::2], periodInfo[1::2]):
        if not (_DATE_TOKEN.fullmatch(first) and _DATE_TOKEN.fullmatch(last)):
            return [None, None]
        try:
            start, end = _resolve_period(first, last, reference)
        except ValueError:
            return [None, None]
        if end < start:
            return [None, None]
        dates.extend((start, end))
    return [min(dates), max(dates)]


def _resolve_period(first, last, reference):
    """연도가 생략된 역순 날짜는 12월에서 1월로 넘어갈 때만 보정한다."""
    *start_year, sm, sd = map(int, first.split("/"))
    *end_year, em, ed = map(int, last.split("/"))
    rollover = sm == 12 and em == 1
    if start_year:
        year = start_year[0]
    elif end_year:
        year = end_year[0] - int(rollover)
    elif reference.month == 12 and sm == 1:
        year = reference.year + 1
    elif reference.month == 1 and sm == 12:
        year = reference.year - 1
    else:
        year = reference.year

    last_year = end_year[0] if end_year else year + int(rollover)
    return datetime.date(year, sm, sd), datetime.date(last_year, em, ed)


def __crawlingEventTest__():
    with cr.driver_session() as driver_instance:
        print(load_event_items(driver_instance, EVENT_URL))

if __name__ == "__main__":
    testdict = dict()
    #testdict["퍼즐앤드래곤 대감사제"] = "2024-12-24"
    result = crawling(testdict,[],True)
    #__crawlingEventTest__()
    
