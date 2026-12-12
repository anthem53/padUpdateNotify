import crawling as cr
from crawling_event import load_event_body_html, load_event_items, extract_event_period
from crawling_event import find_event_period as parse_event_period
import log
from bs4 import BeautifulSoup
import re
import datetime
from custom_code.event_code import EventResultCode


EVENT_URL  = "https://pad.neocyon.com/W/event/list.aspx"

# returnValue = [title] + [targetUrl] + [startDATE] [endDate] +[updateDate] + [resultCode]
def crawling(exceptionWordList:list = [] ,isDebug = False):
    with cr.driver_session() as driver_instance:
        log.info("Event Crawling Start")
        target_urls = load_event_items(driver_instance, EVENT_URL, isDebug)
        target_urls = [(title, datetime.datetime.strptime(date, "%Y-%m-%d").date(), url) for title, date, url in target_urls]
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

            result.append(execute_crawl(driver_instance,title,update_date,targetUrl))

            if isDebug == True:
                log.info("Page '%s' Done" % (title))


        if isDebug == True:
            for elem in result:
                print(elem)

    if target_urls and not result:
        raise ValueError("모든 이벤트가 제외어에 해당하여 동기화를 보류합니다.")
    log.info("Event Crawling End")
    return result

def execute_crawl(driver_instance, title, update_date, targetUrl):
    soup = BeautifulSoup(load_event_body_html(driver_instance, targetUrl), "html.parser")
    period = extract_event_period(soup.get_text(), update_date)
    return [title, targetUrl, *period, update_date]


def find_event_period(periodInfo, update_date=None):
    return parse_event_period(periodInfo, update_date)


def __crawlingEventTest__():
    with cr.driver_session() as driver_instance:
        print(load_event_items(driver_instance, EVENT_URL))

if __name__ == "__main__":
    testdict = dict()
    #testdict["퍼즐앤드래곤 대감사제"] = "2024-12-24"
    result = crawling([],True)
    #__crawlingEventTest__()
    
