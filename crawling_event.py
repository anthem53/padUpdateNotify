import crawling as cr
import log
from bs4 import BeautifulSoup
from selenium.webdriver.common.by import By
import re
import datetime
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
    """이벤트 페이지의 본문이 준비되면 body 요소의 HTML을 반환한다."""
    def read_body(session):
        if session.execute_script("return document.readyState") != "complete":
            return False
        body = session.find_element(By.TAG_NAME, "body")
        title = session.title.casefold()
        if any(marker in title for marker in ("just a moment", "access denied", "attention required")):
            return False
        content = body.find_elements(By.CSS_SELECTOR, "main, article, #content, #contents, h1, h2")
        if any(element.text.strip() or element.find_elements(By.CSS_SELECTOR, "img[alt]")
               for element in content):
            return body.get_attribute("outerHTML")
        return False

    cr.move(driver, url)
    return cr.wait_for_content(driver, read_body, stage="이벤트 상세 본문", url=url)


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

#실제 crawl 하는 부분. 
def execute_crawl(driver_instance,title,update_date,targetUrl,resultCode):
    soup = BeautifulSoup(load_event_body_html(driver_instance, targetUrl), 'html.parser')
    soupStringList = soup.text.split('\n')
    p = re.compile('[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]')
    datetimeList = []
    for sentence in soupStringList :
        if sentence == '':
            continue
        dateInfo = p.findall(sentence)
        if len(dateInfo) >= 2 :
            datetimeList.extend(dateInfo)
    print(title)
    return [title] + [targetUrl] + find_event_period(datetimeList) + [update_date] + [resultCode]
          
def find_event_period(periodInfo):
    if (len(periodInfo) == 0):
        return [None,None]
    
    DATE_FORMAT = "%Y/%m/%d"    
    startDate = datetime.date(3000,1,1)
    endDate = datetime.date(1970,1,1)
    
    # 시작날 확인
    for datetimeStr in periodInfo:
        try:
            curDate = datetime.datetime.strptime(datetimeStr,DATE_FORMAT).date()
            if curDate < startDate :
                startDate = curDate
            if endDate < curDate :
                endDate = curDate
        except Exception:
            log.error("[crawling_event#find_event_period] 오류 Error 원인 : {0}".format(datetimeStr))
        
        
    return [startDate,endDate]

def __crawlingEventTest__():
    with cr.driver_session() as driver_instance:
        print(load_event_items(driver_instance, EVENT_URL))

if __name__ == "__main__":
    testdict = dict()
    #testdict["퍼즐앤드래곤 대감사제"] = "2024-12-24"
    result = crawling(testdict,[],True)
    #__crawlingEventTest__()
    
