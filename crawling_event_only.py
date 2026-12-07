import crawling as cr
from crawling_event import load_event_body_html, load_event_items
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

    log.info("Event Crawling End")
    return result

#실제 crawl 하는 부분. 
def execute_crawl(driver_instance,title,update_date,targetUrl):
    soup = BeautifulSoup(load_event_body_html(driver_instance, targetUrl), 'html.parser')
    soupStringList = soup.text.split('\n')
    p1 = re.compile('[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]')
    p2 = re.compile('[0-9][0-9]/[0-9][0-9]')
    p_list = [p1,p2]
    datetimeList = []
    for sentence in soupStringList :
        if sentence == '':
            continue
        for p in p_list :
            dateInfo = p.findall(sentence)
            if len(dateInfo) >= 2 :
                datetimeList.extend(dateInfo)
    print(title)
    return [title] + [targetUrl] + find_event_period(datetimeList) + [update_date]
          
def find_event_period(periodInfo):
    if (len(periodInfo) == 0):
        return [None,None]
    
    current_year = datetime.datetime.now().year
    DATE_FORMAT = "%Y/%m/%d"
    DATE_FORMAT2 = "%m/%d"
    date_format_list = [(DATE_FORMAT,'[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]'), (DATE_FORMAT2,'[0-9][0-9]/[0-9][0-9]')]
    startDate = datetime.date(3000,1,1)
    endDate = datetime.date(1970,1,1)
    
    # 시작날 확인
    for datetimeStr in periodInfo:
        elements = datetimeStr.split("/")
        
        try:
            if len(elements) == 3 :
                curDate = datetime.datetime.strptime(datetimeStr,DATE_FORMAT).date()
            elif len(elements) == 2: 
                curDate = datetime.datetime.strptime(str(current_year)+"/"+datetimeStr,DATE_FORMAT).date()
            else :
                raise Exception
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
    result = crawling([],True)
    #__crawlingEventTest__()
    
